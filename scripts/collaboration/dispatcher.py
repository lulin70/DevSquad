#!/usr/bin/env python3
"""V3 Multi-Agent Collaboration Dispatcher — Unified Entry Point.

Pipeline: Task → Intent → Roles → Coordinator → Workers → Scratchpad
       → Consensus → Compression → Permission → Memory → Result

Implementation notes:
- The class body intentionally keeps only ``__init__`` and the core
  ``dispatch()`` orchestration method.
- Auxiliary concerns (audit logging, status reporting, async execution,
  error handling, shutdown, utility helpers, factory functions) are split
  into single-responsibility mixins/modules under
  ``scripts/collaboration/dispatcher_*.py``.
"""

import logging
import os
import tempfile
import time
from pathlib import Path
from typing import Any, cast

from ._version import __version__
from .dispatch_audit import DispatchAuditLogger
from .dispatch_component_factory import ComponentConfig, ComponentFactory
from .dispatch_hooks import DispatchHooks
from .dispatch_lifecycle import DISPATCH_LIFECYCLE_MAPPING
from .dispatch_models import ROLE_TEMPLATES, DispatchResult
from .dispatch_pre_steps import PreDispatchPipeline
from .dispatch_rbac import DispatchRBAC
from .dispatch_result_assembler import ResultAssembler
from .dispatch_services import MemoryPipelineService, MetricsService, PermissionService, SkillProposalService
from .dispatch_steps import PostDispatchPipeline
from .dispatcher_activation_mixin import DispatcherActivationMixin
from .dispatcher_async_mixin import DispatcherAsyncMixin
from .dispatcher_audit_mixin import DispatcherAuditMixin
from .dispatcher_config import DispatcherConfig
from .dispatcher_error_mixin import DispatcherErrorMixin
from .dispatcher_factory import async_quick_collaborate, create_dispatcher, quick_collaborate
from .dispatcher_lifecycle_mixin import DispatcherLifecycleMixin
from .dispatcher_plugins_mixin import DispatcherPluginsMixin
from .dispatcher_rbac_mixin import DispatcherRBACMixin
from .dispatcher_result_mixin import DispatcherResultMixin
from .dispatcher_status_mixin import DispatcherStatusMixin
from .dispatcher_utils_mixin import DispatcherUtilsMixin
from .enterprise_feature import EnterpriseFeature
from .event_bus import EventBus
from .models import GitContext
from .permission_guard import PermissionLevel
from .usage_tracker import track_usage

logger = logging.getLogger(__name__)


