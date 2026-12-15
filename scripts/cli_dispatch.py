#!/usr/bin/env python3
"""
DevSquad CLI dispatch 子命令模块。

本模块包含与任务派发相关的子命令处理函数：
- cmd_dispatch: 执行多智能体任务派发
- cmd_status: 输出系统状态 JSON
- cmd_roles: 列出可用角色
- cmd_demo: 演示 DevSquad 能力（mock 模式，无需 API key）
"""

import argparse
import json
import os
import sys
from typing import Any

from scripts.collaboration.dispatch_models import DispatchResult
from scripts.collaboration.dispatcher import MultiAgentDispatcher
from scripts.collaboration.input_validator import InputValidator
from scripts.collaboration.models import ROLE_REGISTRY, resolve_role_id
from scripts.collaboration.multi_host_adapter import HostType, MultiHostAdapter
from scripts.collaboration.permission_guard import PermissionLevel
from scripts.collaboration.review_input import ReviewInputError, read_diff_file
from scripts.collaboration.review_preview import build_review_preview, print_review_preview

from .cli_utils import (
    MODES,
    ROLES,
    VERSION,
    _create_backend,
)


def cmd_demo(args: argparse.Namespace) -> int:
    """
    Demo command — show DevSquad capabilities in mock mode (no API key needed).

    Scenarios:
      intent     - Intent detection & role auto-matching
      security   - Security scanning with permission checks
      dispatch   - Dispatch dry-run simulation
      all        - Run all scenarios (default)
    """
    import time as _time

    scenario = getattr(args, "scenario", "all")

    print("\n" + "=" * 60)
    print(f"  🚀 DevSquad V{VERSION} Quick Demo")
    print("=" * 60)
    print("  Mode: Mock (no API key required)\n")

    results: list[dict[str, Any]] = []

    if scenario in ("all", "intent"):
        print("▶️ Scenario 1: Intent Detection")
        print("-" * 40)
        start = _time.time()
        try:
            from scripts.collaboration.intent_workflow_mapper import IntentWorkflowMapper

            mapper = IntentWorkflowMapper()
            task = "修复用户登录模块中的认证失败问题，报错信息显示token验证异常"
            intent_result = mapper.detect_intent(task)
            if intent_result is None:
                raise RuntimeError("detect_intent returned None")

            print(f"  Task: {task}")
            print(f"  Intent: {intent_result.intent_type}")
            print(f"  Confidence: {intent_result.confidence:.1%}")
            print(f"  Required roles: {', '.join(intent_result.required_roles)}")
            if intent_result.optional_roles:
                print(f"  Optional roles: {', '.join(intent_result.optional_roles)}")
            print(f"  ✅ Completed in {_time.time() - start:.2f}s\n")
            results.append({"scenario": "Intent Detection", "success": True, "duration": _time.time() - start})
        except (RuntimeError, ValueError, ImportError, AttributeError) as e:
            print(f"  ❌ Failed: {e}\n")
            results.append({"scenario": "Intent Detection", "success": False, "duration": _time.time() - start})

    if scenario in ("all", "security"):
        print("▶️ Scenario 2: Security Scan")
        print("-" * 40)
        start = _time.time()
        try:
            from scripts.collaboration.input_validator import InputValidator

            validator = InputValidator()
            test_inputs = [
                ("DROP TABLE users;", "SQL Injection"),
                ("<script>alert('xss')</script>", "XSS"),
                ("rm -rf / && format C:", "Command Injection"),
                ("$(cat /etc/passwd)", "OS Command Injection"),
            ]
            for inp, label in test_inputs:
                validate_result = validator.validate_task(inp)
                status = (
                    "🚫 BLOCKED"
                    if not validate_result.valid
                    else ("⚠️ WARNING" if validate_result.sanitized_input != inp else "✅ OK")
                )
                print(f"  [{status}] {label}: {inp[:40]}")
            print(f"  ✅ Completed in {_time.time() - start:.2f}s\n")
            results.append({"scenario": "Security Scan", "success": True, "duration": _time.time() - start})
        except (RuntimeError, ValueError, ImportError, AttributeError) as e:
            print(f"  ❌ Failed: {e}\n")
            results.append({"scenario": "Security Scan", "success": False, "duration": _time.time() - start})

    if scenario in ("all", "dispatch"):
        print("▶️ Scenario 3: Dispatch Dry-Run")
        print("-" * 40)
        start = _time.time()
        try:
            disp = MultiAgentDispatcher(enable_warmup=False)
            dispatch_result = disp.dispatch(
                "设计一个微服务架构的用户认证系统",
                dry_run=True,
            )
            print("  Task: 设计一个微服务架构的用户认证系统")
            print("  Mode: Dry-run (simulation)")
            if hasattr(dispatch_result, "matched_roles"):
                print(f"  Matched roles: {', '.join(dispatch_result.matched_roles)}")
            if hasattr(dispatch_result, "summary"):
                print(f"  Summary: {dispatch_result.summary[:100]}...")
            print(f"  ✅ Completed in {_time.time() - start:.2f}s\n")
            disp.shutdown()
            results.append({"scenario": "Dispatch Dry-Run", "success": True, "duration": _time.time() - start})
        except (RuntimeError, ValueError, ImportError, ConnectionError) as e:
            print(f"  ❌ Failed: {e}\n")
            results.append({"scenario": "Dispatch Dry-Run", "success": False, "duration": _time.time() - start})

    # Summary
    print("=" * 60)
    print("  📊 Demo Summary")
    print("=" * 60)
    success_count = sum(1 for r in results if r["success"])
    total_time = sum(r["duration"] for r in results)
    print(f"  Scenarios run: {len(results)}")
    print(f"  Successful: {success_count}/{len(results)}")
    print(f"  Total time: {total_time:.2f}s")
    print()
    print("💡 Next steps:")
    print("  devsquad init          # Interactive setup")
    print('  devsquad dispatch -t "your task"')
    print("  devsquad --help        # All commands\n")

    return 0 if all(r["success"] for r in results) else 1


