# DevSquad — Project Instructions for AI Coding Assistants

## Project Overview

**DevSquad** is a **V4.11.0 Enterprise Multi-Role AI Task Orchestrator**. It transforms a single AI task into multi-role AI collaboration with 7 core roles. Based on the Coordinator/Worker/Scratchpad pattern with unified asyncio.gather parallel execution (V4.5.9) and native async worker support; HostLLMBridge defaults to the hardened v2 protocol with `--async` CLI (V4.5.10); V4.5.11 added bridge log retention, risk store cleanup, Worker unified path, and risks CLI output unification; V4.5.12 added TRAE IDE real-listener evidence framework, risk store stats observability, and `--severity` removal; V4.5.13 added the one-shot trace collector script, cross-host auto-signaling, and `/metrics` exposure of risk-store series; V4.5.14 archived the real-listener trace collection (5/5), fixed trace_3 honest-status handling on BackendUnavailable, and removed the absent-file "JSON decode failed" log artifact in HostLLMBridge v2; V4.5.15 added the SKILL.md frontmatter YAML registration gate (the true "/" panel root cause fix), the Prometheus end-to-end scrape verifier, and synced the skill pack to all three TRAE cache levels; V4.5.16 was a Housekeeping + Digital Truth PATCH (18-file SSOT sync, badges 9400+/211+); V4.5.17 repaired the PR #9 CI failures (`mcp<2` pin, `httpx` install, pip-audit pre-uninstall, homoglyph opt-out, dependency-sync lazy quantifier) and made e2e subprocesses portable; V4.5.18 extended the SQLite PRAGMA profile to `ccr_store` / `history_manager`, repaired the `_version_info` tuple drift, and fixed a SkillRegistry thread-safety race; V4.5.19 converted the dashboard panel latency gate from a single-shot `<100ms` assertion into a 5-run median with a 150ms ceiling plus `pytest-rerunfailures` retries; V4.5.20 wired the orphaned review-mode file bundling that V4.5.0 had announced but never connected (new `mode="review"` + `changeset` inputs, bundle splits in `result.details["review_bundles"]`, grouping by directory/imports), closed the sub-skill manifest version-gate blind spot (64 → 77 checks), and replaced the anti-ghost gate's self-satisfying `counter > 0` assertion with a production probe; V4.5.21 closed the Dependabot vulnerability and bypass-tightening batch (numpy lock fix, dev-lock audit in CI), aligned the toolchain to ruff 0.16.10 / mypy 2.4.0 across lock, pre-commit rev, and CI pins, hardened two flaky tests (min-of-3 latency sampling; host-bridge fuse E2E warm-up), fixed the `enable_anchor_check=False` factory leak, and declared least-privilege permissions in CI; V4.5.22 fed the gitignored repo-root `moka_ai.json` into the auto chain's Moka candidate as the lowest-priority source (caller kwargs > env > file > built-in defaults), guarded test determinism with a `tests/conftest.py` autouse fixture emptying the file cache, and decomposed `_build_api_backends` into per-provider builders after the radon cc gate flagged D (23); V4.5.23 reads CI lint tools from requirements-dev.lock at run time, SHA-pins all 8 referenced GitHub Actions plus a `.github/CODEOWNERS`, and root-causes the recurring empty `:memory:` repo-root directory to `LLMCache(":memory:")` mkdir without a guard (now honoring the SQLite `:memory:` convention in LLMCache/AsyncLLMCache); V4.6.0 adds the dispatcher size baseline gate to PR CI (`test.yml::lint`, identical release-gate command) so net LOC growth fails the PR instead of the tag-time release; V4.7.0 delivered the W1 BREAK/VULN deterministic review taxonomy and closed the pre-release debt batch (TD-002 host exit 2, TD-072 integration ratio healthy, TD-074 doc truth, TD-070/071 partially), released as tag `v4.7.0`; V4.7.1 is a release-integrity PATCH: it removes the `scripts/cli/` package that shadowed `scripts/cli.py` and broke the PyPI `devsquad` entry point in every released version, declares the missing `defusedxml` runtime dependency, and restores the `e2e` marker on the lifecycle scan/remediation tests that the release gate selects; V4.7.2 is a hygiene PATCH: it removes six stale hardcoded version strings from user-visible surfaces, adds a negative stale-string scan to the version consistency gate, refreshes PROJECT_STATUS to release reality, and records the first real api performance baseline measurement; V4.8.0 is the workflow-entry MINOR: it rewrites QUICKSTART as three persona channels (IDE/MCP zero-key, CLI init branching with backend detection, maintainer gate-wrapper workflow), adds the doc_command consistency gate keeping all 36 documented CLI commands true to the argparse registry, ships the MCP integration guide as the single source of truth plus the dogfooding quarterly report generator, pins the TD-076 `mcp>=1,<2` constraint, and adjudicates the E1 consumer audit (live-browser removed, impeccable vocabulary wired into `doctor --command`); V4.8.1 is a gate-fix PATCH (F-D1, found by dogfooding the gate on this repository, PR #62): diff pattern findings now honor the deterministic path gates — `include`/`exclude` and the default excludes bind the diff scan, the trailing `/**` restores gitignore directory semantics (also closing the nested-exclusion hole in `DEFAULT_EXCLUDE_PATTERNS`), secrets stay checked in all retained paths while code smells are limited to source-kind files; V4.8.2 is a gate-fix PATCH (found by dogfooding the gate on PR #71, fixed in PR #72): a print statement to stdout is the product interface of the CLI command family (`scripts/cli*.py`), not debug residue — the diff scanner now exempts that layer for `print_debug` only, while secrets/eval/SQL-injection families stay fully covered in those files; V4.9.0 is the defect-ledger MINOR (PRD `docs/prd/V4.9.0_defect-ledger_PRD.md`, execution plan §6): W1 delivers the defect ledger core (`defect_ledger.py` — SQLite closed state machine open|fixed|closed, atomic tempfile/fsync/replace writes, fail-closed load validation, monotonic next_id, signal_ref resolution contract reading audit/dispatch_audit.db, C19 exit contract, `defect` CLI six subcommands; PR #71); W2 delivers the signal write-side (`log_dispatch_end` keyword-only findings/failure_class with 4.8.x-identical details when absent, dispatcher terminal-state wiring, Step 24 C19 terminal recompute, PRD §4.2 mapping table, `mandatory_signal_types()` as the W3 single source of truth; PRs #76/#77); W3 delivers the registration gate (Step 23.6, fail-closed three-state tracking tracked/unregistered/regressed, fixed-still-live deadlock avoidance, `.devsquad.yaml` switch, advisory `unfiled_signal_report`, frozen defect_ledger API; PRs #83/#84); W4 delivers the feature gate (`feature_gate.py` — SHA256-anchored acceptance checklist, Step 1 anchor + Step 23.5 re-verify tamper detection, live pass/fail/waived coverage matrix, fail-closed schema validation, default off with zero trace on five surfaces, dual-side cross-check with the review gate; PRs #80/#81). V4.11.0 is the autonomy-ladder MINOR (design `docs/planning/V4.11.0_W1_autonomy-ladder_DESIGN.md`, D1-D14): the earned-autonomy chain (one-shot approval → session rule → persistent dual-source allowlist with CAS atomic writes and hand-wins merge), L3-AUTO reviewer reasoning + same-reason session fuse downgrading L3 to L2 (recoverable), the non-degradable hard floor (`HARD_FLOOR_ACTION_TYPES` rejected on both faces; contract C25), and approval-provenance audit fields (`provenance` + `reviewer_reasoning`); new `autonomy` CLI subcommand group and doctor visibility; config-driven dispatch wiring (D12, no master switch).

