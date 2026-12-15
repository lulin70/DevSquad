"""V4.11.0 W1: Autonomy Ladder — progressive autonomy for the approval chain.

Design (V4.11.0 W1, docs/planning/V4.11.0_W1_autonomy-ladder_DESIGN.md):
    Implements the "earned autonomy ladder" absorbed from the upstream
    OpenWorker survey (§3.1 ladder, §3.2 reviewer + fuse, §3.3 provenance):

    default approval -> one-shot approval -> session rule -> persistent
    allowlist. Every step is explicit, visible (doctor) and revocable
    (audit events).

    Dual-source allowlist (D3, A+C ruling):
    - hand face:   ``.devsquad.yaml`` ``autonomy.allowlist`` (human-edited,
      read-only at runtime, comments preserved)
    - machine face: ``.devsquad/autonomy_allowlist.json`` (owned by this
      module, CAS atomic writes, same directory convention as
      ``defects.json`` / ``acceptance_checklist.json``)

    Hard floor (D9): entries whose ``action_type`` is in
    ``HARD_FLOOR_ACTION_TYPES`` are rejected at load and grant time —
    the PermissionGuard human-gate can never be bypassed via the ladder.

    CAS write discipline (D3): snapshot raw bytes -> mutate -> re-read and
    compare -> on mismatch replay the mutation against fresh content ->
    at most ``CAS_MAX_RETRIES`` attempts -> then fail clean (non-zero at
    CLI boundary). A microscopic TOCTOU window remains between the final
    compare and ``os.replace``; load-time diff auditing (D5) is the
    detective control for that residual. Honest disclosure, not a
    guarantee.

    Fuse (D7): consecutive same-reason denials at the L3 confirmation
    chain trip a session-scoped fuse that downgrades L3-AUTO back to
    L2-DEFAULT behavior. Mirrors the HostLLMBridge same-reason fuse
    pattern, but recoverable (new session or explicit reset), because a
    permanent permission fuse would be a self-denial-of-service.

Anti-ghost:
    Module-level ``_call_counter_al`` increments on every public method
    call; ``check_module_activation.py`` asserts ``> 0`` in CI.
"""

from __future__ import annotations

import json
import logging
import os
import tempfile
import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Anti-ghost counter (incremented on every public method call).
# ---------------------------------------------------------------------------
_call_counter_al: int = 0


def get_call_count() -> int:
    """Return the module-level call counter (anti-ghost introspection)."""
    return _call_counter_al


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MACHINE_SCHEMA_VERSION = 1
DEFAULT_MACHINE_PATH = ".devsquad/autonomy_allowlist.json"
CAS_MAX_RETRIES = 3

# D9 hard floor: human-gate action types can never be granted through the
# ladder (any source). Matches PermissionGuard.HUMAN_GATE_ACTIONS values.
HARD_FLOOR_ACTION_TYPES = frozenset({"file_delete", "process_spawn", "environment"})

# Valid action_type values (mirrors permission_guard.ActionType enum values).
VALID_ACTION_TYPES = frozenset(
    {
        "file_read",
        "file_create",
        "file_modify",
        "file_delete",
        "shell_execute",
        "network_request",
        "git_operation",
        "environment",
        "process_spawn",
    }
)

VALID_GRANTED_BY = frozenset({"hand-edit", "user-escalation"})