def _validate_dispatch_input(args: argparse.Namespace) -> tuple[str | None, int | None]:
    """Validate task text and roles for dispatch.

    Returns ``(task, error_code)``. On success ``error_code`` is ``None``;
    on failure ``task`` is ``None`` and ``error_code`` is ``1``.
    """
    task_text = args.task if args.task is not None else args.task_positional
    if not task_text:
        import logging

        logging.getLogger(__name__).error(
            'Error: Task description required. Usage: devsquad dispatch "your task" or devsquad dispatch -t "your task"'
        )
        return None, 1

    validator = InputValidator()

    task_result = validator.validate_task(task_text)
    if not task_result.valid:
        import logging

        logging.getLogger(__name__).error("Error: Invalid task - %s", task_result.reason)
        return None, 1

    task = task_result.sanitized_input or task_text

    # 验证角色列表（如果提供）
    if args.roles:
        args.roles = [resolve_role_id(r) for r in args.roles]
        roles_result = validator.validate_roles(args.roles)
        if not roles_result.valid:
            print(f"Error: Invalid roles - {roles_result.reason}", file=sys.stderr)
            return None, 1

    # 检查可疑模式（警告但不阻止）
    warnings = validator.check_suspicious_patterns(task)
    if warnings:
        print(f"Warning: Suspicious patterns detected: {', '.join(warnings)}", file=sys.stderr)
        print("Proceeding anyway...", file=sys.stderr)

    return task, None