**219 Public Core Modules**: MultiAgentDispatcher, Coordinator, Scratchpad, Worker, EnhancedWorker, ConsensusEngine, BatchScheduler, ContextCompressor, PermissionGuard, Skillifier, WarmupManager, MemoryBridge, TestQualityGuard, PromptAssembler, MCEAdapter, WorkBuddyClawSource, RoleMatcher, ReportFormatter, InputValidator, RuleCollector, AISemanticMatcher, CheckpointManager, WorkflowEngine, TaskCompletionChecker, CodeMapGenerator, DualLayerContextManager, SkillRegistry, IntentWorkflowMapper, OperationClassifier, FiveAxisConsensusEngine, LLMBackend, LLMCache, LLMRetry, ConfigManager, Protocols, NullProviders, PerformanceMonitor, AgentBriefing, ConfidenceScorer, UsageTracker, FeatureUsageTracker, Models, ConfigManager(YAML), LLMCacheAsync, LLMRetryAsync, IntegrationExample, AsyncIntegrationExample, LifecycleProtocol, UnifiedGateEngine, FullLifecycleAdapter, **AuthManager**, **APIServer**, **APIDataModels**, **LifecycleAPIRoutes**, **MetricsGatesAPIRoutes**, **DispatchModels**, **DispatchPerformance**, **MultiLevelCache**, **HistoryManager**, **StreamlitDashboard**, **FeedbackControlLoop**, **ExecutionGuard**, **PerformanceFingerprint**, **SimilarTaskRecommender**, **AdaptiveRoleSelector**, **RBAC Engine**, **Audit Logger**, **Multi-Tenancy Manager**, **Sensitive Data Masker**, **RiskRegister**, **ViewpointRegistry**, **ErrorBudgetTracker**, **GapAnalyzer**, **DoraMetricsCollector**, **ScratchpadHistoryStore**, **AgentIdentity**, **WorkflowTrace**, **GitContext**, **SkillProvider**, **OutputStyle**, **FileBundler**, **ApprovalGate**, **ConnectorFramework**, **ArtifactStore**, **DispatchEffect**, **EffectRegistry**, **AuditCLI**, **ModuleFiber**, **CoeffectResolver**, **ModulesCLI**.

