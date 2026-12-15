"""V4.5.1: Approval Gate — User-level approval for external operations.

Design (V451-1):
    When ``approval_callback`` is provided to ``dispatch()``, the gate
    intercepts worker operations that affect external systems (write file,
    create PR, send message) and asks the user to approve before execution.

    When ``approval_callback`` is ``None`` (default), the gate auto-approves
    every request — behavior is identical to V4.5.0 (backward compatible).

Anti-ghost:
    Module-level ``_call_counter_er`` is incremented on every public method
    invocation. ``check_module_activation.py`` asserts ``_call_counter_er > 0``
    in CI to prove the gate is wired into the dispatch pipeline.

Roadmap: V4.5.1 V451-1 (Approval Gate).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

# ---------------------------------------------------------------------------
# Anti-ghost counter (incremented on every public method call).
# ---------------------------------------------------------------------------
_call_counter_er: int = 0


def get_call_count() -> int:
    """Return the module-level call counter (anti-ghost introspection)."""
    return _call_counter_er


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass
class ApprovalRequest:
    """A request for user approval before an external operation.

    Attributes
    ----------
    operation_type:
        Category of the operation (e.g. ``"write_file"``, ``"create_pr"``,
        ``"send_message"``).
    description:
        Human-readable summary of what the worker intends to do.
    details:
        Arbitrary key-value metadata (file path, PR title, message body).
    timestamp:
        Unix timestamp when the request was created.
    """

    operation_type: str
    description: str
    details: dict[str, Any] = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)


@dataclass
class ApprovalResult:
    """The user's (or auto-approve) response to an ApprovalRequest.

    Attributes
    ----------
    approved:
        ``True`` if the operation may proceed, ``False`` to block.
    reason:
        Human-readable explanation (especially for denials).
    timestamp:
        Unix timestamp when the decision was made.
    escalate:
        V4.11.0 W1 ladder upgrade declared by the approver (D2):
        ``"session"`` (always allow, this session) / ``"persistent"``
        (machine-face allowlist entry) / ``None`` (default — V4.5.1
        behavior, backward compatible).
    """

    approved: bool
    reason: str = ""
    timestamp: float = field(default_factory=time.time)
    escalate: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a dictionary for report embedding."""
        return {
            "approved": self.approved,
            "reason": self.reason,
            "timestamp": self.timestamp,
            "escalate": self.escalate,
        }


# Type alias for the user-supplied callback.
ApprovalCallback = Callable[[ApprovalRequest], ApprovalResult]


# ---------------------------------------------------------------------------
# ApprovalGate
# ---------------------------------------------------------------------------