class AutonomyLadderError(ValueError):
    """Raised when a machine-face write cannot complete safely (CAS exhausted, corrupt file, schema mismatch)."""


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass
class AllowlistEntry:
    """One allowlist entry (schema v1, D4). Identical shape on both faces."""

    id: str
    action_type: str
    pattern: str
    note: str = ""
    granted_by: str = "user-escalation"
    granted_at: str = ""
    enabled: bool = True
    source: str = "machine"  # runtime attribution (D14): "hand-edit" | "machine"

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a dictionary (file form, without runtime attribution)."""
        return {
            "id": self.id,
            "action_type": self.action_type,
            "pattern": self.pattern,
            "note": self.note,
            "granted_by": self.granted_by,
            "granted_at": self.granted_at,
            "enabled": self.enabled,
        }

    def to_display_dict(self) -> dict[str, Any]:
        """Serialize including runtime source attribution (doctor view)."""
        data = self.to_dict()
        data["source"] = self.source
        return data


def _validate_entry(raw: Any, source: str) -> tuple[AllowlistEntry | None, str | None]:
    """Validate one raw entry (fail-closed per entry, D10).

    Returns ``(entry, None)`` when valid, or ``(None, reason)`` when the
    entry must be rejected (hard floor, illegal action_type, bad shape).
    """
    if not isinstance(raw, dict):
        return None, f"{source}: entry is not an object"
    action_type = raw.get("action_type")
    if action_type not in VALID_ACTION_TYPES:
        return None, f"{source}: illegal action_type {action_type!r}"
    if action_type in HARD_FLOOR_ACTION_TYPES:
        # D9: hard floor — never grantable through the ladder.
        return None, f"{source}: hard-floor action_type {action_type!r} is not grantable"
    pattern = raw.get("pattern")
    if not isinstance(pattern, str) or not pattern.strip():
        return None, f"{source}: pattern must be a non-empty string"
    granted_by = raw.get("granted_by", "user-escalation")
    if granted_by not in VALID_GRANTED_BY:
        return None, f"{source}: illegal granted_by {granted_by!r}"
    entry_id = raw.get("id")
    if entry_id is None or (isinstance(entry_id, str) and not entry_id.strip()):
        entry_id = f"AL-{uuid.uuid4().hex[:8].upper()}"
    enabled = raw.get("enabled", True)
    if not isinstance(enabled, bool):
        return None, f"{source}: enabled must be a boolean"
    from datetime import datetime

    granted_at = raw.get("granted_at", "")
    if not isinstance(granted_at, str):
        granted_at = ""
    note = raw.get("note", "")
    if not isinstance(note, str):
        note = ""
    if not granted_at:
        granted_at = datetime.now().astimezone().isoformat(timespec="seconds")
    entry = AllowlistEntry(
        id=str(entry_id),
        action_type=action_type,
        pattern=pattern.strip(),
        note=note,
        granted_by=granted_by,
        granted_at=granted_at,
        enabled=enabled,
        source=source,
    )
    return entry, None


def escalation_pattern(request_details: dict[str, Any]) -> str | None:
    """Derive the escalation pattern from an ApprovalRequest details dict.

    Fail-closed (D2/D10): escalation requires an explicit ``target`` (or
    ``pattern``) in the request details. Without one, no rule is created —
    the ladder never grants a broad wildcard for a whole operation type.
    """
    candidate = request_details.get("target") or request_details.get("pattern")
    if isinstance(candidate, str) and candidate.strip():
        return candidate.strip()
    return None


def default_config_path() -> Path | None:
    """Best-effort discovery of the hand-face ``.devsquad.yaml``.

    Reuses ConfigManager discovery semantics (env var → cwd → project
    root walk) so ``autonomy`` CLI commands and ``doctor`` see the same
    hand face as dispatch. Lazy import avoids an import cycle; any
    failure degrades to ``None`` (empty hand face, never a crash).
    """
    try:
        from .config_manager import ConfigManager

        return ConfigManager().config_path
    except Exception:  # pragma: no cover — discovery must never break the ladder
        return None


# ---------------------------------------------------------------------------
# AutonomyLadder
# ---------------------------------------------------------------------------


class AutonomyLadder:
    """Progressive autonomy ladder: allowlist (dual source) + session fuse.

    Parameters
    ----------
    config_path:
        Path to the hand-edited ``.devsquad.yaml`` (hand face). ``None``
        or a missing file means an empty hand face.
    machine_path:
        Path to the machine-owned allowlist JSON. Defaults to
        ``.devsquad/autonomy_allowlist.json`` under the working directory.
    fuse_enabled / fuse_threshold:
        Session fuse configuration (D7). Threshold must be >= 1; an
        illegal value falls back to the default of 3 with a warning.
    session_id:
        Session identifier for audit attribution; auto-generated when omitted.
    audit_sink:
        Optional callable receiving audit event dicts (wired to
        dispatch_audit by the dispatcher; CLI paths log only).
    """

    def __init__(
        self,
        config_path: Path | str | None = None,
        machine_path: Path | str | None = None,
        fuse_enabled: bool = True,
        fuse_threshold: int = 3,
        session_id: str | None = None,
        audit_sink: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        global _call_counter_al
        _call_counter_al += 1
        self._config_path = Path(config_path) if config_path else None
        self._machine_path = Path(machine_path) if machine_path else Path(DEFAULT_MACHINE_PATH)
        self._fuse_enabled = bool(fuse_enabled)
        if not isinstance(fuse_threshold, int) or fuse_threshold < 1:
            logger.warning("autonomy fuse threshold invalid (%r); falling back to 3", fuse_threshold)
            self._fuse_threshold = 3
        else:
            self._fuse_threshold = fuse_threshold
        self.session_id = session_id or f"sess-{uuid.uuid4().hex[:8]}"
        self._audit_sink = audit_sink
        self._lock = threading.RLock()

        self._entries: list[AllowlistEntry] = []  # merged view (both faces)
        self._session_rules: list[dict[str, Any]] = []  # in-memory, session-scoped
        self._baseline_set = False
        self._last_effective_ids: frozenset[str] = frozenset()

        # doctor counters (session-scoped)
        self._grants = 0
        self._revokes = 0
        self._escalations = 0
        self._rejected_entries = 0

        # fuse state (D7)
        self._fuse_tripped = False
        self._fuse_reason_key: str | None = None
        self._fuse_count = 0

        self.load()

    # ------------------------------------------------------------------
    # Loading / merging (D3 / D10 / D14)
    # ------------------------------------------------------------------

    def load(self) -> list[AllowlistEntry]:
        """Reload both faces, merge (hand wins on id conflict), refresh diff audit."""
        global _call_counter_al
        _call_counter_al += 1
        hand = self._load_hand_entries()
        machine = self._load_machine_entries()
        with self._lock:
            merged: dict[str, AllowlistEntry] = {}
            for entry in hand:  # hand face first: hand wins on id conflict (D14)
                merged[entry.id] = entry
            for entry in machine:
                if entry.id not in merged:
                    merged[entry.id] = entry
            self._entries = list(merged.values())
            self._audit_effective_diff()
        return list(self._entries)

    def _load_hand_entries(self) -> list[AllowlistEntry]:
        """Load and validate the hand-edited yaml face (fail-soft per D10)."""
        return self._load_face(self._read_hand_raw(), "hand-edit")

    def _read_hand_raw(self) -> list[Any]:
        path = self._config_path
        if path is None or not path.exists():
            return []
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception as exc:  # yaml errors → empty face + warning (D10)
            logger.warning("autonomy: hand face unreadable (%s); treating as empty", exc)
            self._audit("allowlist_entry_rejected", source="hand-edit", reason=f"unreadable yaml: {exc}")
            self._rejected_entries += 1
            return []
        if not isinstance(data, dict):
            return []
        segment = data.get("autonomy")
        if not isinstance(segment, dict):
            return []
        raw_list = segment.get("allowlist")
        return raw_list if isinstance(raw_list, list) else []

    def _load_machine_entries(self) -> list[AllowlistEntry]:
        """Load and validate the machine-owned JSON face (fail-soft per D10)."""
        path = self._machine_path
        if not path.exists():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            logger.warning("autonomy: machine face corrupt (%s); treating as empty", exc)
            self._audit("allowlist_entry_rejected", source="machine", reason=f"corrupt json: {exc}")
            self._rejected_entries += 1
            return []
        if not isinstance(data, dict) or data.get("schema_version") != MACHINE_SCHEMA_VERSION:
            logger.warning("autonomy: machine face schema mismatch; treating as empty")
            self._audit("allowlist_entry_rejected", source="machine", reason="schema_version mismatch")
            self._rejected_entries += 1
            return []
        raw_list = data.get("entries")
        return self._load_face(raw_list if isinstance(raw_list, list) else [], "machine")

    def _load_face(self, raw_list: list[Any], source: str) -> list[AllowlistEntry]:
        """Validate a raw entry list; reject bad entries individually (D10)."""
        valid: list[AllowlistEntry] = []
        for raw in raw_list:
            entry, reason = _validate_entry(raw, source)
            if entry is None:
                logger.warning("autonomy: rejected allowlist entry (%s)", reason)
                self._audit("allowlist_entry_rejected", source=source, reason=reason)
                self._rejected_entries += 1
            else:
                valid.append(entry)
        return valid

    def _audit_effective_diff(self) -> None:
        """Emit a diff audit event when the effective entry set changes (D5)."""
        effective = frozenset(e.id for e in self._entries if e.enabled)
        if not self._baseline_set:
            self._baseline_set = True
            self._last_effective_ids = effective
            return
        added = sorted(effective - self._last_effective_ids)
        removed = sorted(self._last_effective_ids - effective)
        self._last_effective_ids = effective
        if added or removed:
            self._audit("allowlist_diff", added=list(added), removed=list(removed))

    # ------------------------------------------------------------------
    # Escalation: session rules + persistent grants (D2 / D3)
    # ------------------------------------------------------------------

    def add_session_rule(self, pattern: str, operation_type: str = "", description: str = "") -> dict[str, Any]:
        """Add a session-scoped rule (ladder rung 3: "always allow, this session")."""
        global _call_counter_al
        _call_counter_al += 1
        rule = {
            "pattern": pattern,
            "operation_type": operation_type,
            "description": description,
            "granted_at_session": self.session_id,
        }
        with self._lock:
            self._session_rules.append(rule)
        self._audit("approval_escalated", scope="session", pattern=pattern, operation_type=operation_type)
        self._escalations += 1
        return rule

    def grant(
        self,
        action_type: str,
        pattern: str,
        note: str = "",
        granted_by: str = "user-escalation",
    ) -> AllowlistEntry:
        """Persistently grant one allowlist entry (ladder rung 4, machine face)."""
        global _call_counter_al
        _call_counter_al += 1
        entry, reason = _validate_entry(
            {
                "id": f"AL-{uuid.uuid4().hex[:8].upper()}",
                "action_type": action_type,
                "pattern": pattern,
                "note": note,
                "granted_by": granted_by,
            },
            "machine",
        )
        if entry is None:
            self._audit("allowlist_entry_rejected", source="machine", reason=reason)
            self._rejected_entries += 1
            raise AutonomyLadderError(f"grant rejected: {reason}")

        def mutate(data: dict[str, Any]) -> bool:
            entries = data.setdefault("entries", [])
            if any(e.get("id") == entry.id for e in entries):
                return False
            entries.append(entry.to_dict())
            return True

        self._cas_write(mutate)
        self._audit("approval_granted", entry=entry.to_dict())
        self._grants += 1
        self.load()
        return entry

    def revoke(self, entry_id: str) -> bool:
        """Revoke one machine-face entry by id (soft: enabled=false, D5).

        Returns ``False`` when the id is not found in the machine face
        (hand-face entries are revoked by editing ``.devsquad.yaml``).
        """
        global _call_counter_al
        _call_counter_al += 1
        changed = {"ok": False}

        def mutate(data: dict[str, Any]) -> bool:
            for raw in data.setdefault("entries", []):
                if raw.get("id") == entry_id and raw.get("enabled", True):
                    raw["enabled"] = False
                    changed["ok"] = True
                    return True
            return False

        self._cas_write(mutate)
        if changed["ok"]:
            self._audit("approval_revoked", entry_id=entry_id)
            self._revokes += 1
            self.load()
        return changed["ok"]

    # ------------------------------------------------------------------
    # CAS write discipline (D3)
    # ------------------------------------------------------------------

    def _cas_write(self, mutate: Callable[[dict[str, Any]], bool]) -> bool:
        """Atomic compare-and-swap write of the machine face.

        Snapshot raw bytes -> mutate parsed content -> re-read and compare
        -> on mismatch retry with fresh content (the mutation replay is
        safe: grant appends, revoke flags by id) -> at most
        ``CAS_MAX_RETRIES`` attempts -> then raise (clean failure).
        """
        global _call_counter_al
        _call_counter_al += 1
        with self._lock:
            self._machine_path.parent.mkdir(parents=True, exist_ok=True)
            last_error = "unknown"
            for _attempt in range(CAS_MAX_RETRIES):
                raw_before = self._machine_path.read_bytes() if self._machine_path.exists() else b""
                try:
                    data = (
                        json.loads(raw_before.decode("utf-8"))
                        if raw_before
                        else {"schema_version": MACHINE_SCHEMA_VERSION, "entries": []}
                    )
                except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                    # D10 write direction: refuse to write onto a corrupt file.
                    raise AutonomyLadderError(f"machine allowlist corrupt, refusing write: {exc}") from exc
                if not isinstance(data, dict) or data.get("schema_version") != MACHINE_SCHEMA_VERSION:
                    raise AutonomyLadderError("machine allowlist schema_version mismatch, refusing write")

                if not mutate(data):
                    return False  # idempotent no-op (already granted / nothing to revoke)

                if (self._machine_path.read_bytes() if self._machine_path.exists() else b"") != raw_before:
                    last_error = "external change detected during write; retrying with fresh content"
                    continue

                payload = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
                fd, tmp = tempfile.mkstemp(dir=str(self._machine_path.parent), prefix=".autonomy_", suffix=".tmp")
                try:
                    with os.fdopen(fd, "w", encoding="utf-8") as handle:
                        handle.write(payload.decode("utf-8"))
                        handle.flush()
                        os.fsync(handle.fileno())
                    os.replace(tmp, self._machine_path)
                finally:
                    if os.path.exists(tmp):
                        os.unlink(tmp)
                return True
            raise AutonomyLadderError(f"allowlist write failed after {CAS_MAX_RETRIES} CAS retries: {last_error}")

    # ------------------------------------------------------------------
    # Session fuse (D7)
    # ------------------------------------------------------------------

    def record_denial(self, reason_key: str) -> bool:
        """Count one same-reason denial; trip the fuse at threshold.

        Returns ``True`` when the fuse is (or becomes) tripped. Switching
        reason keys resets the counter; approvals do not reset it
        (mirrors the HostLLMBridge same-reason counting).
        """
        global _call_counter_al
        _call_counter_al += 1
        if not self._fuse_enabled:
            return False
        with self._lock:
            if self._fuse_tripped:
                return True
            if reason_key != self._fuse_reason_key:
                self._fuse_reason_key = reason_key
                self._fuse_count = 1
            else:
                self._fuse_count += 1
            if self._fuse_count >= self._fuse_threshold:
                self._fuse_tripped = True
                self._audit(
                    "approval_fuse_tripped",
                    reason_key=reason_key,
                    count=self._fuse_count,
                    threshold=self._fuse_threshold,
                )
                logger.warning(
                    "autonomy: fuse tripped after %d consecutive %s denials; L3 downgraded to L2 for session %s",
                    self._fuse_count,
                    reason_key,
                    self.session_id,
                )
                return True
            return False

    @property
    def fuse_tripped(self) -> bool:
        """True when the session fuse is currently tripped."""
        global _call_counter_al
        _call_counter_al += 1
        return self._fuse_tripped

    def reset_fuse(self) -> bool:
        """Explicitly reset the session fuse (audited, D7)."""
        global _call_counter_al
        _call_counter_al += 1
        with self._lock:
            was_tripped = self._fuse_tripped
            self._fuse_tripped = False
            self._fuse_count = 0
            self._fuse_reason_key = None
        if was_tripped:
            self._audit("approval_fuse_reset", session_id=self.session_id)
        return was_tripped

    # ------------------------------------------------------------------
    # Consumption / visibility (D13)
    # ------------------------------------------------------------------

    def effective_patterns(self) -> list[str]:
        """Patterns currently in force: enabled entries (both faces) + session rules."""
        global _call_counter_al
        _call_counter_al += 1
        with self._lock:
            patterns = [e.pattern for e in self._entries if e.enabled]
            patterns.extend(rule["pattern"] for rule in self._session_rules)
        return patterns

    def entries(self) -> list[AllowlistEntry]:
        """Return the merged entry view (both faces, hand wins on id conflict)."""
        global _call_counter_al
        _call_counter_al += 1
        with self._lock:
            return list(self._entries)

    def inject_into_guard(self, guard: Any) -> int:
        """Inject every effective pattern into a PermissionGuard whitelist."""
        global _call_counter_al
        _call_counter_al += 1
        count = 0
        for pattern in self.effective_patterns():
            guard.add_whitelist(pattern)
            count += 1
        return count

    def doctor_snapshot(self) -> dict[str, Any]:
        """Visibility payload for ``cli_doctor`` (D13): entries, fuse, counters."""
        global _call_counter_al
        _call_counter_al += 1
        with self._lock:
            return {
                "session_id": self.session_id,
                "machine_path": str(self._machine_path),
                "hand_path": str(self._config_path) if self._config_path else None,
                "entries": [e.to_display_dict() for e in self._entries],
                "session_rules": list(self._session_rules),
                "fuse": {
                    "enabled": self._fuse_enabled,
                    "threshold": self._fuse_threshold,
                    "tripped": self._fuse_tripped,
                    "reason_key": self._fuse_reason_key,
                    "consecutive_denials": self._fuse_count,
                },
                "counters": {
                    "grants": self._grants,
                    "revokes": self._revokes,
                    "escalations": self._escalations,
                    "rejected_entries": self._rejected_entries,
                },
            }

    # ------------------------------------------------------------------
    # Audit plumbing
    # ------------------------------------------------------------------

    def _audit(self, event_type: str, **details: Any) -> None:
        """Emit one audit event (sink when wired; always logged)."""
        event = {
            "event_type": event_type,
            "session_id": self.session_id,
            "timestamp_module": "autonomy_ladder",
            **details,
        }
        if self._audit_sink is not None:
            try:
                self._audit_sink(event)
            except Exception as exc:  # audit sink must never break the ladder
                logger.warning("autonomy: audit sink error (%s)", exc)
        logger.info("autonomy: %s %s", event_type, details)


__all__ = [
    "AllowlistEntry",
    "AutonomyLadder",
    "AutonomyLadderError",
    "CAS_MAX_RETRIES",
    "DEFAULT_MACHINE_PATH",
    "HARD_FLOOR_ACTION_TYPES",
    "MACHINE_SCHEMA_VERSION",
    "VALID_ACTION_TYPES",
    "default_config_path",
    "escalation_pattern",
    "get_call_count",
]
