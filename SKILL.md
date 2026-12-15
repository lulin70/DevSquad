---
name: devsquad
slug: devsquad
version: 4.11.0
description: |
  DevSquad V4.11.0 — Multi-Role AI Orchestration Skill.
  Not a single-capability tool: coordinates 7 available roles + 8 atomic sub-skills
  (dispatch/intent/review/security/test/retrospective/prototype/teach).
  One task → task-matched multi-role collaboration → consensus conclusion.
  
  V4.11.0 Key Feature: Autonomy Ladder — earned autonomy for the approval chain
  (one-shot approval → session rule → persistent dual-source allowlist), L3-AUTO
  reviewer reasoning + same-reason session fuse, non-degradable hard floor
  (C25), and approval-provenance audit fields. Default off / inert when empty.

  V4.10.0 Key Feature: ImplementationCompletenessGate (S1 Gate) prevents AI implementation shortcuts
  by detecting mocks in production code, missing design elements, incomplete tests, unprotected I/O,
  and missing security features. Progressive rollout: Shadow (Day 0-6) → Soft (Day 7-13) → Full (Day 14+).
  
  219 public core modules; 7 invocation methods: TRAE Skill + MCP + CLI + Python API + REST API + Dashboard + start.sh.
  Mock mode by default (no API key needed); real LLM via OpenAI/Anthropic/MOKA AI.
  
  📚 Full version history → docs/reference/VERSION_HISTORY.md
---

# DevSquad V4.11.0 — Multi-Role AI Task Orchestrator

## 🎯 Quick Understanding (3 Seconds)

**DevSquad = Upgrade "Single AI Assistant" to "7-Role AI Professional Team"**

```
Traditional AI:  You ──→ ChatGPT ──→ One answer (may be incomplete)
DevSquad:        You ──→ DevSquad ──→ [Architect+Security+Test+Dev...] ──→ Multi-dimensional consensus
```

## ⚡ Core Workflow (30 Seconds)

### Core Positioning

This Skill upgrades Agent from a "single AI assistant" to a "multi-AI team". When a task is submitted, it is no longer handled by a single role:

```
User Task → [InputValidator] → [RoleMatcher] → [Coordinator Orchestration]
           → [Sync/Async Worker Execution] → [Scratchpad Real-time Sharing]
           → [ConsensusEngine] → [ReportFormatter] → [Structured Report]
```

### 7 Available Roles

| Role | Responsibility | When to Activate |
|------|----------------|------------------|
| **Architect** | System design, tech stack, API design, performance/security/data architecture | System design, architecture review |
| **Security** | Threat modeling, vulnerability audit, OWASP Top 10, auth/data security, compliance | Security-sensitive features, code review |
| **Tester** | Test strategy, automated testing, quality assurance, defect tracking | Test planning, QA validation |
| **Coder** | Implementation, code review, performance optimization, refactoring, bug fixes | Coding tasks, bug fixes, optimization |
| **DevOps** | CI/CD pipeline, containerization (Docker/K8s), IaC, monitoring, deployment strategies | Infrastructure, deployment, monitoring |
| **UI Designer** | Interface design, interaction prototypes, design systems, accessibility | UX design, frontend UI, accessibility |
| **PM** | Requirements analysis, PRD writing, user stories, competitive analysis, acceptance criteria | Feature planning, roadmap, requirements |

**V4.10.0 Quality Gates**:
- **S1 Gate (ImplementationCompletenessGate)**: Executes first in SimplicityRole's `activate()` method, validates implementation completeness (detects mocks in production, missing design elements, incomplete tests, unprotected I/O, missing security features)
- **S2 Gates (CRAP/Duplication)**: Execute after S1 Gate, check code complexity and duplication
- SimplicityRole is not a collaboration role but a quality gate executor

### 12-Phase Project Lifecycle (P0-P11)

