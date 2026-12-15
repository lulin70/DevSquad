"""V4.11.0 W1: Autonomy ladder e2e — simulated real user CLI journey.

Design §7.5/§7.7 (user rule 3: simulate real user before release): a real
``cli.py`` subprocess walks the ladder — grant → list (with source
attribution) → hard-floor grant refusal → revoke → revoked visibility.
Each step uses the same commands a user would type; no internal APIs.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

CLI = ["python", "scripts/cli.py"]


def _run(*cli_args: str, machine: Path) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, *CLI[1:], *cli_args, "--machine-path", str(machine)]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=120)


@pytest.fixture()
def machine(tmp_path: Path) -> Path:
    return tmp_path / "autonomy_allowlist.json"


def test_real_user_journey_grant_list_revoke(machine: Path) -> None:
    # 1. user grants a persistent allowlist entry
    granted = _run("autonomy", "grant", "--action-type", "file_create", "--pattern", "reports/*.md", machine=machine)
    assert granted.returncode == 0, granted.stderr
    assert "GRANTED" in granted.stdout

    # 2. user lists the ladder — machine attribution visible
    listed = _run("autonomy", "list", machine=machine)
    assert listed.returncode == 0, listed.stderr
    snap = json.loads(listed.stdout)
    assert snap["entries"][0]["pattern"] == "reports/*.md"
    assert snap["entries"][0]["source"] == "machine"
    assert snap["entries"][0]["enabled"] is True
    entry_id = snap["entries"][0]["id"]

    # 3. user revokes the entry
    revoked = _run("autonomy", "revoke", entry_id, machine=machine)
    assert revoked.returncode == 0, revoked.stderr
    assert "REVOKED" in revoked.stdout

    # 4. revoked entry stays visible (soft revoke, audit trail kept);
    #    counters are session-scoped, so cross-process visibility is the
    #    enabled=false flag, not the counter.
    listed2 = _run("autonomy", "list", machine=machine)
    snap2 = json.loads(listed2.stdout)
    assert snap2["entries"][0]["enabled"] is False


def test_real_user_hard_floor_grant_refused(machine: Path) -> None:
    result = _run(
        "autonomy",
        "grant",
        "--action-type",
        "file_delete",
        "--pattern",
        "**",
        machine=machine,
    )
    assert result.returncode == 1
    assert "hard-floor" in result.stderr
    assert not machine.exists()  # nothing was written


def test_real_user_revoke_unknown_id_fails_clean(machine: Path) -> None:
    result = _run("autonomy", "revoke", "AL-NOSUCH", machine=machine)
    assert result.returncode == 1
    assert "NOT FOUND" in result.stderr


def test_real_user_reset_fuse(machine: Path) -> None:
    result = _run("autonomy", "reset", machine=machine)
    assert result.returncode == 0
    assert "not tripped" in result.stdout


def test_autonomy_list_auto_discovers_project_hand_face(tmp_path: Path) -> None:
    """UAT finding (release batch): `autonomy list` without --config-path
    must auto-discover the project .devsquad.yaml hand face, matching what
    dispatch sees."""
    (tmp_path / ".devsquad.yaml").write_text(
        "autonomy:\n"
        "  allowlist:\n"
        "    - id: AL-UATHAND\n"
        "      action_type: file_create\n"
        "      pattern: 'reports/*.md'\n"
        "      granted_by: hand-edit\n"
        "      enabled: true\n"
    )
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve().parents[2] / "scripts" / "cli.py"), "autonomy", "list"],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=tmp_path,
    )
    assert result.returncode == 0, result.stderr
    snap = json.loads(result.stdout)
    ids = [e["id"] for e in snap["entries"]]
    assert "AL-UATHAND" in ids
    assert snap["hand_path"] and "devsquad.yaml" in snap["hand_path"]
    sources = {e["id"]: e["source"] for e in snap["entries"]}
    assert sources["AL-UATHAND"] == "hand-edit"