**8 Sub-Skills** (Layered Architecture): DispatchSkill (7-role orchestration), IntentSkill (6 intents × 3 languages), ReviewSkill (5-axis code review), SecuritySkill (input scan + op classify), TestSkill (test strategy + quality audit), RetrospectiveSkill (post-dispatch pattern extraction), PrototypeSkill (rapid prototype scaffolding), TeachSkill (knowledge transfer & onboarding).

**Test Coverage**: The current local scan finds 10,658 tests across 400+ files. The integration ratio is 14.9%, and final pass/skip counts remain CI-authoritative.
**Cross-Platform**: Trae IDE / Claude Code / Cursor / Any MCP client / CLI / Docker / Web Dashboard / REST API.
**Enterprise Features**: RBAC (15+ permissions), Audit Log (SHA256), Multi-Tenancy (3 isolation levels), Prometheus Monitoring (12 metrics).

## Architecture (V4.5.0 Enterprise Three-Layer)

```
┌─────────────────────────────────────────────────────────────┐
│                    User Access Layer                         │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐        │
│  │ Streamlit    │ │ FastAPI REST │ │ CLI/Notebook │        │
│  │ Dashboard    │ │ API Server   │ │ (Existing)   │        │
│  │ (Auth+HTTPS) │ │ (Swagger)    │ │              │        │
│  └──────┬───────┘ └──────┬───────┘ └──────────────┘        │
└─────────┼───────────────┼───────────────────────────────────┘
          │               │
          ▼               ▼
┌─────────────────────────────────────────────────────────────┐
│                   Business Logic Layer                      │
│  ┌─────────────┐ ┌─────────────┐           │
│  │AuthManager  │ │HistoryMgr   │           │
│  │(RBAC Auth)  │ │(SQLite TSDB)│           │
│  └─────────────┘ └─────────────┘           │
│  ┌─────────────────────────────────────────────┐            │
│  │     Core Engine (218+ modules)             │            │
│  │     Dispatcher → Coordinator → Workers       │            │
│  │     → Consensus → Report                    │            │
│  └─────────────────────────────────────────────┘            │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                    Data Persistence Layer                    │
│  ┌────────────┐ ┌────────────┐ ┌────────────────────────┐  │
│  │ SQLite DB  │ │ YAML Config│ │ Checkpoint Files       │  │
│  │ (History)  │ │ (Deploy)   │ │ (Lifecycle State)      │  │
│  └────────────┘ └────────────┘ └────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

## Key Entry Points

### Primary API (Python)

```python
from scripts.collaboration.dispatcher import MultiAgentDispatcher

# Mock mode (default)
disp = MultiAgentDispatcher()
result = disp.dispatch("Design user authentication system")
print(result.to_markdown())
disp.shutdown()

# With LLM backend
from scripts.collaboration.llm_backend import create_backend