The table below is the single source of truth (`PHASE_TEMPLATES` in `scripts/collaboration/workflow_engine_base.py`). Teaching content, the dashboard DAG, and dispatch mapping all derive from it.

| Phase | Name | Lead | Reviewers | Optional | Exit Gate |
|---|---|---|---|---|---|
| P0 | Discovery & Feasibility | product-manager | architect, security, devops | Yes | Business case and feasibility confirmed, go decision recorded |
| P1 | Requirements Analysis | product-manager | architect, tester, security, ui-designer | No | Acceptance criteria quantifiable |
| P2 | Architecture Design | architect | product-manager, security, devops | No | Weighted consensus >=70% |
| P3 | Technical Design | architect | solo-coder, tester | No | API specs unambiguous |
| P4 | Data Design | architect | architect, security | Yes | 3NF or denormalization justified |
| P5 | Interaction Design | ui-designer | product-manager, tester, security | Yes | Core flow usability verified |
| P6 | Security Review | security | architect, devops | Yes | No P0/P1 vulnerabilities, compliance green, dependency and supply-chain scan clean |
| P7 | Test Planning | tester | architect, security, devops, product-manager | No | Test plan review passed |
| P8 | Implementation | solo-coder | architect, security, tester, solo-coder | No | Code review passed, no P0 defects |
| P9 | Test Execution | tester | architect, product-manager, security, devops | No | Coverage >=80%, P7 plan 100% executed, no P0 defects, NFR targets met, UAT signed off |
| P10 | Deployment & Release | devops | architect, security, tester | No | Deployment drill passed, rollback verified, data migration executed and reconciled |
| P11 | Operations & Assurance | devops | architect, security | Yes | P99 within target, alert coverage 100% |

Role enforcement: `check_role_participation` rejects a phase gate when a required lead or reviewer is missing. It activates when the lifecycle runner supplies `participating_roles`.

S1 Gate (ImplementationCompletenessGate) runs inside SimplicityRole before S2 gates (CRAP/Duplication), primarily during P8.

### Comparison: Single AI vs DevSquad

| Dimension | Single AI (ChatGPT/Claude) | DevSquad |
|------|---------------------------|----------|
| Perspective | Single role answer | **Task-matched multiple professional roles** |
| Quality | May miss security/testing | **Multi-dimensional cross-validation** |
| Traceability | None | **Complete audit chain (SHA256)** |
| Use Case | Simple Q&A | **Complex engineering tasks** |

### Quickest Start (5 Minutes)

```bash
# Install
pip install devsquad

# Run - Let AI team design authentication system for you
devsquad run "Design a secure user authentication system" --roles architect security tester coder

# Output structured report:
# ✅ Architect recommendation: Adopt JWT + Refresh Token approach...
# ✅ Security expert review: Guard against CSRF, XSS, SQL injection...
# ✅ Test strategy: Unit test coverage 90%+...
# ✅ Development implementation: Complete code framework provided...
# ✅ Consensus conclusion: Approach viable, risks controlled...
```

📚 **Complete Quick Start Guide** → [QUICKSTART.md](QUICKSTART.md)

## Reference Documentation

> SKILL.md is the concise entry-point overview. Detailed reference material has been split into modular docs (PRD §10.2). All information is preserved — nothing was deleted, only moved.

| Reference Doc | Content | Target Audience |
|---------------|---------|-----------------|
| [docs/reference/MODULE_REFERENCE.md](docs/reference/MODULE_REFERENCE.md) | Full 218+ module table, test coverage matrix, advanced features guide, cybernetics enhancement, dispatch modes, system status, error handling | Contributors / module developers |
| [docs/reference/SUB_SKILLS.md](docs/reference/SUB_SKILLS.md) | 8 atomic sub-skills (dispatch/intent/review/security/test/retrospective/prototype/teach), complete dispatch workflow, 12-phase project lifecycle (P0-P11), testing iron rules, meta iron rule, delivery workflow iron rules | Skill users / test engineers |
| [docs/reference/DEFECT_LEDGER.md](docs/reference/DEFECT_LEDGER.md) | Defect ledger contract (V4.9.0): JSON schema + closed state machine (open/fixed/closed) + two hazard guards + `signal_ref` resolution + mandatory-signal mapping + registration-gate three-state tracking + `devsquad defect add/update/close/reopen/list/audit` CLI | Run operators / defect filers |
| [docs/reference/VERSION_HISTORY.md](docs/reference/VERSION_HISTORY.md) | Version History + per-version changelog (v1.0 → v4.10.0) | Release tracking / auditors |

