"""V4.11.0 W1: Autonomy Ladder unit tests.

Covers design anchors (docs/planning/V4.11.0_W1_autonomy-ladder_DESIGN.md §7):
hard floor (D9), fail-closed validation (D10), dual-source merge (D14),
CAS conflict discipline (D3), session fuse (D7), approval provenance (D8),
and default zero-drift (§7.1).

Zero-drift semantics: the provenance/reasoning/escalate fields are additive
D8 output (always on); zero-drift here means decision outcomes and control
flow are byte-identical to 4.10.0 when no ladder is wired and no allowlist
exists — not that new fields are absent.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from scripts.collaboration.approval_gate import ApprovalGate, ApprovalResult
from scripts.collaboration.autonomy_ladder import (
    CAS_MAX_RETRIES,
    HARD_FLOOR_ACTION_TYPES,
    AutonomyLadder,
    AutonomyLadderError,
    escalation_pattern,
    get_call_count,
)
from scripts.collaboration.permission_guard import (
    ActionType,
    DecisionOutcome,
    PermissionGuard,
    PermissionLevel,
    ProposedAction,
)


@pytest.fixture()
def tmp_space(tmp_path: Path) -> Path:
    return tmp_path


# ---------------------------------------------------------------------------
# D9 hard floor + D10 validation
# ---------------------------------------------------------------------------


class TestHardFloorAndValidation:
    def test_hard_floor_constants_match_human_gate(self) -> None:
        assert {"file_delete", "process_spawn", "environment"} == HARD_FLOOR_ACTION_TYPES

    @pytest.mark.parametrize("bad", ["file_delete", "process_spawn", "environment"])
    def test_grant_rejects_hard_floor_types(self, tmp_space: Path, bad: str) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        with pytest.raises(AutonomyLadderError, match="hard-floor"):
            ladder.grant(bad, "**")
        assert ladder.entries() == []

    def test_grant_rejects_illegal_action_type(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        with pytest.raises(AutonomyLadderError, match="illegal action_type"):
            ladder.grant("beam_weapon", "**")

    def test_load_rejects_hard_floor_entry_from_hand_face(self, tmp_space: Path) -> None:
        cfg = tmp_space / ".devsquad.yaml"
        cfg.write_text(
            "autonomy:\n"
            "  allowlist:\n"
            "    - id: AL-BAD\n"
            "      action_type: file_delete\n"
            "      pattern: '**'\n"
            "      granted_by: hand-edit\n"
        )
        events: list[dict] = []
        ladder = AutonomyLadder(config_path=cfg, machine_path=tmp_space / "al.json", audit_sink=events.append)
        assert ladder.entries() == []
        assert any(e["event_type"] == "allowlist_entry_rejected" for e in events)

    def test_corrupt_hand_face_is_empty_not_fatal(self, tmp_space: Path) -> None:
        cfg = tmp_space / ".devsquad.yaml"
        cfg.write_text("autonomy: [oops\n  - broken")
        ladder = AutonomyLadder(config_path=cfg, machine_path=tmp_space / "al.json")
        assert ladder.entries() == []

    def test_corrupt_machine_face_is_empty_not_fatal(self, tmp_space: Path) -> None:
        (tmp_space / "al.json").write_text("{not json")
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        assert ladder.entries() == []

    def test_illegal_entry_rejected_but_valid_ones_survive(self, tmp_space: Path) -> None:
        cfg = tmp_space / ".devsquad.yaml"
        cfg.write_text(
            "autonomy:\n"
            "  allowlist:\n"
            "    - id: AL-OK\n"
            "      action_type: file_create\n"
            "      pattern: 'ok/*.py'\n"
            "      granted_by: hand-edit\n"
            "    - id: AL-BAD\n"
            "      action_type: teleport\n"
            "      pattern: '**'\n"
        )
        ladder = AutonomyLadder(config_path=cfg, machine_path=tmp_space / "al.json")
        ids = [e.id for e in ladder.entries()]
        assert "AL-OK" in ids and "AL-BAD" not in ids


# ---------------------------------------------------------------------------
# D14 dual-source merge
# ---------------------------------------------------------------------------


class TestDualSourceMerge:
    def _write_faces(self, tmp_space: Path, hand_id: str = "AL-SHARED") -> tuple[Path, Path]:
        cfg = tmp_space / ".devsquad.yaml"
        cfg.write_text(
            "autonomy:\n"
            "  allowlist:\n"
            f"    - id: {hand_id}\n"
            "      action_type: file_create\n"
            "      pattern: 'hand/*.py'\n"
            "      granted_by: hand-edit\n"
            "    - id: AL-HANDONLY\n"
            "      action_type: file_modify\n"
            "      pattern: 'hand2/*.py'\n"
            "      granted_by: hand-edit\n"
        )
        machine = tmp_space / "al.json"
        machine.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "entries": [
                        {
                            "id": hand_id,
                            "action_type": "file_modify",
                            "pattern": "machine/*.py",
                            "granted_by": "user-escalation",
                            "granted_at": "t",
                            "enabled": True,
                        },
                        {
                            "id": "AL-MACHONLY",
                            "action_type": "file_create",
                            "pattern": "mach2/*.py",
                            "granted_by": "user-escalation",
                            "granted_at": "t",
                            "enabled": True,
                        },
                    ],
                }
            )
        )
        return cfg, machine

    def test_hand_wins_on_id_conflict(self, tmp_space: Path) -> None:
        cfg, machine = self._write_faces(tmp_space)
        ladder = AutonomyLadder(config_path=cfg, machine_path=machine)
        shared = [e for e in ladder.entries() if e.id == "AL-SHARED"][0]
        assert shared.pattern == "hand/*.py"
        assert shared.source == "hand-edit"

    def test_union_of_both_faces(self, tmp_space: Path) -> None:
        cfg, machine = self._write_faces(tmp_space)
        ladder = AutonomyLadder(config_path=cfg, machine_path=machine)
        ids = {e.id for e in ladder.entries()}
        assert {"AL-SHARED", "AL-HANDONLY", "AL-MACHONLY"} <= ids

    def test_hand_disabled_entry_does_not_grant(self, tmp_space: Path) -> None:
        cfg, machine = self._write_faces(tmp_space, hand_id="AL-SHARED")
        cfg.write_text(
            cfg.read_text().replace("granted_by: hand-edit", "granted_by: hand-edit\n      enabled: false", 1)
        )
        ladder = AutonomyLadder(config_path=cfg, machine_path=machine)
        patterns = ladder.effective_patterns()
        assert "hand/*.py" not in patterns

    def test_doctor_snapshot_carries_source_attribution(self, tmp_space: Path) -> None:
        cfg, machine = self._write_faces(tmp_space)
        ladder = AutonomyLadder(config_path=cfg, machine_path=machine)
        snap = ladder.doctor_snapshot()
        sources = {e["id"]: e["source"] for e in snap["entries"]}
        assert sources["AL-SHARED"] == "hand-edit"
        assert sources["AL-MACHONLY"] == "machine"


# ---------------------------------------------------------------------------
# D3 CAS write discipline
# ---------------------------------------------------------------------------


class _FlakyPath:
    """Path proxy injecting an external write at the CAS compare step."""

    def __init__(self, real: Path, inject_at_read: int) -> None:
        self._real = real
        self._inject_at_read = inject_at_read
        self.reads = 0

    @property
    def parent(self) -> Path:
        return self._real.parent

    def __fspath__(self) -> str:
        return str(self._real)

    def exists(self) -> bool:
        return self._real.exists()

    def read_bytes(self) -> bytes:
        self.reads += 1
        if self.reads == self._inject_at_read:
            self._real.write_text(
                json.dumps(
                    {
                        "schema_version": 1,
                        "entries": [
                            {
                                "id": "AL-EXT",
                                "action_type": "file_create",
                                "pattern": "ext/*.py",
                                "granted_by": "hand-edit",
                                "granted_at": "t",
                                "enabled": True,
                            }
                        ],
                    },
                    indent=2,
                )
                + "\n"
            )
        return self._real.read_bytes()

    def read_text(self, encoding: str = "utf-8") -> str:
        return self._real.read_text(encoding=encoding)


class TestCasWrite:
    def test_grant_persists_entry(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        entry = ladder.grant("file_create", "reports/*.md", note="weekly")
        data = json.loads((tmp_space / "al.json").read_text())
        assert data["schema_version"] == 1
        assert data["entries"][0]["id"] == entry.id
        assert data["entries"][0]["enabled"] is True

    def test_cas_write_noop_when_mutate_reports_no_change(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        assert ladder._cas_write(lambda _data: False) is False
        assert not (tmp_space / "al.json").exists()  # no-op must not create the file

    def test_cas_retry_preserves_external_change(self, tmp_space: Path) -> None:
        """Hand-revoke is NOT resurrected: retry replays the mutation on fresh content."""
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        ladder.grant("file_create", "a/*.py")
        ladder._machine_path = _FlakyPath(tmp_space / "al.json", inject_at_read=2)
        ladder.grant("file_modify", "b/*.py")
        data = json.loads((tmp_space / "al.json").read_text())
        patterns = {e["pattern"] for e in data["entries"]}
        assert "ext/*.py" in patterns  # external change kept
        assert "b/*.py" in patterns  # our mutation applied on fresh content

    def test_cas_clean_failure_after_max_retries(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        ladder.grant("file_create", "a/*.py")

        class AlwaysChanging(_FlakyPath):
            def read_bytes(self) -> bytes:
                self.reads += 1
                self._real.write_text(
                    json.dumps(
                        {
                            "schema_version": 1,
                            "entries": [
                                {
                                    "id": f"AL-CHURN{self.reads}",
                                    "action_type": "file_create",
                                    "pattern": f"churn{self.reads}/*.py",
                                    "granted_by": "hand-edit",
                                    "granted_at": "t",
                                    "enabled": True,
                                }
                            ],
                        }
                    )
                )
                return self._real.read_bytes()

        ladder._machine_path = AlwaysChanging(tmp_space / "al.json", inject_at_read=999)
        with pytest.raises(AutonomyLadderError, match="CAS retries"):
            ladder.grant("file_modify", "b/*.py")

    def test_cas_max_retries_constant(self) -> None:
        assert CAS_MAX_RETRIES == 3

    def test_revoke_soft_flag_keeps_row(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        entry = ladder.grant("file_create", "a/*.py")
        assert ladder.revoke(entry.id) is True
        data = json.loads((tmp_space / "al.json").read_text())
        assert data["entries"][0]["enabled"] is False  # row kept (audit trail)
        assert ladder.revoke("AL-NOSUCH") is False

    def test_concurrent_grants_serialize_without_loss(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        errors: list[Exception] = []

        def worker(i: int) -> None:
            try:
                ladder.grant("file_create", f"p{i}/*.py")
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert errors == []
        data = json.loads((tmp_space / "al.json").read_text())
        assert len(data["entries"]) == 6  # no lost writes


# ---------------------------------------------------------------------------
# D7 session fuse
# ---------------------------------------------------------------------------


class TestSessionFuse:
    def test_trips_after_threshold_same_reason(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json", fuse_threshold=3)
        results = [ladder.record_denial("file_write:secret") for _ in range(3)]
        assert results == [False, False, True]
        assert ladder.fuse_tripped is True

    def test_alternating_reasons_never_trip(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json", fuse_threshold=3)
        for i in range(10):
            assert ladder.record_denial(f"reason-{i}") is False
        assert ladder.fuse_tripped is False

    def test_approval_does_not_reset_counter(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json", fuse_threshold=3)
        ladder.record_denial("file_write:secret")
        ladder.record_denial("file_write:secret")
        gate = ApprovalGate(approval_callback=lambda _r: ApprovalResult(approved=True), ladder=ladder)
        gate.request_approval("file_read", "read something")
        assert ladder.record_denial("file_write:secret") is True  # third denial trips

    def test_explicit_reset_audited(self, tmp_space: Path) -> None:
        events: list[dict] = []
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json", audit_sink=events.append)
        for _ in range(3):
            ladder.record_denial("file_write:secret")
        assert ladder.reset_fuse() is True
        assert ladder.fuse_tripped is False
        assert any(e["event_type"] == "approval_fuse_reset" for e in events)

    def test_threshold_configurable(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json", fuse_threshold=2)
        assert ladder.record_denial("r") is False
        assert ladder.record_denial("r") is True

    def test_illegal_threshold_falls_back_to_three(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json", fuse_threshold=0)
        snap = ladder.doctor_snapshot()
        assert snap["fuse"]["threshold"] == 3

    def test_disabled_fuse_never_trips(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json", fuse_enabled=False)
        for _ in range(10):
            assert ladder.record_denial("same") is False


# ---------------------------------------------------------------------------
# D2/D8 approval gate wiring
# ---------------------------------------------------------------------------


class TestApprovalGateWiring:
    def test_provenance_auto_without_callback(self, tmp_space: Path) -> None:
        gate = ApprovalGate(ladder=AutonomyLadder(machine_path=tmp_space / "al.json"))
        gate.request_approval("write_file", "write report", {"target": "out/r.md"})
        rec = gate.get_records()[0]
        assert rec["provenance"] == "auto"
        assert rec["escalate"] is None

    def test_provenance_user_and_denied(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        responses = [ApprovalResult(approved=True), ApprovalResult(approved=False, reason="no")]
        gate = ApprovalGate(approval_callback=lambda _r: responses.pop(0), ladder=ladder)
        gate.request_approval("write_file", "a", {"target": "x"})
        gate.request_approval("write_file", "b", {"target": "y"})
        recs = gate.get_records()
        assert [r["provenance"] for r in recs] == ["user", "denied"]

    def test_session_escalation_creates_session_rule(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        gate = ApprovalGate(
            approval_callback=lambda _r: ApprovalResult(approved=True, escalate="session"),
            ladder=ladder,
        )
        gate.request_approval("file_create", "create report", {"target": "out/report.md"})
        assert "out/report.md" in ladder.effective_patterns()
        rec = gate.get_records()[0]
        assert rec["escalate"] == "session"

    def test_persistent_escalation_writes_machine_face(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        gate = ApprovalGate(
            approval_callback=lambda _r: ApprovalResult(approved=True, escalate="persistent"),
            ladder=ladder,
        )
        gate.request_approval("file_create", "create report", {"target": "out/report.md"})
        data = json.loads((tmp_space / "al.json").read_text())
        assert data["entries"][0]["pattern"] == "out/report.md"
        assert data["entries"][0]["granted_by"] == "user-escalation"
        rec = gate.get_records()[0]
        assert rec["escalate"] == "persistent"

    def test_escalation_without_target_is_fail_closed(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        gate = ApprovalGate(
            approval_callback=lambda _r: ApprovalResult(approved=True, escalate="persistent"),
            ladder=ladder,
        )
        gate.request_approval("file_create", "no target in details", {})
        assert ladder.entries() == []  # no broad wildcard grant
        rec = gate.get_records()[0]
        assert rec["escalate"] is None

    def test_denial_feeds_fuse(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json", fuse_threshold=3)
        gate = ApprovalGate(approval_callback=lambda _r: ApprovalResult(approved=False, reason="no"), ladder=ladder)
        for _ in range(3):
            gate.request_approval("file_write", "write secret file", {"target": "conf/token.pem"})
        assert ladder.fuse_tripped is True

    def test_export_markdown_renders_provenance(self, tmp_space: Path) -> None:
        gate = ApprovalGate(ladder=AutonomyLadder(machine_path=tmp_space / "al.json"))
        gate.request_approval("write_file", "write report", {"target": "out/r.md"})
        md = gate.export_markdown()
        assert "Provenance: auto" in md

    def test_escalation_pattern_fail_closed(self) -> None:
        assert escalation_pattern({}) is None
        assert escalation_pattern({"target": "x/y.py"}) == "x/y.py"
        assert escalation_pattern({"pattern": "p/*.py"}) == "p/*.py"


# ---------------------------------------------------------------------------
# D8 permission guard provenance
# ---------------------------------------------------------------------------


class TestPermissionGuardProvenance:
    def test_audit_entry_carries_provenance_and_reasoning(self) -> None:
        guard = PermissionGuard(current_level=PermissionLevel.AUTO)
        action = ProposedAction(
            action_type=ActionType.FILE_CREATE,
            target="/work/new_module.py",
            description="create module",
            source_role_id="architect",
        )
        guard.check(action)
        entry = guard.get_audit_log()[-1]
        assert entry.provenance == "auto"
        assert entry.reviewer_reasoning is not None
        assert "dims=" in entry.reviewer_reasoning
        assert "rule=R002" in entry.reviewer_reasoning

    def test_bypass_has_no_reviewer(self) -> None:
        guard = PermissionGuard(current_level=PermissionLevel.BYPASS)
        action = ProposedAction(action_type=ActionType.FILE_CREATE, target="x.py")
        guard.check(action)
        entry = guard.get_audit_log()[-1]
        assert entry.provenance == "auto"
        assert entry.reviewer_reasoning is None

    def test_denied_maps_to_denied_provenance(self) -> None:
        guard = PermissionGuard(current_level=PermissionLevel.PLAN)
        action = ProposedAction(action_type=ActionType.FILE_MODIFY, target="x.py")
        decision = guard.check(action)
        entry = guard.get_audit_log()[-1]
        assert decision.outcome == DecisionOutcome.DENIED
        assert entry.provenance == "denied"

    def test_human_gate_prompt_survives_whitelist_hit(self) -> None:
        """D9 double insurance: whitelist shortcut can never bypass the human gate."""
        guard = PermissionGuard(current_level=PermissionLevel.AUTO)
        guard.add_whitelist("tmp/**")  # would be a Guard-4 ALLOWED match
        action = ProposedAction(action_type=ActionType.FILE_DELETE, target="tmp/keep.py")
        decision = guard.check(action)
        assert decision.outcome == DecisionOutcome.PROMPT
        assert guard.get_audit_log()[-1].provenance == "user"

    def test_to_dict_includes_new_fields(self) -> None:
        guard = PermissionGuard(current_level=PermissionLevel.AUTO)
        guard.check(ProposedAction(action_type=ActionType.FILE_CREATE, target="a.py"))
        d = guard.get_audit_log()[-1].to_dict()
        assert "provenance" in d and "reviewer_reasoning" in d


# ---------------------------------------------------------------------------
# §7.1 default zero-drift
# ---------------------------------------------------------------------------


class TestDefaultZeroDrift:
    def test_gate_without_ladder_matches_legacy_records(self) -> None:
        gate = ApprovalGate(approval_callback=lambda _r: ApprovalResult(approved=True))
        gate.request_approval("write_file", "a", {"target": "x"})
        rec = gate.get_records()[0]
        assert rec["approved"] is True
        assert rec["provenance"] == "user"  # additive D8 field, decision unchanged

    def test_ladder_off_means_no_machine_file(self, tmp_space: Path) -> None:
        AutonomyLadder(machine_path=tmp_space / "al.json")
        assert not (tmp_space / "al.json").exists()  # load-only creates nothing

    def test_guard_decisions_untouched_by_ladder_module(self) -> None:
        guard = PermissionGuard(current_level=PermissionLevel.DEFAULT)
        decision = guard.check(ProposedAction(action_type=ActionType.FILE_READ, target="src/main.py"))
        assert decision.outcome == DecisionOutcome.ALLOWED

    def test_inject_into_guard_adds_patterns(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        ladder.grant("file_create", "gen/*.py")
        ladder.add_session_rule("sess/*.log")
        guard = PermissionGuard()
        count = ladder.inject_into_guard(guard)
        assert count == 2
        assert "gen/*.py" in guard.get_whitelist()
        assert "sess/*.log" in guard.get_whitelist()


# ---------------------------------------------------------------------------
# Doctor snapshot + audit sink + anti-ghost
# ---------------------------------------------------------------------------


class TestVisibilityAndPlumbing:
    def test_doctor_snapshot_shape(self, tmp_space: Path) -> None:
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        ladder.grant("file_create", "a/*.py")
        snap = ladder.doctor_snapshot()
        assert set(snap) >= {"session_id", "machine_path", "entries", "session_rules", "fuse", "counters"}
        assert snap["counters"]["grants"] == 1
        assert snap["fuse"]["threshold"] == 3

    def test_audit_sink_receives_events(self, tmp_space: Path) -> None:
        events: list[dict] = []
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json", audit_sink=events.append)
        entry = ladder.grant("file_create", "a/*.py")
        ladder.revoke(entry.id)
        types = [e["event_type"] for e in events]
        assert "approval_granted" in types and "approval_revoked" in types

    def test_audit_sink_error_never_breaks_ladder(self, tmp_space: Path) -> None:
        def broken_sink(event: dict) -> None:
            raise RuntimeError("sink down")

        ladder = AutonomyLadder(machine_path=tmp_space / "al.json", audit_sink=broken_sink)
        ladder.grant("file_create", "a/*.py")  # must not raise
        assert len(ladder.entries()) == 1

    def test_allowlist_diff_audited_on_second_load(self, tmp_space: Path) -> None:
        events: list[dict] = []
        machine = tmp_space / "al.json"
        ladder = AutonomyLadder(machine_path=machine, audit_sink=events.append)
        ladder.grant("file_create", "a/*.py")  # includes a load() → baseline set
        events.clear()
        ladder.load()
        # no change → no diff event
        assert not any(e["event_type"] == "allowlist_diff" for e in events)
        ladder.revoke(ladder.entries()[0].id)  # triggers load → diff
        assert any(e["event_type"] == "allowlist_diff" for e in events)

    def test_anti_ghost_counter_increments(self, tmp_space: Path) -> None:
        before = get_call_count()
        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        ladder.grant("file_create", "a/*.py")
        ladder.effective_patterns()
        assert get_call_count() > before

    def test_doctor_text_section_renders_ladder(self, tmp_space: Path) -> None:
        from scripts.cli_doctor import format_autonomy_section

        ladder = AutonomyLadder(machine_path=tmp_space / "al.json")
        ladder.grant("file_create", "gen/*.py")
        section = format_autonomy_section(ladder.doctor_snapshot())
        assert "[AUTONOMY LADDER]" in section
        assert "gen/*.py" in section
        assert "[machine/user-escalation @" in section
        assert "Fuse:       ok" in section


class TestCliDispatchWiring:
    """Release-batch wiring: CLI dispatch reads autonomy config (D12)."""

    def test_build_kwargs_wire_autonomy(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        import argparse

        from scripts.cli_dispatch import _build_dispatch_kwargs
        from scripts.collaboration.config_manager import ConfigManager

        cfg = tmp_path / ".devsquad.yaml"
        cfg.write_text("autonomy:\n  fuse:\n    enabled: false\n    threshold: 7\n")
        monkeypatch.chdir(tmp_path)
        # Force a fresh singleton in this test's cwd (monkeypatch restores
        # the previous class attribute afterwards).
        monkeypatch.setattr(ConfigManager, "_instance", None, raising=False)
        args = argparse.Namespace(
            persist_dir=None,
            no_warmup=True,
            no_compression=True,
            skip_permission=False,
            no_memory=True,
            no_skillify=True,
            stream=False,
            lang="auto",
            permission_level=None,
            backend="mock",
            base_url=None,
            model=None,
        )
        kwargs, err = _build_dispatch_kwargs(args)
        assert err is None
        assert kwargs["enable_autonomy"] is True
        assert kwargs["autonomy_config_path"] == cfg
        assert kwargs["autonomy_fuse_enabled"] is False
        assert kwargs["autonomy_fuse_threshold"] == 7
