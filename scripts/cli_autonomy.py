#!/usr/bin/env python3
"""V4.11.0 W1: Autonomy ladder CLI — list / grant / revoke / reset.

Visibility and revocation surface for the autonomy ladder (design:
docs/planning/V4.11.0_W1_autonomy-ladder_DESIGN.md, D5/D13). All
machine-face writes go through the CAS discipline in
``autonomy_ladder.AutonomyLadder``; failures exit non-zero (clean
failure, deterministic-contract commitment 2).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scripts.collaboration.autonomy_ladder import (
    VALID_ACTION_TYPES,
    AutonomyLadder,
    AutonomyLadderError,
    default_config_path,
)


def _build_ladder(args: argparse.Namespace) -> AutonomyLadder:
    kwargs: dict = {}
    if getattr(args, "machine_path", None):
        kwargs["machine_path"] = Path(args.machine_path)
    if getattr(args, "config_path", None):
        kwargs["config_path"] = Path(args.config_path)
    else:
        # Auto-discover the hand face (env → cwd → project root walk), so a
        # user running `autonomy list` inside their project sees the same
        # entries dispatch sees (UAT finding, release batch V4.11.0).
        discovered = default_config_path()
        if discovered is not None:
            kwargs["config_path"] = discovered
    return AutonomyLadder(**kwargs)


def cmd_autonomy_list(args: argparse.Namespace) -> int:
    """Show the merged allowlist (with source attribution), fuse state, counters."""
    ladder = _build_ladder(args)
    print(json.dumps(ladder.doctor_snapshot(), ensure_ascii=False, indent=2))
    return 0


def cmd_autonomy_grant(args: argparse.Namespace) -> int:
    """Persistently grant one allowlist entry on the machine face."""
    ladder = _build_ladder(args)
    try:
        entry = ladder.grant(
            action_type=args.action_type,
            pattern=args.pattern,
            note=args.note or "",
            granted_by=args.granted_by,
        )
    except AutonomyLadderError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"GRANTED {entry.id} {entry.action_type} {entry.pattern} (machine face: {ladder._machine_path})")
    return 0


def cmd_autonomy_revoke(args: argparse.Namespace) -> int:
    """Revoke one machine-face entry by id (soft: enabled=false, audited)."""
    ladder = _build_ladder(args)
    try:
        ok = ladder.revoke(args.entry_id)
    except AutonomyLadderError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    if ok:
        print(f"REVOKED {args.entry_id}")
        return 0
    print(
        f"NOT FOUND in machine face: {args.entry_id} (hand-face entries are revoked by editing .devsquad.yaml)",
        file=sys.stderr,
    )
    return 1


def cmd_autonomy_reset(args: argparse.Namespace) -> int:
    """Reset the session fuse (audited when it was tripped)."""
    ladder = _build_ladder(args)
    was_tripped = ladder.reset_fuse()
    print("fuse reset" if was_tripped else "fuse was not tripped")
    return 0


def register_autonomy_subparser(subparsers: argparse._SubParsersAction) -> None:
    p_autonomy = subparsers.add_parser(
        "autonomy",
        help="Autonomy ladder — allowlist visibility & revocation (V4.11.0 W1)",
    )
    autonomy_sub = p_autonomy.add_subparsers(dest="autonomy_command", required=True, help="Autonomy subcommand")

    p_list = autonomy_sub.add_parser("list", help="Show merged allowlist, fuse state, counters")
    p_list.add_argument("--machine-path", default=None, help="Machine allowlist JSON path override")
    p_list.add_argument("--config-path", default=None, help=".devsquad.yaml path override")
    p_list.set_defaults(func=cmd_autonomy_list)

    p_grant = autonomy_sub.add_parser("grant", help="Persistently grant one allowlist entry (machine face)")
    p_grant.add_argument("--action-type", required=True, choices=sorted(VALID_ACTION_TYPES))
    p_grant.add_argument("--pattern", required=True, help="Glob/prefix/regex pattern (PermissionRule semantics)")
    p_grant.add_argument("--note", default="", help="Human note for the audit trail")
    p_grant.add_argument(
        "--granted-by",
        choices=["user-escalation", "hand-edit"],
        default="user-escalation",
        help="Attribution for the audit trail",
    )
    p_grant.add_argument("--machine-path", default=None, help="Machine allowlist JSON path override")
    p_grant.set_defaults(func=cmd_autonomy_grant)

    p_revoke = autonomy_sub.add_parser("revoke", help="Revoke one machine-face entry by id (soft, audited)")
    p_revoke.add_argument("entry_id", metavar="AL-ID", help="Allowlist entry id")
    p_revoke.add_argument("--machine-path", default=None, help="Machine allowlist JSON path override")
    p_revoke.set_defaults(func=cmd_autonomy_revoke)

    p_reset = autonomy_sub.add_parser("reset", help="Reset the session fuse (audited)")
    p_reset.add_argument("--machine-path", default=None, help="Machine allowlist JSON path override")
    p_reset.set_defaults(func=cmd_autonomy_reset)