## ⚠️ Honest Disclosure (V4.5.6 G6 Complete)

DevSquad is a **hybrid AI orchestration skill** with explicit capability boundaries. We disclose these honestly (weiransoft v2.8.4 G6 complete):

### 1. Prompt-layer AI is delegated to the host LLM

When you invoke DevSquad inside an AI IDE (TRAE / Cursor / Claude Desktop), the prompt composition + 7-role orchestration are executed by the **host LLM** of that IDE (Claude / GPT / Gemini / Moka). DevSquad itself does not embed an LLM — it constructs structured multi-role prompts and relies on the host's chat completion to generate role-specific responses.

### 2. Script-layer deterministic tooling (Python CLI / API / MCP)

The 218+ core modules are deterministic Python code:
- `MultiAgentDispatcher` matches the required roles and executes them through the current sync/async worker paths
- `ScratchpadHistoryStore` persists cross-role state via atomic writes
- `ApprovalGate` enforces human-in-the-loop decisions
- `AntiGhostChecker` ensures modules are activated (not just present)
- `TestQualityGuard` enforces test rigor (no anti-patterns like status-code-only)

These run identically regardless of host LLM, with reproducible outputs.

### 3. Real-LLM backend (OpenAI / Anthropic / Moka) — opt-in only

When invoked from CLI / REST API with a configured `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `MOKA_API_KEY`, DevSquad routes through real LLM backends. Without keys, the `MockBackend` is used. Since V4.5.24, Moka credentials may also come from a gitignored repo-root `moka_ai.json` (`{"url", "model", "key"}`) — the lowest-priority source: env vars and caller kwargs always win.

**V4.5.6 W4 enhancement**: Real-LLM smoke tests now auto-skip when the configured API key returns 401 (`DEVSQUAD_SKIP_INVALID_LLM_KEY=1` default). To surface key-rotation issues in CI, set `DEVSQUAD_SKIP_INVALID_LLM_KEY=0`.

### 4. Offline / no-network degradation (V4.5.0+)

When the host LLM is unreachable (no network, IDE in airplane mode, B-path timeout), DevSquad gracefully degrades:

- **TF-IDF fallback**: `IntentMapper` falls back to TF-IDF + cosine similarity (deterministic, no LLM)
- **Hashing fallback**: For pure routing decisions, `HashingVectorizer` (V4.4.0) provides sub-millisecond intent matching
- **Mock response**: For role responses, `MockBackend` returns deterministic placeholder text
- **Degraded dispatch**: `B-path` (real LLM, 600s timeout) → `A-path` (cached/template, <1s) → `C-path` (mock, instant)

### 5. Outside the TRAE IDE: behavior changes

If you invoke DevSquad from a **non-AI IDE shell** (e.g., bare `python3 scripts/cli.py dispatch` in a terminal without LLM):
- `MultiAgentDispatcher.dispatch()` returns the assembled prompt structure but **does NOT execute role calls**
- You get a structured markdown plan, not actual role output
- For real role responses, you must be inside an AI chat session (TRAE IDE / Claude Desktop) where the host LLM completes the role prompts

**Bottom line**: DevSquad is a **prompt-orchestration framework**, not a standalone AI model. Its value is in:
1. **Structured multi-role collaboration** (deterministic prompts, consistent format)
2. **Cross-session continuity** (Scratchpad + AgentIdentity + WorkflowTrace)
3. **Anti-ghost guarantees** (modules activated, not just present)
4. **Tested dispatch pipeline** (current quality gates report findings without claiming unverified totals)

The actual "intelligence" comes from the host LLM, which is honest and explicit.

## 📜 Deterministic-Layer Contract (V4.5.20 W1-0)

The script layer above is deterministic — but only if you know what it promises.
Three commitments decide which mode you should use; read them before choosing:

1. **Delegation requires no API key.** Delegated mode (`host`) reads **no** API-key
   environment variable — it works with `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` and
   `MOKA_API_KEY` all unset. DevSquad supplies the deterministic scaffolding, the
   host Agent supplies the LLM, and the output quality is the host Agent's.
   *This is a boundary, not a free model*: no key does not mean DevSquad generates
   real LLM output itself. Protocol violations raise rather than silently falling
   back to the mock backend.
2. **Incomplete coverage exits non-zero.** If part of the requested code was never
   examined, DevSquad does **not** return `0` with a partial report — the build must
   not pass while code went unread. Interactive callers who want the partial result
   should read it as data and ignore the exit code. Every failed role is named
   individually, because *which* role failed decides what you do next.
3. **`review --preview` makes zero LLM calls.** It prints the plan — what will be
   reviewed and what was dropped, by which gate — so you can price a review without
   paying for it. Sensitive paths are redacted or reduced to counts; output is
   summary-first, with `--verbose` for per-path detail.

The full contract — the eight named filter gates, the four-layer rule chain and its
first-match semantics, and the delegation protocol boundary — is in
[docs/reference/DETERMINISTIC_CONTRACT.md](docs/reference/DETERMINISTIC_CONTRACT.md).
Each clause there carries an `Effective` wave, so nothing is promised ahead of the
code that ships it.

> **Status honesty (V4.5.20 W1 + C9/C10)**: this section was written ahead of the
> implementation, by design, and is now synchronized with the shipped waves.
> Shipped: commitment 1; commitment 2 (C9/C10 incomplete-coverage enforcement and
> named failure attribution); commitment 3 (`review --preview`); the rule-chain + gate
> detail (W1-1 … W1-4); W1-5/C18 (review input contract); W1-6/C16-C17
> (host delegation selection, observable degradation, strict fail-closed protocol
> handling, and no silent Mock fallback); and W1-7 (unified role-candidate
> fields, deterministic deduplication/order, and production Dispatch/CLI
> visibility). `Effective` in the contract doc is authoritative for what is live
> today. Drift is checked by `scripts/check_skill_contract.py`, which verifies
> *presence*, not behaviour.

**Quick navigation:**
- Looking for a module's file/responsibility? → [MODULE_REFERENCE.md](docs/reference/MODULE_REFERENCE.md)
- Looking for sub-skill usage or test iron rules? → [SUB_SKILLS.md](docs/reference/SUB_SKILLS.md)
- Looking for what changed in a version? → [VERSION_HISTORY.md](docs/reference/VERSION_HISTORY.md)
- Looking for the deterministic-layer contract? → [DETERMINISTIC_CONTRACT.md](docs/reference/DETERMINISTIC_CONTRACT.md)

---

## Quick Start (Must Follow)

### Installation

```bash
# Install from PyPI (recommended)
pip install devsquad