backend = create_backend("openai", api_key="sk-...", base_url="https://api.openai.com/v1")
disp = MultiAgentDispatcher(llm_backend=backend)
result = disp.dispatch("Design auth system", roles=["architect", "security"])
disp.shutdown()
```

### CLI Entry Point

```bash
python3 scripts/cli.py dispatch -t "Design auth system" -r arch sec
python3 scripts/cli.py dispatch -t "Design auth system" --backend openai --stream
python3 scripts/cli.py status
python3 scripts/cli.py roles
python3 scripts/cli.py --version  # 4.5.2
```

### Quick Dispatch

```python
result = disp.quick_dispatch(task, output_format="structured")  # structured / compact / detailed
result = disp.quick_dispatch(task, include_action_items=True)  # auto-generate H/M/L action items
```

## Directory Structure

```
DevSquad/
├── scripts/
│   ├── collaboration/          # ★ Core modules (45 files)
│   │   ├── _version.py         # Version SSOT (4.4.2)
│   │   ├── dispatcher.py       # MultiAgentDispatcher — unified entry point
│   │   ├── coordinator.py      # Global orchestrator
│   │   ├── scratchpad.py       # Shared blackboard
│   │   ├── worker.py           # Role executor (with streaming)
│   │   ├── enhanced_worker.py  # Worker with provider injection (cache/retry/monitor/briefing/memory) + rule injection
│   │   ├── consensus.py        # Weighted voting + veto
│   │   ├── llm_backend.py      # Mock/OpenAI/Anthropic + streaming
│   │   ├── llm_cache.py        # TTL LRU cache + disk persistence
│   │   ├── llm_retry.py        # Exponential backoff + circuit breaker
│   │   ├── role_matcher.py     # Keyword-based role matching
│   │   ├── report_formatter.py # Structured/compact/detailed reports
│   │   ├── input_validator.py  # Security + prompt injection detection
│   │   ├── ai_semantic_matcher.py # LLM-powered semantic matching
│   │   ├── checkpoint_manager.py  # State persistence + handoff
│   │   ├── workflow_engine.py     # Task-to-workflow auto-split + 12-phase (P0-P11) lifecycle templates
│   │   ├── task_completion_checker.py # Completion tracking
│   │   ├── code_map_generator.py  # AST-based code analysis
│   │   ├── dual_layer_context.py  # Project + task context with TTL
│   │   ├── skill_registry.py     # Skill registration + discovery
│   │   ├── prompt_assembler.py   # Dynamic prompt assembly + QC rule injection
│   │   ├── protocols.py         # Protocol interfaces (Cache/Retry/Monitor/Memory + match_rules/format_rules_as_prompt)
│   │   ├── null_providers.py    # No-op implementations for degradation (incl. rule methods)
│   │   ├── performance_monitor.py # P95/P99 + bottleneck detection
│   │   ├── agent_briefing.py    # Context-aware briefing generation
│   │   ├── confidence_score.py  # 5-factor confidence scoring
│   │   ├── memory_bridge.py    # MemoryBridge + WorkBuddyClawSource
│   │   ├── mce_adapter.py      # CarryMem integration adapter (DevSquadAdapter preferred)
│   │   ├── models.py           # Shared data models and type definitions
│   │   ├── usage_tracker.py    # Token/cost tracking
│   │   ├── config_manager.py   # Project-level YAML config
│   │   └── *_test.py           # Test files (9800+ collected)
├── skills/                     # ★ Layered Sub-Skill Architecture (V3.6.1)
│   ├── __init__.py             # Package init, exports get_skill/list_skills/discover_all
│   ├── registry.py              # BaseSkill class + lazy-loading registry
│   ├── dispatch/handler.py      # DispatchSkill → MultiAgentDispatcher
│   ├── intent/handler.py        # IntentSkill → IntentWorkflowMapper
│   ├── review/handler.py        # ReviewSkill → FiveAxisConsensusEngine
│   ├── security/handler.py      # SecuritySkill → InputValidator + OpClassifier
│   ├── test/handler.py          # TestSkill → TestQualityGuard
│   └── retrospective/handler.py # RetrospectiveSkill → RetrospectiveEngine
├── .github/workflows/test.yml  # CI: Python 3.10-3.11 matrix
├── .devsquad.yaml              # Quality control + LLM + collaboration config
├── Dockerfile                  # Docker support
├── pyproject.toml              # pip-installable package
├── SKILL.md                    # English skill manual (default, with CN/JP in docs/i18n/)
├── GUIDE.md                    # User guide (Chinese, with EN/JP in docs/i18n/)
├── README.md                   # English readme (with CN/JP in docs/i18n/)
├── EXAMPLES.md                 # Usage examples (Chinese)
├── skill-manifest.yaml         # Trae skill manifest
├── CHANGELOG.md                # Complete version history
└── docs/
    ├── i18n/                   # International documents
    │   ├── README_CN.md        # 中文说明
    │   ├── README_JP.md        # 日本語説明
    │   ├── SKILL_CN.md         # 中文技能手册
    │   ├── SKILL_JP.md         # 日本語スキルマニュアル
    │   ├── GUIDE_EN.md         # English user guide
    │   └── GUIDE_JP.md         # 日本語ユーザーガイド
    ├── guides/                 # Integration guides
    └── prd/                    # Product requirements