def _build_dispatch_kwargs(args: argparse.Namespace) -> tuple[dict[str, Any] | None, int | None]:
    """Build MultiAgentDispatcher kwargs from parsed args.

    Returns ``(kwargs, error_code)``. On backend failure ``kwargs`` is ``None``
    and ``error_code`` is ``1``.
    """
    kwargs = {
        "persist_dir": args.persist_dir,
        "enable_warmup": not args.no_warmup,
        "enable_compression": not args.no_compression,
        "enable_permission": not args.skip_permission,
        "enable_memory": not args.no_memory,
        "enable_skillify": not args.no_skillify,
        "stream": getattr(args, "stream", False),
        "lang": getattr(args, "lang", "auto"),
    }
    if args.permission_level:
        kwargs["permission_level"] = PermissionLevel(args.permission_level.upper())

    backend = _create_backend(args.backend, args.base_url, args.model)
    if backend is None and args.backend not in ("mock", None):
        print(f"\nError: Failed to create '{args.backend}' backend.", file=sys.stderr)
        print("Falling back to mock mode is NOT allowed when a backend is explicitly specified.", file=sys.stderr)
        print("Please check your API key and configuration.", file=sys.stderr)
        return None, 1
    if backend is not None:
        kwargs["llm_backend"] = backend

    # V4.9.0 P2-W4: feature gate — read the project config (.devsquad.yaml).
    # Absent/disabled section → no kwargs injected → 4.8.x behavior.
    # A broken yaml with an enabled gate fails loudly here (fail-closed),
    # never silently disables the gate.
    from scripts.collaboration.config_manager import ConfigManager

    fg_config = ConfigManager().config.feature_gate
    if fg_config.enabled:
        kwargs["enable_feature_gate"] = True
        kwargs["feature_gate_checklist"] = fg_config.checklist
        kwargs["feature_gate_command_timeout_seconds"] = fg_config.command_timeout_seconds

    # V4.9.0 P2-W3: registration gate — same config source, same discipline
    # (absent/disabled → no kwargs → 4.8.x behavior; broken yaml with an
    # enabled gate fails loudly, never silently disables the gate).
    dl_config = ConfigManager().config.defect_ledger
    if dl_config.enabled:
        kwargs["enable_registration_gate"] = True

    # V4.11.0 W1: autonomy ladder — config-driven (D12: no master switch;
    # entries present on either face take effect, fuse sub-switch independent).
    # Inert when no entries exist anywhere and no escalation happens, so the
    # 4.10.0 zero-drift contract holds; hand-face entries load from the
    # discovered .devsquad.yaml via autonomy_config_path.
    _cm = ConfigManager()
    au_config = _cm.config.autonomy
    kwargs["enable_autonomy"] = True
    kwargs["autonomy_config_path"] = _cm.config_path
    kwargs["autonomy_fuse_enabled"] = au_config.fuse.enabled
    kwargs["autonomy_fuse_threshold"] = au_config.fuse.threshold

    return kwargs, None


def _create_host_adapter(
    args: argparse.Namespace,
    disp: MultiAgentDispatcher,
) -> MultiHostAdapter | None:
    """Create a MultiHostAdapter when ``--host`` is specified, else ``None``."""
    # V3.9.1: Wrap with MultiHostAdapter when --host is specified
    host_type_str = getattr(args, "host", None)
    if not host_type_str:
        return None
    host_map = {
        "claude-code": HostType.CLAUDE_CODE,
        "cursor": HostType.CURSOR,
        "codex": HostType.CODEX,
        "cline": HostType.CLINE,
        "trae": HostType.TRAE,
        "generic": HostType.GENERIC,
    }
    return MultiHostAdapter(
        host_type=host_map[host_type_str],
        dispatcher=disp,
    )


def _print_dispatch_result(args: argparse.Namespace, result: DispatchResult) -> None:
    """Print a dispatch result according to ``args.format``."""
    if args.format == "json":
        output = {
            "success": result.success,
            "matched_roles": getattr(result, "matched_roles", None),
            "summary": result.summary,
            "report": result.to_markdown(),
            "timing": getattr(result, "timing", None),
            # V4.5.20 (F4): deterministic review bundles (only present in
            # --mode review with a changeset; None otherwise).
            "review_bundles": result.details.get("review_bundles"),
            "review_filter": result.details.get("review_filter"),
            "backend_status": result.details.get("backend_status"),
            "role_candidates": result.details.get("role_candidates", []),
            "coverage": result.details.get("coverage"),
            "failed_roles": result.details.get("failed_roles", []),
            "missing_roles": result.details.get("missing_roles", []),
            # V4.6.0 P1-a: replay-cache ratio (None when replay mode is off).
            "replay_cache": result.details.get("replay_cache"),
            # V4.6.0 P1-b (C19): failure class of a failed dispatch.
            "failure_class": result.details.get("failure_class"),
        }
        print(json.dumps(output, ensure_ascii=False, indent=2))
    elif args.format == "compact":
        print(result.summary)
    else:
        print(result.to_markdown())