# With optional dependencies
pip install "devsquad[api]"    # Includes FastAPI + Streamlit dashboard
pip install "devsquad[all]"    # All optional dependencies

# Or install in development mode (for contributors)
pip install -e .
pip install -e ".[api]"       # With API/dashboard dependencies
```

### Method 1: Python API — One-Click Collaboration (Recommended)

```python
from scripts.collaboration.dispatcher import MultiAgentDispatcher

# Mock mode (default) — returns assembled prompts, no API key needed
disp = MultiAgentDispatcher()
result = disp.dispatch("User's described task")
print(result.to_markdown())
disp.shutdown()
```

### Method 1b: Real AI Output (with LLM Backend)

```python
import os
from scripts.collaboration.dispatcher import MultiAgentDispatcher
from scripts.collaboration.llm_backend import create_backend

backend = create_backend(
    "openai",
    api_key=os.environ["OPENAI_API_KEY"],
    base_url=os.environ.get("OPENAI_BASE_URL"),
    model=os.environ.get("OPENAI_MODEL", "gpt-4"),
)
disp = MultiAgentDispatcher(llm_backend=backend)
result = disp.dispatch("Design user authentication system", roles=["architect", "security"])
print(result.to_markdown())
disp.shutdown()
```

**When to use Method 1**:
- User requests like "Design XX", "Implement XX", "Analyze XX"
- Need quick multi-role collaboration results
- No need for fine-grained role control

### Method 2: CLI (Command Line Interface)

```bash
# Basic dispatch (mock mode, no API key needed)
python3 scripts/cli.py dispatch -t "Design auth system" -r arch sec