class MultiAgentDispatcher(
    DispatcherAuditMixin,
    DispatcherAsyncMixin,
    DispatcherErrorMixin,
    DispatcherLifecycleMixin,
    DispatcherPluginsMixin,
    DispatcherResultMixin,
    DispatcherStatusMixin,
    DispatcherUtilsMixin,
    DispatcherActivationMixin,
    DispatcherRBACMixin,
):
    """V3 Unified Multi-Agent Collaboration Dispatcher.

    Pipeline: Intent → Roles → Coordinator → Workers → Scratchpad →
    Consensus → Compression → Permission → Memory → Result
    """

    # Class-level type annotations for attributes dynamically assigned
    # in _init_components_from_factory() via setattr().
    coordinator: Any
    scratchpad: Any
    batch_scheduler: Any
    consensus_engine: Any
    compressor: Any
    permission_guard: Any
    warmup_manager: Any
    memory_bridge: Any
    skillifier: Any
    quality_guard: Any
    anchor_checker: Any
    retrospective_engine: Any
    learned_rule_store: Any
    usage_tracker: Any
    report_formatter: Any
    role_matcher: Any
    semantic_matcher: Any
    intent_mapper: Any
    context_manager: Any
    operation_classifier: Any
    skill_registry: Any
    execution_guard: Any
    output_slicer: Any
    ci_feedback: Any
    _perf_monitor: Any
    _concern_loader: Any
    _validator: Any
    _dispatch_history: list[Any]
    _max_history: int
    _result_assembler: Any
    _audit_logger: DispatchAuditLogger | None
    # V4.0.0 P3-1: Autonomous 自主迭代
    autonomous_controller: Any
    # V4.0.0 P3-2: 插件热加载
    plugin_hot_loader: Any

    def __init__(
        self,
        persist_dir: str | None = None,
        enable_warmup: bool = True,
        enable_compression: bool = True,
        enable_permission: bool = True,
        enable_memory: bool = True,
        enable_skillify: bool = True,
        enable_quality_guard: bool = True,
        enable_anchor_check: bool = True,
        enable_retrospective: bool = True,
        enable_usage_tracker: bool = True,
        enable_feedback_loop: bool | str = "auto",
        enable_redis_cache: bool = False,
        enable_execution_guard: bool = True,
        enable_two_stage_review: bool = True,
        enable_redesign_audit: bool = True,
        enable_severity_router: bool = True,
        micro_task_planner: Any = None,
        development_mode: bool = True,
        max_fix_iterations: int = 3,
        severity_router: Any = None,
        judge_agent: Any = None,
        content_cache: Any = None,
        code_graph: Any = None,
        rbac: DispatchRBAC | None = None,
        audit_logger: DispatchAuditLogger | None = None,
        enable_audit_logger: bool = True,
        audit_db_path: str | Path | None = None,
        rbac_fail_closed: bool = True,  # HC-1: fail-closed by default (硬约束: 禁止 fail-open)
        redis_url: str | None = None,
        compression_threshold: int = 100000,
        memory_dir: str | None = None,
        permission_level: PermissionLevel = PermissionLevel.DEFAULT,
        mce_adapter: Any = None,
        llm_backend: Any = None,
        stream: bool = False,
        lang: str = "auto",
        # V4.0.0 P1-2: UI/UX 巡检与视觉回归
        qa_enabled: bool = False,
        qa_pixel_diff_threshold: float = 0.01,
        # V4.0.0 P3-1: Autonomous 自主迭代模式
        autonomous_enabled: bool = False,
        autonomous_max_iterations: int = 20,
        # V4.0.0 P3-2: 插件热加载
        plugins_enabled: bool = False,
        plugins_dropin_dir: str | Path | None = None,
        plugins_no_hot_reload: bool = False,
        # V4.5.4 P12.3 — Module Fiber + Coeffect
        enable_fiber: bool = True,
        enable_coeffect: bool = True,
        enable_modules_cli: bool = True,
        coeffect_failure_strategy: str = "degrade",
        coeffect_max_retries: int = 1,
        # V4.9.0 P2-W4: feature gate — live acceptance-coverage matrix
        # (design: V4.9.0_W4_feature-gate_DESIGN.md, D7). Default off.
        enable_feature_gate: bool = False,
        feature_gate_checklist: str = ".devsquad/acceptance_checklist.json",
        feature_gate_command_timeout_seconds: int = 120,
        # V4.9.0 P2-W3: registration gate — mandatory signals need live
        # ledger tickets (design: V4.9.0_W3_registration-gate_DESIGN.md,
        # D5/D7). Default off.
        enable_registration_gate: bool = False,
        # V4.11.0 W1: autonomy ladder — progressive autonomy for the
        # approval chain (design: V4.11.0_W1_autonomy-ladder_DESIGN.md,
        # D11/D12). Default off → 4.10.0 behavior.
        enable_autonomy: bool = False,
        autonomy_fuse_enabled: bool = True,
        autonomy_fuse_threshold: int = 3,
        autonomy_machine_path: str | Path | None = None,
        autonomy_config_path: str | Path | None = None,
        **kwargs: Any,
    ) -> None:
        """Initialize the Multi-Agent Dispatcher with feature flags and components."""
        self.enable_quality_guard = enable_quality_guard
        self.enable_anchor_check = enable_anchor_check
        self.enable_retrospective = enable_retrospective
        self.enable_usage_tracker = enable_usage_tracker
        self.enable_feedback_loop = enable_feedback_loop
        self.enable_redis_cache = enable_redis_cache
        self.enable_execution_guard = enable_execution_guard
        self.enable_two_stage_review = enable_two_stage_review
        self.enable_redesign_audit = enable_redesign_audit
        self.enable_severity_router = enable_severity_router
        # V4.5.4 P12.3
        self.enable_fiber = enable_fiber
        self.enable_coeffect = enable_coeffect
        self.enable_modules_cli = enable_modules_cli
        self.coeffect_failure_strategy = coeffect_failure_strategy
        self.coeffect_max_retries = coeffect_max_retries
        # V4.9.0 P2-W4 (feature gate)
        self.enable_feature_gate = enable_feature_gate
        self.feature_gate_checklist = feature_gate_checklist
        self.feature_gate_command_timeout_seconds = feature_gate_command_timeout_seconds
        # V4.9.0 P2-W3 (registration gate)
        self.enable_registration_gate = enable_registration_gate
        # V4.11.0 W1 (autonomy ladder)
        self.enable_autonomy = enable_autonomy
        self._autonomy_ladder: Any = None
        if enable_autonomy:
            try:
                from .autonomy_ladder import AutonomyLadder

                self._autonomy_ladder = AutonomyLadder(
                    config_path=autonomy_config_path,
                    machine_path=autonomy_machine_path,
                    fuse_enabled=autonomy_fuse_enabled,
                    fuse_threshold=autonomy_fuse_threshold,
                )
            except ImportError:  # pragma: no cover — broken install, degrade to off
                self.enable_autonomy = False
        # Pre-init: avoid AttributeError before _init_module_fibers() runs.
        self._module_fiber_registry: Any = None
        self._coeffect_resolver: Any = None
        self._module_fibers: dict[str, Any] = {}
        self.development_mode = development_mode
        self.max_fix_iterations = max_fix_iterations
        # V4.4.0: P0-P3 enhancement modules (anti-ghost: instantiated at init)
        self._risk_register: Any = None
        self._viewpoint_registry: Any = None
        self._error_budget_tracker: Any = None
        self._gap_analyzer: Any = None
        self._dora_metrics_collector: Any = None
        self._injected_severity_router = severity_router
        self.micro_task_planner = micro_task_planner
        self.judge_agent = judge_agent
        self.content_cache = content_cache
        self._code_graph = code_graph
        self._rbac = rbac
        self._rbac_fail_closed = rbac_fail_closed
        self.redis_url = redis_url
        self.persist_dir = persist_dir or tempfile.mkdtemp(prefix="mas_v3_")
        self.memory_dir = memory_dir or os.path.join(self.persist_dir, "memory")
        self.enable_warmup = enable_warmup
        self.enable_compression = enable_compression
        self.enable_permission = enable_permission
        self.enable_memory = enable_memory
        self.enable_skillify = enable_skillify
        self.compression_threshold = compression_threshold
        self.permission_level = permission_level
        self.llm_backend = llm_backend
        self.stream = stream
        self.lang = lang
        self.qa_enabled = qa_enabled
        self.qa_pixel_diff_threshold = qa_pixel_diff_threshold
        self.autonomous_enabled = autonomous_enabled
        self.autonomous_max_iterations = autonomous_max_iterations
        self.plugins_enabled = plugins_enabled
        self.plugins_dropin_dir = plugins_dropin_dir
        self.plugins_no_hot_reload = plugins_no_hot_reload

        os.makedirs(self.persist_dir, exist_ok=True)
        os.makedirs(self.memory_dir, exist_ok=True)

        if audit_logger is not None:
            self._audit_logger = audit_logger
        elif enable_audit_logger:
            db_path = Path(audit_db_path) if audit_db_path else None
            if db_path is None:
                db_path = Path(self.persist_dir) / "audit" / "dispatch_audit.db"
                db_path.parent.mkdir(parents=True, exist_ok=True)
            self._audit_logger = DispatchAuditLogger(db_path=db_path)
        else:
            self._audit_logger = None

        self._mce_adapter = mce_adapter

        # Composition-based metrics service (must be created before _init_components_from_factory)
        self.metrics_service = MetricsService()

        # Event bus for decoupled pipeline communication
        self.event_bus = EventBus()

        # V4.0.0 P3-1: 预初始化为 None，确保属性始终存在（避免 disabled 时 AttributeError）
        self.autonomous_controller = None
        # V4.0.0 P3-2: 同样预初始化 plugin_hot_loader
        self.plugin_hot_loader = None

        self._init_components_from_factory()
        # V4.5.4 P12.3 — wire ModuleFiber + Coeffect
        self._init_module_fibers()
        self.enterprise = EnterpriseFeature(
            persist_dir=self.persist_dir,
            quality_guard=self.quality_guard,
            perf_monitor=self._perf_monitor,
            config=kwargs,
        )

        # Initialize DispatchHooks (post-dispatch hooks + post-execution processing)
        self.hooks = DispatchHooks(
            coordinator=self.coordinator,
            enterprise=self.enterprise,
            quality_guard=self.quality_guard,
            perf_monitor=self._perf_monitor,
            anchor_checker=self.anchor_checker,
            output_slicer=self.output_slicer,
            scratchpad=self.scratchpad,
            usage_tracker=self.usage_tracker,
            dispatch_history=self._dispatch_history,
            max_history=self._max_history,
            enable_quality_guard=self.enable_quality_guard,
        )

        # Register event handlers for post-dispatch hooks
        self.event_bus.on("post_dispatch.hooks", self.hooks.post_dispatch_hooks)

        # Composition-based pre-dispatch pipeline
        self.pre_dispatch = PreDispatchPipeline(
            validator=self._validator,
            ci_feedback=self.ci_feedback,
            persist_dir=self.persist_dir,
            usage_tracker=self.usage_tracker,
            intent_mapper=self.intent_mapper,
            context_manager=self.context_manager,
            role_matcher=self.role_matcher,
            semantic_matcher=self.semantic_matcher,
            llm_backend=self.llm_backend,
            concern_loader=self._concern_loader,
            warmup_manager=self.warmup_manager,
            coordinator=self.coordinator,
            anchor_checker=self.anchor_checker,
            retrospective_engine=self.retrospective_engine,
            enable_memory=self.enable_memory,
            scratchpad=self.scratchpad,
            enterprise=self.enterprise,
            resolve_language_fn=self._resolve_language,
            analyze_task_fn=self.analyze_task,
            lang=self.lang,
            # V4.9.0 P2-W4 (feature gate): anchor at pre-steps when enabled.
            enable_feature_gate=self.enable_feature_gate,
            feature_gate_checklist=self.feature_gate_checklist,
        )

        # Composition-based service instances for post-dispatch
        self.permission_service = PermissionService(
            permission_guard=self.permission_guard,
            operation_classifier=self.operation_classifier,
            rbac_engine=self.enterprise.rbac_engine,
            enable_rbac=self.enterprise.enable_rbac,
            metrics_service=self.metrics_service,
        )
        self.memory_pipeline_service = MemoryPipelineService(
            memory_bridge=self.memory_bridge,
            mce_adapter=self._mce_adapter,
            scratchpad=self.scratchpad,
            enable_memory=self.enable_memory,
            enterprise=self.enterprise,
        )
        self.skill_service = SkillProposalService(
            skillifier=self.skillifier,
            enable_skillify=self.enable_skillify,
            skill_registry=self.skill_registry,
        )

        # Composition-based post-dispatch pipeline
        self.post_dispatch = PostDispatchPipeline(
            coordinator=self.coordinator,
            report_formatter=self.report_formatter,
            enterprise=self.enterprise,
            metrics_service=self.metrics_service,
            permission_service=self.permission_service,
            memory_pipeline=self.memory_pipeline_service,
            skill_service=self.skill_service,
            enable_compression=self.enable_compression,
            enable_permission=self.enable_permission,
            enable_feedback_loop=self.enable_feedback_loop,
            enable_two_stage_review=self.enable_two_stage_review,
            enable_redesign_audit=self.enable_redesign_audit,
            enable_severity_router=self.enable_severity_router,
            # V4.9.0 P2-W4 (feature gate): evaluate at Step 23.5 when enabled.
            enable_feature_gate=self.enable_feature_gate,
            feature_gate_checklist=self.feature_gate_checklist,
            feature_gate_command_timeout_seconds=self.feature_gate_command_timeout_seconds,
            # V4.9.0 P2-W3 (registration gate): evaluate at Step 23.6 when
            # enabled; no pre-steps wiring (D8: no anchoring, D10).
            enable_registration_gate=self.enable_registration_gate,
            development_mode=self.development_mode,
            max_fix_iterations=self.max_fix_iterations,
            severity_router=self._injected_severity_router,
            judge_agent=self.judge_agent,
            compressor=self.compressor,
            usage_tracker=self.usage_tracker,
            retrospective_engine=self.retrospective_engine,
            learned_rule_store=self.learned_rule_store,
            anchor_checker=self.anchor_checker,
            llm_backend=self.llm_backend,
            persist_dir=self.persist_dir,
            dispatcher=self,
            event_bus=self.event_bus,
            result_assembler=self._result_assembler,
        )

        # Attach optional cross-cutting concerns to the coordinator
        if self.content_cache is not None:
            self.coordinator.content_cache = self.content_cache
        if self._code_graph is not None:
            self.coordinator.code_graph = self._code_graph

    @classmethod
    def from_config(cls, config: DispatcherConfig) -> "MultiAgentDispatcher":
        """Construct a :class:`MultiAgentDispatcher` from a :class:`DispatcherConfig`.

        This is the recommended entry point for new code. The legacy
        ``__init__`` with 43 kwargs remains supported for backward
        compatibility (5219 existing tests rely on it).

        Equivalence guarantee::

            MultiAgentDispatcher.from_config(config)
            # is equivalent to
            MultiAgentDispatcher(**config.to_init_kwargs())

        See :mod:`scripts.collaboration.dispatcher_config` for the full
        field-by-field documentation.
        """
        return cls(**config.to_init_kwargs())

    def _init_components_from_factory(self) -> None:
        """Initialize all components via ComponentFactory."""
        config = ComponentConfig(
            persist_dir=self.persist_dir,
            memory_dir=self.memory_dir,
            enable_warmup=self.enable_warmup,
            enable_compression=self.enable_compression,
            enable_permission=self.enable_permission,
            enable_memory=self.enable_memory,
            enable_skillify=self.enable_skillify,
            enable_quality_guard=self.enable_quality_guard,
            enable_anchor_check=self.enable_anchor_check,
            enable_retrospective=self.enable_retrospective,
            enable_usage_tracker=self.enable_usage_tracker,
            enable_feedback_loop=self.enable_feedback_loop,
            enable_redis_cache=self.enable_redis_cache,
            enable_execution_guard=self.enable_execution_guard,
            redis_url=self.redis_url,
            compression_threshold=self.compression_threshold,
            permission_level=self.permission_level,
            mce_adapter=self._mce_adapter,
            llm_backend=self.llm_backend,
            stream=self.stream,
            lang=self.lang,
            qa_enabled=self.qa_enabled,
            qa_pixel_diff_threshold=self.qa_pixel_diff_threshold,
            autonomous_enabled=self.autonomous_enabled,
            autonomous_max_iterations=self.autonomous_max_iterations,
            plugins_enabled=self.plugins_enabled,
            plugins_dropin_dir=self.plugins_dropin_dir,
            plugins_no_hot_reload=self.plugins_no_hot_reload,
            autonomy_ladder=self._autonomy_ladder,
        )
        factory = ComponentFactory()
        components = factory.create_all(config)

        # Assign all components as instance attributes
        for name, value in components.items():
            setattr(self, name, value)

        # Initialize ResultAssembler
        self._result_assembler = ResultAssembler(
            concern_loader=self._concern_loader,
            report_formatter=self.report_formatter,
        )

        self.metrics_service.safe_record(lambda m: m.set_build_info(version=__version__))

    def dispatch(
        self,
        task_description: str,
        roles: list[str] | None = None,
        mode: str = "auto",
        dry_run: bool = False,
        use_micro_tasks: bool = False,
        git_context: GitContext | None = None,
        output_style: str | None = None,
        approval_callback: Any | None = None,
        changeset: list[str] | None = None,
        **kwargs: Any,
    ) -> DispatchResult:
        """Core dispatch method - complete multi-Agent collaboration in one call.

        Args:
            task_description: User's task in natural language
            roles: Optional role IDs (None=auto match)
            mode: "auto"/"parallel"/"sequential"/"consensus"/"review"
            dry_run: Simulate without running Workers
            use_micro_tasks: When True and a MicroTaskPlanner is configured,
                decompose the task into 2-5 minute micro-tasks before role
                assignment. The resulting plan is stored in
                ``DispatchResult.micro_task_plan``.
            git_context: V4.4.4 — Optional ``GitContext`` for Branch-as-Context
                injection. When provided, the Git context section is appended
                to the Coordinator prompt and a DECISION entry is written to
                the Scratchpad. ``None`` (default) preserves existing
                behavior (backward compatible).
            output_style: V4.5.0 — Optional output style ("action_first",
                "compact", "detailed"). ``None`` preserves existing behavior.
            approval_callback: V4.5.1 — Optional callable that receives an
                ``ApprovalRequest`` and returns an ``ApprovalResult``. When
                ``None`` (default), all operations are auto-approved (backward
                compatible with V4.5.0).
            changeset: V4.5.20 — Optional list of file paths to review. Only
                consumed when ``mode == "review"``: the changeset is split into
                deterministic bundles (``>5`` files engages the bundler, which
                groups by directory + import chain — so same-directory files
                stay in one bundle; the single threshold authority being
                ``Coordinator.apply_file_bundling``), and one bundle becomes one
                read-only review task. Bundles are exposed as
                ``DispatchResult.details["review_bundles"]``. ``None`` (default)
                or any other mode preserves V4.5.19 behavior exactly.
            **kwargs: Additional options (tenant_id, user_id, etc.)
        """
        track_usage("dispatcher.dispatch", metadata={"mode": mode, "dry_run": dry_run})
        start_time = time.time()
        phase = "dispatch"

        # V3.9-02: Extract user_id for RBAC and audit logging.
        user_id = str(kwargs.get("user_id", "anonymous"))

        # V3.9-02: RBAC permission check (before any work begins).
        permission_result_dict, denied_result = self._check_rbac_permission(user_id, roles, mode, task_description)
        if denied_result is not None:
            return denied_result

        self.metrics_service.safe_record(
            lambda m: (
                m.dispatch_counter.labels(mode=mode, role_count="0").inc(),
                m.tasks_in_progress_gauge.labels(phase=phase).inc(),
            )
        )

        if self.usage_tracker:
            self.usage_tracker.tick("dispatch")

        self._log_audit_dispatch_start(user_id, task_description, roles)

        # V4.4.4: Inject Git context (Branch-as-Context) if provided.
        # Augments the task description seen by the Coordinator prompt and
        # writes a DECISION entry to the Scratchpad. When git_context is
        # None this is a no-op (backward compatible).
        effective_task = task_description
        if git_context is not None:
            effective_task = self._inject_git_context(git_context, task_description)

        # Pre-dispatch steps (shared with async_dispatch)
        pre_result = self.pre_dispatch.execute(
            effective_task, roles, mode, dry_run, start_time, phase, changeset=changeset, **kwargs
        )
        if pre_result.early_return:
            self.metrics_service.safe_record(lambda m: m.tasks_in_progress_gauge.labels(phase=phase).dec())
            self._log_dispatch_end_audit(user_id, False, time.time() - start_time)
            early_result = cast(DispatchResult, pre_result.early_return)
            # V4.9.0: Extracted enrichment to _enrich_early_return_result()
            return self._enrich_early_return_result(
                early_result,
                task_description,
                permission_result_dict,
                git_context,
                output_style,
                approval_callback,
            )

        tenant_ctx = pre_result.tenant_ctx

        # V3.8 #7: Micro-task decomposition (after task analysis, before role assignment)
        micro_task_plan = self._maybe_decompose_task(task_description, use_micro_tasks, kwargs)

        try:
            # Step 8: Execute workers (sync path)
            matched_roles = pre_result.matched_roles
            self.metrics_service.safe_record(
                lambda m: m.workers_active_gauge.labels(worker_type="agent").inc(len(matched_roles))
            )
            exec_result, worker_results, exec_errors, exec_timing = self._execute_workers(
                pre_result.plan, task_description
            )
            self.metrics_service.safe_record(
                lambda m: m.workers_active_gauge.labels(worker_type="agent").dec(len(matched_roles))
            )

            # Post-dispatch steps (shared with async_dispatch)
            result = cast(
                DispatchResult,
                self.post_dispatch.execute(
                    pre_result=pre_result,
                    exec_result=exec_result,
                    worker_results=worker_results,
                    exec_errors=exec_errors,
                    exec_timing=exec_timing,
                    start_time=start_time,
                    phase=phase,
                    **kwargs,
                ),
            )

            if micro_task_plan is not None:
                result.micro_task_plan = micro_task_plan.to_dict()
                result.details["micro_task_plan"] = micro_task_plan.to_dict()

            # V4.5.20 (F4): expose deterministic review metadata.
            self._attach_review_metadata(result, pre_result.plan)

            # V4.9.0 P2-W2: persist terminal signals (findings / failure_class)
            # into the audit event so defect filing can resolve them.
            review_meta = result.details.get("two_stage_review") or {}
            self._log_dispatch_end_audit(
                user_id,
                result.success,
                time.time() - start_time,
                findings=review_meta.get("findings"),
                failure_class=result.details.get("failure_class"),
                feature_gate=result.details.get("feature_gate"),
                registration_gate=result.details.get("registration_gate"),
            )
            self._attach_audit_entries(result)

            # V4.9.0: Extracted enrichment to _enrich_success_result()
            return self._enrich_success_result(
                result,
                task_description,
                permission_result_dict,
                git_context,
                output_style,
                approval_callback,
                dry_run,
            )

        except (ValueError, TypeError, AttributeError) as dispatch_err:
            self._log_dispatch_error_audit(user_id, dispatch_err)
            return self._handle_dispatch_error(
                dispatch_err, task_description, tenant_ctx, phase, start_time, pre_result.lang
            )
        except (ImportError, ModuleNotFoundError) as import_err:
            self._log_dispatch_error_audit(user_id, import_err)
            return self._handle_dispatch_error(
                import_err, task_description, tenant_ctx, phase, start_time, pre_result.lang
            )
        except (RuntimeError, OSError, ConnectionError, TimeoutError) as e:
            self._log_dispatch_error_audit(user_id, e)
            return self._handle_dispatch_error(e, task_description, tenant_ctx, phase, start_time, pre_result.lang)

    def _log_audit_dispatch_start(
        self,
        user_id: str,
        task_description: str,
        roles: list[str] | None,
    ) -> None:
        """Best-effort audit log for dispatch-start events."""
        if self._audit_logger is None:
            return
        try:
            audit_roles = list(roles) if roles else []
            self._audit_logger.log_dispatch_start(
                user_id=user_id,
                task=task_description,
                roles=audit_roles,
            )
        except (ValueError, RuntimeError, OSError) as audit_err:
            logger.warning("Audit log_dispatch_start failed: %s", audit_err)

    # V4.0.0 P1-1: Loop Engineering 五步闭环
    def dispatch_with_loop(
        self,
        task_description: str,
        loop_type: str = "coding",
        max_iterations: int = 50,
    ) -> Any:
        """使用 Loop Engineering 五步闭环执行任务。

        Args:
            task_description: 任务目标
            loop_type: "design" | "coding" | "testing"
            max_iterations: 最大迭代次数
        """
        from .loop_engineering import (
            HandoffAdapter,
            LoopEngineeringConfig,
            LoopKernel,
            LoopType,
        )

        loop_config = LoopEngineeringConfig(
            loop_type=LoopType(loop_type),
            max_iterations=max_iterations,
        )

        handoff = HandoffAdapter(dispatcher=self)
        kernel = LoopKernel(
            config=loop_config,
            handoff_adapter=handoff,
        )

        return kernel.run(task_description)

    # V4.0.0 P1-2: UI/UX 巡检与视觉回归
    def qa_audit_url(self, url: str, **kwargs: Any) -> Any:
        """对指定 URL 执行 UI/UX 巡检。

        Args:
            url: 巡检目标 URL。
            **kwargs: 传递给 Playwright launch 的额外参数。

        Returns:
            UIUXAuditReport。若 uiux_analyzer 未启用或 Playwright 不可用，抛出 RuntimeError。

        Raises:
            RuntimeError: qa_enabled=False 或 Playwright 未安装。
        """
        if not hasattr(self, "uiux_analyzer") or self.uiux_analyzer is None:
            raise RuntimeError("UIUXAnalyzer not enabled. Initialize dispatcher with qa_enabled=True.")
        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise RuntimeError(
                "Playwright is required for qa_audit_url. Install with: pip install playwright && playwright install"
            ) from exc

        with sync_playwright() as p:
            browser = p.chromium.launch(**kwargs)
            try:
                page = browser.new_page()
                page.goto(url, wait_until="networkidle")
                return self.uiux_analyzer.audit(page, url=url)
            finally:
                browser.close()

    def qa_visual_regression(self, baseline: str, current: str) -> Any:
        """对两张图片执行视觉回归检查。

        Args:
            baseline: 基线图片路径。
            current: 当前图片路径。

        Returns:
            DiffResult。若 visual_regression_checker 未启用，抛出 RuntimeError。
        """
        if not hasattr(self, "visual_regression_checker") or self.visual_regression_checker is None:
            raise RuntimeError("VisualRegressionChecker not enabled. Initialize dispatcher with qa_enabled=True.")
        return self.visual_regression_checker.compare(baseline, current)

    # V4.0.0 P3-1: Autonomous 自主迭代模式
    def dispatch_autonomous(
        self,
        objective: str,
        max_iterations: int | None = None,
        auto_resume: bool = False,
        run_id: str | None = None,
    ) -> Any:
        """启动 Autonomous 自主迭代模式。

        4 阶段循环：plan → dev → verify → fix，复用 LoopKernel。
        不绕过 ConsensusEngine 前置共识门（HC-2）。

        Args:
            objective: 迭代目标。
            max_iterations: 最大迭代次数，None 则使用初始化时的配置。
            auto_resume: 是否自动从断点续跑。
            run_id: 可选的运行 ID，用于断点续跑。

        Returns:
            AutonomousRunReport。若 autonomous_controller 未启用，抛出 RuntimeError。

        Raises:
            RuntimeError: autonomous_enabled=False。
        """
        if not self.autonomous_enabled or self.autonomous_controller is None:
            raise RuntimeError(
                "AutonomousLoopController not enabled. Initialize dispatcher with autonomous_enabled=True."
            )

        from .autonomous.loop_controller import AutonomousConfig, AutonomousLoopController

        # 装配 LLM 投票后端（Task #87 收尾：生产路径装配）
        # 优先级: dispatcher.llm_backend > MOKA_API_KEY env var > None (mock 回退)
        llm_backend = self.llm_backend
        if llm_backend is None:
            llm_backend = self._resolve_moka_backend_from_env()

        # 重新构建 config（objective 是运行时参数，不能在 factory 中固定）
        config = AutonomousConfig(
            objective=objective,
            max_iterations=max_iterations or self.autonomous_max_iterations,
            consensus_engine=self.consensus_engine,
            dispatcher=self,
            auto_resume=auto_resume,
            llm_backend=llm_backend,
        )
        # 复用已初始化的 NotesMemory 目录
        controller = AutonomousLoopController(config=config)
        return controller.run(run_id=run_id)

    def _resolve_moka_backend_from_env(self) -> Any:
        """从 MOKA_API_KEY 环境变量自动创建 OpenAIBackend（用于 autonomous LLM 投票）。

        当 dispatcher 本身没有 llm_backend（如 TRAE skill 模式下
        MultiAgentDispatcher() 无参数创建）时，autonomous 投票仍可使用
        Moka AI。key 仅从环境变量读取，不硬编码到代码中。

        Returns:
            OpenAIBackend 或 None（MOKA_API_KEY 未设置或创建失败时）。
        """
        import os

        api_key = os.environ.get("MOKA_API_KEY")
        if not api_key:
            return None
        try:
            from .llm_backend import OpenAIBackend

            return OpenAIBackend(
                api_key=api_key,
                base_url=os.environ.get("MOKA_API_BASE", "https://api.moka-ai.com/v1"),
                model=os.environ.get("MOKA_MODEL", "moka/claude-sonnet-4-6"),
            )
        except (ImportError, OSError, ValueError, RuntimeError) as e:
            # P1-3 (V4.1.2): Narrowed from bare Exception. Import/config/runtime
            # errors are expected fallback triggers; unexpected exceptions
            # should propagate so they are not silently swallowed.
            logger.warning("MOKA backend creation failed, falling back to mock: %s", e)
            return None


__all__ = [
    "DISPATCH_LIFECYCLE_MAPPING",
    "ROLE_TEMPLATES",
    "MultiAgentDispatcher",
    "create_dispatcher",
    "quick_collaborate",
    "async_quick_collaborate",
]