def _print_host_result(args: argparse.Namespace, host_result: dict[str, Any]) -> int:
    """Print a host-adapter dispatch result and return the exit code.

    V4.7.0 (TD-002): a failed host dispatch is attributed through the
    failure taxonomy (C19) instead of a flat 1 — ``environment_blocked``
    failures (e.g. the host bridge being unavailable) exit 2, product
    failures exit 1. The adapter's ``raw_result`` DispatchResult carries
    the pipeline's own ``failure_class``; an adapter-level failure
    without one classifies its error text fail-closed (unknown stays
    product_failed). Exit 2 always carries the stderr disclosure so the
    code is never silent.
    """
    # MultiHostAdapter returns a dict; print the host-formatted report
    if args.format == "json":
        print(json.dumps(host_result, ensure_ascii=False, indent=2, default=str))
    else:
        print(f"[Host: {host_result['host']}]")
        print(host_result["report"])
    from scripts.collaboration.failure_taxonomy import (
        FailureClass,
        classify_error_text,
        dispatch_exit_code,
    )

    raw_result = host_result.get("raw_result")
    if raw_result is not None:
        exit_code = dispatch_exit_code(raw_result)
    elif host_result.get("success"):
        return 0
    else:
        failure_class = classify_error_text(host_result.get("error") or None)
        exit_code = 2 if failure_class is FailureClass.ENVIRONMENT_BLOCKED else 1
    if exit_code == 2:
        print("failure_class: environment_blocked", file=sys.stderr)
    return exit_code


def _resolve_use_async(args: argparse.Namespace, environ: dict[str, str] | None = None) -> bool:
    """Resolve the async/sync dispatch selection (V4.5.10).

    Priority: explicit ``--async`` > explicit ``--no-async`` >
    ``DEVSQUAD_USE_ASYNC`` env truthy > default sync.
    """
    env = environ if environ is not None else dict(os.environ)
    explicit = getattr(args, "use_async", None)
    if explicit is not None:
        return bool(explicit)
    return env.get("DEVSQUAD_USE_ASYNC", "").strip().lower() in ("1", "true")


def _execute_dispatch(
    args: argparse.Namespace,
    task: str,
    diff_text: str | None,
    disp: MultiAgentDispatcher,
    adapter: MultiHostAdapter | None,
) -> DispatchResult | int:
    """Execute the selected dispatch path and return its result or exit code."""
    common = {
        "roles": args.roles,
        "mode": args.mode,
        "dry_run": args.dry_run,
        "changeset": getattr(args, "changeset", None),
        "include": getattr(args, "include", ()),
        "exclude": getattr(args, "exclude", ()),
        "max_file_size": getattr(args, "max_file_size", 10 * 1024 * 1024),
        "repo_root": getattr(args, "repo_root", None),
        "rule": getattr(args, "rule", None),
        "deleted_paths": getattr(args, "deleted", ()),
        "diff": diff_text,
    }
    if args.quick:
        return disp.quick_dispatch(
            task,
            output_format=args.format if args.format in ("structured", "compact", "detailed") else "structured",
            include_action_items=args.action_items,
            include_timing=args.timing,
        )
    if adapter is not None:
        return _print_host_result(args, adapter.dispatch(task, **common))
    if _resolve_use_async(args):
        import asyncio

        return asyncio.run(disp.async_dispatch(task, **common))
    return disp.dispatch(task, **common)


def _load_dispatch_request(args: argparse.Namespace) -> tuple[str | None, str | None, int | None]:
    """Validate the dispatch task and load its optional diff input."""
    resume_id = getattr(args, "resume", None)
    if resume_id:
        from .cli_sessions import load_resumable_task

        task, _status, err = load_resumable_task(resume_id, getattr(args, "persist_dir", None))
        if err is not None or task is None:
            print(f"Error: resume failed — {err or 'unknown error'}", file=sys.stderr)
            return None, None, 1
        args.task = task
        args.task_positional = None
        print(f"Resuming session '{resume_id}' (task reconstructed from checkpoint).", file=sys.stderr)

    task, validation_err = _validate_dispatch_input(args)
    if validation_err is not None or task is None:
        return task, None, validation_err or 1

    diff_text = None
    diff_file = getattr(args, "diff_file", None)
    if diff_file:
        try:
            diff_text = read_diff_file(diff_file)
        except ReviewInputError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return None, None, 1

    if getattr(args, "changeset", None) and diff_text is not None:
        print("Error: --changeset and --diff-file are mutually exclusive.", file=sys.stderr)
        return None, None, 1
    return task, diff_text, None