# Real AI output with LLM backend
export OPENAI_API_KEY="sk-..."
python3 scripts/cli.py dispatch -t "Design auth system" -r arch sec --backend openai

# V4.5.0: List recent dispatch sessions
python3 scripts/cli.py sessions list

# V4.5.0: Show details of a specific session
python3 scripts/cli.py sessions show <session-id>

# V4.5.0: Resume an interrupted dispatch
python3 scripts/cli.py dispatch --resume <session-id>

# Dry-run mode (analyze only, no execution)
python3 scripts/cli.py dispatch -t "Test task" --dry-run
```

**When to use Method 2**:
- Quick terminal-based dispatch without writing Python code
- CI/CD pipeline integration via shell scripts
- Session management (list, inspect, resume)

### Method 3: MCP Server (Model Context Protocol)

```bash
# Start MCP server with stdio transport (default, for IDE integration)
python3 -m scripts.mcp_server

# Start MCP server with SSE transport (for remote access)
python3 -m scripts.mcp_server --port 8080
```

**MCP Tools exposed (9)**:
- `multiagent_dispatch` — full multi-agent collaboration on a task (WRITE)
- `multiagent_quick` — quick dispatch with compact output (WRITE)
- `multiagent_roles` — list all agent roles (READ_ONLY)
- `multiagent_status` — version, backends, capabilities (READ_ONLY)
- `multiagent_analyze` — dry-run task intent analysis (READ_ONLY)
- `multiagent_shutdown` — free dispatcher resources (ADMIN)
- `codegraph_explore` — query the code knowledge graph (READ_ONLY)
- `codegraph_status` — graph build status and stats (READ_ONLY)
- `codegraph_refresh` — incremental/full graph rebuild (WRITE)

Full integration guide — install, client config JSON (Cursor / Claude Desktop), RBAC / fail-closed behavior: [docs/integrations/MCP.md](docs/integrations/MCP.md)

**When to use Method 3**:
- IDE integration (TRAE, Claude Desktop, Cursor) via MCP protocol
- External tool orchestration through standardized MCP interface
- Programmatic access from MCP-compatible clients

### Method 4: Interactive Web Dashboard (V3.6.0+)

```bash
# Start Streamlit dashboard with authentication
streamlit run scripts/dashboard.py

# Open http://localhost:8501
# Login with default dev credentials — see INSTALL.md "Default credentials" section
```

**Features**:
- Real-time lifecycle phase monitoring
- CLI command mapping visualization
- Gate status tracking
- Performance metrics display
- Role-based access control (Admin/Operator/Viewer)

**When to use Method 4**:
- Visual monitoring and management needed
- Team collaboration with multiple users
- Non-technical stakeholders need access

### Method 5: REST API Server (V3.6.0+)

```bash
# Install API dependencies
pip install -e ".[api]"