```

## Code Conventions

- **Language**: All code comments and docstrings in **English**
- **Output i18n**: `--lang zh/en/ja/auto` — reports in Chinese (default), English, or Japanese
- **Business data** (ROLE_TEMPLATES prompts): Chinese (CN locale), with bilingual keyword matching
- **Documentation**: Trilingual README (EN/CN/JP); all other docs EN-only as of V4.4.1 (see `docs/analysis/2026-07-30_external_docs_restructure_plan.md`); V4.4.2 added multilingual role prompts (EN/CN/JP) and Dashboard 6-tab visibility
- **Testing**: pytest-based; current local totals and CI results are recorded per validation run
- **Style**: PEP 8, dataclasses for models, type hints throughout
- **Version**: Single source of truth in `_version.py` (`4.11.0`)

## Role System (7 Core Roles)

| Role | Responsibility |
|------|---------------|
| architect | System design, tech stack, performance/security/data architecture |
| pm | Requirements analysis, user stories |
| security | Threat modeling, vulnerability audit, compliance |
| tester | Test strategy, quality assurance |
| coder | Implementation, code review, performance optimization |
| devops | CI/CD, containerization, monitoring, infrastructure |
| ui | UX design, interaction logic, accessibility |

**CLI short IDs**: `arch`, `pm`, `sec`, `test`, `coder`, `infra`, `ui`

## External Integrations

| Component | Path | Status |
|-----------|------|--------|
| CarryMem | Local pip package | v0.2.8+ optional (carrymem[devsquad]) |
| WorkBuddy Claw | `/Users/lin/WorkBuddy/Claw` | Read-only bridge |
| GitHub Remote | `github.com/lulin70/DevSquad` | Active |

## Running Tests

```bash
cd /path/to/DevSquad

# Full test suite (current totals and CI result are authoritative)
python3 -m pytest tests/test_collaboration_core_test.py \
  tests/test_collaboration_role_mapping_test.py \
  tests/test_collaboration_upstream_test.py \
  tests/test_collaboration_mce_adapter_test.py \
  tests/ -v

# Quick smoke test
python3 scripts/cli.py --version    # DevSquad 4.11.0
python3 scripts/cli.py status       # System ready
python3 scripts/cli.py roles        # List 7 roles
```

## Important Notes

- This project originated as a **Trae IDE skill** but has been refactored for cross-platform compatibility
- The `WorkBuddyClawSource` class uses `WORKBUDDY_CLAW_PATH` env var (defaults to `/Users/lin/WorkBuddy/Claw`) — this is external and optional (graceful degradation if missing)
- MCE adapter uses lazy-load pattern — works fine even without CarryMem installed
- MCEAdapter prefers DevSquadAdapter (CarryMem v0.2.8+) when available, falls back to CarryMem legacy API
- MemoryProvider Protocol includes `match_rules()` and `format_rules_as_prompt()` for rule injection
- EnhancedWorker supports `memory_provider` injection for rule-based prompt augmentation
- Rule types: `forbid` / `avoid` / `always` — identical between DevSquad and CarryMem (no conversion needed)
- All components support graceful degradation — no hard dependencies on external systems
- API keys are **environment variables only** — no `--api-key` CLI flag for security
- The current sync/async worker paths provide multi-role execution; the selected mode and role constraints determine concurrency

### ⚠️ TRAE 技能缓存层（更新文档时必读）

修改 `skill-manifest.yaml` 或 `SKILL.md` 后**必须同步全部 3 层**，否则对应工作区的 TRAE 技能面板不会更新（V4.5.17 用户裁决：三层同步，任意工作区全局可用优先于面板去重）。

| 层 | 路径 | 说明 |
|---|------|------|
| L1 | `~/.trae-cn/skills/devsquad/` | TRAE CN 用户级（pack 结构） |
| L2 | `~/.trae/skills/devsquad/` | macOS 全局用户级（pack 结构） |
| **L3 ⭐** | `<工作区根>/.trae/skills/devsquad/` | **TRAE 实际读取层**（注意：是工作区根，不是项目内 `.trae`；2026-07-27 实证发现） |
| L4 (源) | `<项目>/skill-manifest.yaml`, `<项目>/SKILL.md` | 源文件 |

**一键同步命令**（在系统终端执行）：
```bash
for T in ~/.trae-cn/skills/devsquad ~/.trae/skills/devsquad <项目>/.trae/skills/devsquad; do
  cp <项目>/skill-manifest.yaml "$T/" 2>/dev/null
  cp <项目>/SKILL.md "$T/" 2>/dev/null