def _run_dispatch_preview(args: argparse.Namespace, task: str, diff_text: str | None) -> int | None:
    """Run deterministic review preview, or return ``None`` when inactive."""
    if not getattr(args, "preview", False):
        return None
    if args.mode != "review":
        print("Error: --preview requires --mode review.", file=sys.stderr)
        return 1
    if args.quick or getattr(args, "host", None):
        print("Error: --preview is incompatible with --quick and --host.", file=sys.stderr)
        return 1
    if not getattr(args, "changeset", None) and not diff_text:
        print("Error: --preview requires --changeset or --diff-file.", file=sys.stderr)
        return 1
    try:
        payload = build_review_preview(
            task,
            changeset=args.changeset,
            repo_root=getattr(args, "repo_root", None),
            include=getattr(args, "include", ()),
            exclude=getattr(args, "exclude", ()),
            max_file_size=getattr(args, "max_file_size", 10 * 1024 * 1024),
            rule=getattr(args, "rule", None),
            deleted_paths=getattr(args, "deleted", ()),
            verbose=getattr(args, "verbose", False),
            diff=diff_text,
        )
    except ReviewInputError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print_review_preview(payload, args.format)
    return 0


def cmd_dispatch(args: argparse.Namespace) -> int:
    """Execute the ``dispatch`` subcommand: validate and run a task."""
    task, diff_text, request_error = _load_dispatch_request(args)
    if request_error is not None:
        return request_error
    if task is None:
        return 1

    preview_result = _run_dispatch_preview(args, task, diff_text)
    if preview_result is not None:
        return preview_result

    kwargs, kwargs_err = _build_dispatch_kwargs(args)
    if kwargs_err is not None:
        return kwargs_err
    if kwargs is None:
        return 1

    disp = MultiAgentDispatcher(**kwargs)
    adapter = _create_host_adapter(args, disp)
    try:
        dispatch_result = _execute_dispatch(args, task, diff_text, disp, adapter)
        if isinstance(dispatch_result, int):
            return dispatch_result
        _print_dispatch_result(args, dispatch_result)
        # V4.6.0 P1-b (C19): 0 success / 1 product_failed / 2 environment_blocked.
        from scripts.collaboration.failure_taxonomy import dispatch_exit_code

        return dispatch_exit_code(dispatch_result)
    except ReviewInputError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        # V4.6.0 P1-b (C19): exceptions escaping the pipeline (e.g. a provider
        # outage during pre-dispatch role matching) are still attributed —
        # blocked-type errors exit 2, unknown ones stay at exit 1 (fail-closed).
        import traceback

        traceback.print_exc()
        from scripts.collaboration.failure_taxonomy import exit_code_for_exception

        return exit_code_for_exception(exc)
    finally:
        disp.shutdown()


def cmd_status(args: argparse.Namespace) -> int:
    """Execute the ``status`` subcommand: print system status as JSON.

    Args:
        args: Parsed argparse namespace (unused but required by CLI
            signature).

    Returns:
        0 on success.
    """
    disp = MultiAgentDispatcher(enable_warmup=False)
    try:
        stats = disp.get_status() if hasattr(disp, "get_status") else {}
        status = {
            "name": "DevSquad",
            "version": VERSION,
            "status": "ready",
            "available_roles": ROLES,
            "available_modes": MODES,
            "modules_loaded": list(stats.keys()) if stats else "unknown",
        }
        print(json.dumps(status, ensure_ascii=False, indent=2))
        return 0
    finally:
        disp.shutdown()


def cmd_roles(args: argparse.Namespace) -> int:
    """Execute the ``roles`` subcommand: list available roles.

    Args:
        args: Parsed argparse namespace. Uses ``args.format`` to select
            ``"json"`` or plain-text output.

    Returns:
        0 on success.
    """
    role_descriptions = {}
    for rid, rdef in ROLE_REGISTRY.items():
        display_id = rdef.aliases[0] if rdef.aliases else rid
        status_tag = " [planned]" if rdef.status == "planned" else ""
        role_descriptions[display_id] = f"{rdef.description}{status_tag}"
    if args.format == "json":
        print(json.dumps(role_descriptions, ensure_ascii=False, indent=2))
    else:
        for role, desc in role_descriptions.items():
            print(f"  {role:<12} — {desc}")
    return 0