# Start FastAPI server
uvicorn scripts.api_server:app --host 0.0.0.0 --port 8000 --reload

# Access Swagger UI: http://localhost:8000/docs
```

**Key Endpoints**:
```bash
# Lifecycle management
curl http://localhost:8000/api/v1/lifecycle/phases | jq
curl http://localhost:8000/api/v1/lifecycle/status | jq

# Metrics & monitoring
curl http://localhost:8000/api/v1/metrics/current | jq
curl http://localhost:8000/api/v1/gates/status | jq

# Health check
curl http://localhost:8000/api/v1/health | jq
```

**When to use Method 5**:
- Integration with external systems (CI/CD, monitoring)
- Programmatic access to DevSquad capabilities
- Building custom UIs on top of DevSquad

### Method 6: Python API Variants

```python
from scripts.collaboration.dispatcher import MultiAgentDispatcher, quick_collaborate

disp = MultiAgentDispatcher()

# Variant A: Specify Roles
result = disp.dispatch("Design user auth system", roles=["architect", "tester"])
print(result.to_markdown())

# Variant B: Dry-Run Simulation (Analyze only, no execution)
result = disp.dispatch("Test task", dry_run=True)
print(result.summary)

# Variant C: Convenience Function (One-liner)
result = quick_collaborate("Help me design a microservice architecture")
print(result.to_markdown())

disp.shutdown()
```

**When to use Method 6**:
- Need fine-grained role control (Variant A)
- Analysis-only mode without execution (Variant B)
- Quick one-liner for simple tasks (Variant C)

### Method 7: One-Click Startup Script (V3.9.2+)

```bash
# One-click startup — runs 4 phases: env check → DB init → frontend build → service start
./scripts/start.sh

# Launch the API and Streamlit dashboard together
./scripts/start.sh --dashboard

# Override API port
DEVSQUAD_API_PORT=9000 ./scripts/start.sh