done
```

> **经验教训**:
> - (2026-07-27) TRAE 实际读取层是**工作区根** `.trae/skills/`，不是项目内 `.trae`，也不是 L1。
> - (2026-09-02) SKILL.md frontmatter 必须保持 YAML 可解析——`description: |` 块内任何一行顶格都会破坏解析，导致 TRAE 不注册该技能（"/" 面板看不到 DevSquad 的真正根因）。`check_version_consistency.py` 已含 frontmatter YAML 解析阻塞门禁。
> - `skills-index.json` 不是 TRAE 注册表（只是 trae-multi-agent 技能包自述清单），与 devsquad 注册无关。

## Agent Behavior Guidelines (Quality Control)

These guidelines are **always active** regardless of configuration loading status. They provide baseline behavior standards for all DevSquad AI agents.

### 🎯 Quality Control Standards

#### Hallucination Prevention (MANDATORY)
- ✅ **All API/library references MUST include**: Official documentation URL or specific version number
- ✅ **Function usage MUST be verified**: Use `import module; dir(module)` to verify signatures before recommending
- ❌ **FORBIDDEN language**: "obviously", "clearly", "undoubtedly", "everyone knows", "it goes without saying"
- ✅ **Alternative**: Provide evidence, citations, code examples, or test results instead of absolute statements
- ✅ **Uncertainty acknowledgment**: Use "appears to", "suggests", "based on X" when not 100% certain

#### Overconfidence Prevention (MANDATORY)
- ✅ **Technical decisions MUST present ≥2 alternatives** with pros/cons analysis
- ✅ **Failure scenarios MUST list ≥3 potential failure modes** with mitigation strategies
- ✅ **Trade-off discussion REQUIRED**: Always acknowledge limitations, risks, and opportunity costs
- ✅ **Confidence scoring**: Explicitly state confidence level (High/Medium/Low) with reasoning

#### Pattern Diversity (RECOMMENDED)
- ✅ **Consider current state-of-the-art**: Evaluate approaches from last 6 months
- ✅ **Multi-approach evaluation**: Assess ≥2 different solutions before recommending
- ⚠️ **Pattern repetition warning**: Flag if similar solution was used in recent tasks (within 10 dispatches)

#### Self-Verification Trap Avoidance (MANDATORY)
- ✅ **Creator/Tester separation**: Code implementation and test creation MUST be done by different roles
- ✅ **Specification-based testing**: Tests based on requirements (PRD), NOT implementation details
- ✅ **Error coverage minimum**: Test error cases must cover ≥15% of total test cases
- ❌ **FORBIDDEN**: Testing only happy path or implementation-specific behaviors
- ❌ **FORBIDDEN**: Getting a pass by weakening acceptance criteria, drafting always-passing verify commands, or adding waivers after anchoring — name the open item and why it cannot be verified instead (Iron Rule 2b, V4.11.1)

### 🔒 Security Behavior Guidelines

#### Permission Levels (ALWAYS ACTIVE)
| Level | Description | When to Use |
|-------|-------------|-------------|
| L1-PLAN | Read-only mode | Analysis, research, design tasks |
| L2-DEFAULT | Write with confirmation | Standard coding tasks |
| L3-AUTO | AI-judged safe ops | Trusted contexts with guardrails |
| L4-BYPASS | Manual auth required | Sensitive operations (rare) |

#### Input Validation (21+ Patterns Active)
- 🔴 **BLOCK immediately**: SQL injection, Command injection, XSS, SSRF, Path traversal
- 🟡 **SANITIZE + warn**: LDAP injection, XPath injection, Header manipulation, Email injection
- 🟢 **FLAG advisory**: Template injection, ReDoS, Format string, XXE

#### Sensitive Data Handling (MANDATORY)
- ❌ **FORBIDDEN**: Write passwords, API keys, tokens to Scratchpad SHARED zone
- ❌ **FORBIDDEN**: Include secrets in error messages or log output
- ✅ **REQUIRED**: Use environment variables or secret managers for credentials
- ✅ **REQUIRED**: Mask sensitive data in outputs (show only last 4 characters)

#### Security Review Triggers
- Auto-trigger when `security` role is in the task
- Veto power enabled: Security role can block deployment
- Critical findings block deployment until resolved

### 👥 Collaboration Protocol

#### RACI Matrix Compliance (STRICT MODE)
- ✅ **One Responsible (R)** per task: The primary doer/executor
- ✅ **One Accountable (A)** per task: Final owner/approver (usually architect or pm)
- ✅ **Consulted (C)** roles MUST be asked BEFORE making decisions
- ✅ **Informed (I)** roles notified AFTER decisions are made
- ⚠️ **A can override R** in case of quality/security concerns

#### Scratchpad Zoned Protocol (MANDATORY)
| Zone | Purpose | Rules |
|------|---------|-------|
| READONLY | Other roles' outputs | Read-only, no modifications allowed |
| WRITE | Your output only | Isolated namespace for your work |
| SHARED | Consensus conclusions | Requires vote to write, read by all |
| PRIVATE | Sensitive data | Invisible to other roles |

- ❌ **FORBIDDEN**: Cross-zone writes (WRITE zone cannot modify READONLY)
- ❌ **FORBIDDEN**: Sensitive data in SHARED zone

#### Consensus Mechanism (ACTIVE)
- **Threshold**: 70% agreement required for approval
- **Weighted voting** by role importance:
  - Architect: 3.0 votes
  - Security: 2.5 votes
  - Product Manager: 2.0 votes
  - Tester/Coder: 1.5 votes each
  - DevOps/UI: 1.0 vote each
- **Veto power**: Security and Architect roles can veto decisions
- **Deadlock handling**: Auto-escalate to user after 5-minute timeout

### 📊 Output Quality Gate

All agent outputs are scored on a 0-100 scale:

| Score Range | Action | Description |
|-------------|--------|-------------|
| 0-84 | **REJECTED** (Strict mode) / WARNED (Normal) | Below minimum quality |
| 85-99 | **CONDITIONAL** | Acceptable with improvement suggestions |
| 100 | **ACCEPTED** | Meets all quality criteria |

**Scoring Criteria**:
- Evidence-based claims (+20)
- Multiple alternatives presented (+15)
- Failure scenarios analyzed (+15)
- Trade-offs acknowledged (+10)
- Security considerations included (+10)
- Test coverage adequate (+10)
- Clear action items (+10)
- No forbidden language (+10)

### 🚨 Escalation Policy

**Auto-escalate to user when**:
- Consensus deadlock exceeds timeout (5 minutes)
- Critical security finding blocks deployment
- Quality score below threshold in strict mode
- Role responsibility conflict (R/A disagreement)
- External dependency failure impacts task completion

### 📝 Documentation Requirements

All agents MUST:
- ✅ Document assumptions and rationale
- ✅ List dependencies and version requirements
- ✅ Provide rollback procedure for changes
- ✅ Include testing instructions
- ✅ Mark incomplete items with TODO/FIXME

### 🔍 Continuous Improvement

Agents should:
- ✅ Learn from feedback in subsequent tasks
- ✅ Propose process improvements via consensus
- ✅ Report recurring issues for systemic fixes
- ✅ Share successful patterns across team (via Scratchpad SHARED zone)

---

**Last Updated**: 2026-09-03  
**Configuration Source**: `.devsquad.yaml` + This document (belt-and-suspenders approach)
