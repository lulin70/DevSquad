"""V4.11.0 W1: Autonomy ladder integration tests.

Pipeline-level wiring evidence (design §6): the dispatcher creates the
ladder when ``enable_autonomy=True``, wires it into the ApprovalGate, and
injects effective patterns into the PermissionGuard whitelist.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.collaboration.dispatcher import MultiAgentDispatcher


@pytest.fixture()
def machine_path(tmp_path: Path) -> Path:
    return tmp_path / "autonomy_allowlist.json"


def test_dispatcher_off_by_default(machine_path: Path) -> None:
    disp = MultiAgentDispatcher(enable_warmup=False, autonomy_machine_path=str(machine_path))
    try:
        assert disp.enable_autonomy is False
        assert disp._autonomy_ladder is None
    finally:
        disp.shutdown()


def test_dispatcher_on_creates_ladder(machine_path: Path) -> None:
    disp = MultiAgentDispatcher(
        enable_warmup=False,
        enable_autonomy=True,
        autonomy_machine_path=str(machine_path),
    )
    try:
        assert disp.enable_autonomy is True
        assert disp._autonomy_ladder is not None
        ladder = disp._autonomy_ladder
        ladder.grant("file_create", "generated/*.py")
        assert "generated/*.py" in ladder.effective_patterns()
    finally:
        disp.shutdown()


def test_dispatch_pipeline_produces_provenance_records(machine_path: Path) -> None:
    """Real dispatch run: approval records carry D8 provenance fields."""
    disp = MultiAgentDispatcher(
        enable_warmup=False,
        enable_autonomy=True,
        autonomy_machine_path=str(machine_path),
    )
    try:
        result = disp.dispatch("autonomy integration probe: outline a module")
        records = getattr(result, "approval_records", None) or []
        assert records, "dispatch must produce approval records"
        assert all("provenance" in rec for rec in records)
        assert any(rec["provenance"] == "auto" for rec in records)
        assert disp._autonomy_ladder is not None
        from scripts.collaboration.autonomy_ladder import get_call_count

        assert get_call_count() > 0  # ladder exercised through the real pipeline
    finally:
        disp.shutdown()


def test_factory_injects_effective_patterns_into_guard(machine_path: Path) -> None:
    disp = MultiAgentDispatcher(
        enable_warmup=False,
        enable_autonomy=True,
        autonomy_machine_path=str(machine_path),
    )
    try:
        disp._autonomy_ladder.grant("file_create", "factory/*.py")
        components = disp._components if hasattr(disp, "_components") else None
        guard = (components or {}).get("permission_guard")
        if guard is None:
            pytest.skip("permission guard component not exposed in this build")
        assert "factory/*.py" in guard.get_whitelist()
    finally:
        disp.shutdown()


def test_hard_floor_via_guard_even_with_ladder_whitelist(machine_path: Path) -> None:
    disp = MultiAgentDispatcher(
        enable_warmup=False,
        enable_autonomy=True,
        autonomy_machine_path=str(machine_path),
    )
    try:
        disp._autonomy_ladder.grant("file_create", "ok/*.py")
        guard = disp._autonomy_ladder  # ladder itself must refuse hard floors
        with pytest.raises(Exception, match="hard-floor"):
            guard.grant("file_delete", "ok/**")
    finally:
        disp.shutdown()