class ApprovalGate:
    """Gate that mediates worker → external-system operations.

    Parameters
    ----------
    approval_callback:
        When provided, every ``request_approval`` call delegates to this
        callback. When ``None`` (default), all requests are auto-approved
        (backward compatible with V4.5.0).
    ladder:
        V4.11.0 W1: optional :class:`~scripts.collaboration.autonomy_ladder.AutonomyLadder`.
        When wired, approved results declaring ``escalate`` create session
        rules / persistent allowlist entries, and denials feed the session
        fuse (D2/D7). ``None`` keeps V4.10.0 behavior byte-identical.
    """

    def __init__(
        self,
        approval_callback: ApprovalCallback | None = None,
        ladder: Any = None,
    ) -> None:
        self._callback: ApprovalCallback | None = approval_callback
        self._ladder: Any = ladder
        self._records: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # Public API (each increments _call_counter_er — anti-ghost)
    # ------------------------------------------------------------------

    def request_approval(
        self,
        operation_type: str,
        description: str,
        details: dict[str, Any] | None = None,
    ) -> ApprovalResult:
        """Ask for approval before an external operation.

        When ``approval_callback`` is ``None``, returns an auto-approve
        result (backward compatible). When provided, delegates to the
        callback and records the decision.
        """
        global _call_counter_er
        _call_counter_er += 1

        request = ApprovalRequest(
            operation_type=operation_type,
            description=description,
            details=details or {},
        )

        if self._callback is None:
            result = ApprovalResult(
                approved=True,
                reason="Auto-approved (no approval_callback configured)",
            )
            provenance = "auto"
        else:
            try:
                result = self._callback(request)
            except Exception as exc:
                # Fail-closed: if the callback itself errors, deny.
                result = ApprovalResult(
                    approved=False,
                    reason=f"Approval callback error: {exc}",
                )
            provenance = "user" if result.approved else "denied"

        # V4.11.0 W1: fuse counting on denials (D7) + escalation hooks (D2).
        escalation_applied: str | None = None
        if self._ladder is not None:
            if not result.approved:
                reason_key = self._fuse_reason_key(request)
                self._ladder.record_denial(reason_key)
            elif result.approved and getattr(result, "escalate", None):
                escalation_applied = self._apply_escalation(request, result)

        # Record the interaction for the dispatch report (D8 provenance).
        self._records.append(
            {
                "operation_type": request.operation_type,
                "description": request.description,
                "details": request.details,
                "approved": result.approved,
                "reason": result.reason,
                "timestamp": result.timestamp,
                "provenance": provenance,
                "reviewer_reasoning": "human-confirmation" if provenance == "user" else "",
                "escalate": escalation_applied,
            }
        )

        return result

    def _fuse_reason_key(self, request: ApprovalRequest) -> str:
        """Normalize a denial reason key (D7): operation type + first sensitive keyword."""
        target = str(request.details.get("target", "")) if isinstance(request.details, dict) else ""
        lowered = (target + " " + request.description).lower()
        from scripts.collaboration.permission_guard import _SENSITIVE_KEYWORDS

        for keyword in _SENSITIVE_KEYWORDS:
            if keyword in lowered:
                return f"{request.operation_type}:{keyword}"
        return request.operation_type

    def _apply_escalation(self, request: ApprovalRequest, result: ApprovalResult) -> str | None:
        """Apply a declared escalation via the ladder; return the applied scope.

        Fail-closed: without an explicit ``target``/``pattern`` in the
        request details, no rule is created (no broad wildcard grants).
        """
        from scripts.collaboration.autonomy_ladder import escalation_pattern

        pattern = escalation_pattern(request.details)
        if pattern is None:
            return None
        scope = result.escalate
        if scope == "session":
            self._ladder.add_session_rule(
                pattern, operation_type=request.operation_type, description=request.description
            )
            return "session"
        if scope == "persistent":
            self._ladder.grant(
                action_type=request.operation_type,
                pattern=pattern,
                note=f"escalated from approval: {request.description}",
            )
            return "persistent"
        return None

    def get_records(self) -> list[dict[str, Any]]:
        """Return all approval interactions recorded during this dispatch.

        Each entry is a dict with keys: operation_type, description,
        details, approved, reason, timestamp.
        """
        global _call_counter_er
        _call_counter_er += 1
        return list(self._records)

    def export_markdown(self) -> str:
        """Render the approval records as a Markdown section.

        Returns an empty string when no requests were made (the report
        formatter omits the section in that case).
        """
        global _call_counter_er
        _call_counter_er += 1

        if not self._records:
            return ""

        lines = ["## Approval Gate", ""]
        for i, rec in enumerate(self._records, 1):
            status = "APPROVED" if rec["approved"] else "DENIED"
            lines.append(f"{i}. **{status}** — {rec['operation_type']}: {rec['description']}")
            if rec["reason"]:
                lines.append(f"   - Reason: {rec['reason']}")
            # V4.11.0 W1: approval provenance rendering (D8, anti-ghost visibility).
            provenance = rec.get("provenance")
            if provenance:
                lines.append(f"   - Provenance: {provenance}")
            escalate = rec.get("escalate")
            if escalate:
                lines.append(f"   - Escalated: {escalate}")
        lines.append("")
        return "\n".join(lines)