# Show help
./scripts/start.sh --help
```

`start.sh` is the unified entry point introduced in V3.9.2 (P0-2). It validates the environment, initializes the database, builds the frontend, and starts the service in one command. Use `requirements.lock` alongside it for reproducible builds (`pip install -r requirements.lock`).

---

## Role System (7 Core Roles)

| Role ID | Name | Responsibility | Trigger Keywords (Partial) | Weight | Notes |
|---------|------|----------------|---------------------------|--------|-------|
| `architect` | Architect | System design, tech stack, API design, performance/security/data architecture | architecture, design, microservice, module, interface, performance, scalability, system | 1.5 | Highest voting weight in consensus |
| `product-manager` | Product Manager | Requirements analysis, PRD writing, user stories, competitive analysis, acceptance criteria | requirements, PRD, user story, acceptance, feature, product, specification | 1.2 | |
| `security` | Security Expert | Threat modeling, vulnerability audit, OWASP Top 10, auth/data security, compliance | security, vulnerability, audit, threat, encryption, auth, compliance, OWASP | 1.1 | |
| `tester` | Test Expert | Test strategy, automated testing, quality assurance, defect tracking | test, quality, automated, coverage, bug, validation | 1.0 | |
| `solo-coder` | Coder | Implementation, code review, performance optimization, refactoring, bug fixes | implement, develop, code, fix, optimize, refactor, review, debug | 1.0 | **Sequential only** — no parallel collaboration |
| `devops` | DevOps Engineer | CI/CD pipeline, containerization (Docker/K8s), IaC, monitoring, deployment strategies | CI/CD, deploy, monitor, Docker, Kubernetes, infrastructure, container, pipeline | 1.0 | |
| `ui-designer` | UI Designer | Interface design, interaction prototypes, design systems, accessibility | UI, interface, frontend, visual, interaction, prototype, UX, accessibility | 0.9 | |

**CLI short IDs**: `arch`, `pm`, `sec`, `test`, `coder`, `infra`, `ui`

### Role Activation Mechanism

Roles are automatically matched using keyword analysis. The `RoleMatcher` (`role_matcher.py`) scans task descriptions against each role's keyword list and calculates matching scores:

- **Score calculation**: `min(matched_keywords_count / total_keywords_count, 1.0)`
- **Selection threshold**: Roles with scores above threshold are activated
- **Fallback**: If no keywords match, `solo-coder` is selected by default
- **Multi-source candidates**: keyword → adaptive → similar → semantic → explicit → fallback

**Complete keyword lists** (from `models_dispatch.py` ROLE_REGISTRY):
- **Architect** (18 keywords): architecture, design, microservice, module, interface, performance, scalability, system, tech stack, API design, data architecture, evaluation, selection, architecture review, system architecture, architectural, design pattern, modular design
- **Security** (8 keywords): security, vulnerability, audit, threat, encrypt, auth, compliance, OWASP, threat modeling, security review, authorization, authentication, vulnerability scan
- **PM** (13 keywords): requirement, prd, user story, acceptance, feature, product, specification, requirements analysis, competitive analysis, acceptance criteria, user stories, roadmap, feature planning
- **Tester** (11 keywords): test, quality, qa, automated, coverage, bug, validation, test strategy, quality assurance, defect tracking, test planning, automated testing
- **Coder** (12 keywords): implement, develop, code, fix, optimize, refactor, review, debug, implementation, code review, performance optimization, best practices
- **DevOps** (12 keywords): CI/CD, deploy, monitor, infrastructure, container, pipeline, devops, ci/cd, cloud, Docker, Kubernetes, infrastructure as code, deployment, monitoring, containerization
- **UI Designer** (11 keywords): ui, interface, frontend, visual, interaction, prototype, ux, accessibility, interface design, interaction prototype, design system, user experience

**Voting weight**: In consensus scenarios (architecture review, quality calibration), role votes are weighted. Architect carries the highest weight (1.5), followed by PM (1.2) and Security (1.1). Other roles have unit weight (1.0), and UI Designer has slightly lower weight (0.9).

**Sequential-only constraint**: `solo-coder` is marked `sequential_only=True` (V4.5.2 P-3). This role executes in isolation without parallel collaboration. Debugging, mathematical derivations, and incremental refactoring benefit from single-role chain execution without multi-agent noise.

---

## Anti-Ghost Principle

> **Ghost feature** = a module that exists in docs/tests but is never actually activated in the dispatch pipeline. DevSquad treats ghost features as a critical quality defect.

Every module shipped in DevSquad **must** prove it is wired into the real execution path — not just present on disk. The anti-ghost discipline enforces this through four mechanisms:

1. **Call counters** (`_call_counter`): Each enhancement module increments a module-level counter when its public API is invoked. CI runs `check_module_activation.py` to assert `_call_counter > 0` — a module that was never called by the dispatch pipeline fails CI.
2. **Natural dispatch integration**: New modules are activated through existing pipeline hooks (post-worker hooks, gate engines, dispatcher `_activate_v4XX_modules()`), never through bypass paths that would skip real execution.
3. **Three-layer test coverage**: Unit tests + integration tests (asserting pipeline integration) + E2E tests (asserting end-to-end activation) + red-team tests. A module with only unit tests but no integration/E2E evidence is suspect.
4. **User-visible output**: Every activated module must render a section in the Markdown dispatch report (`to_markdown()` / `export_markdown()`). If the user cannot see the module's contribution in the report, it is treated as a ghost.

**Lesson**: "Documented ≠ Implemented ≠ Activated." The anti-ghost principle closes this gap with counters, integration, end-to-end tests, and user-visible output.

---

## Language Rules

- Auto-detect user language (Chinese/English/Japanese)
- All output uses same language as user
- Role name mapping: architect, pm, security, tester, coder, devops, ui-designer
