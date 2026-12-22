# Deterministic / Agent Boundary — Engineering Contract

> **Status**: W1-7 plus C9/C10 complete (V4.5.20). This document was written before the
> implementation as the specification for W1-1 … W1-7; its `Effective` markers now
> identify the shipped waves. C9/C10 are shipped in the current working tree and
> are enforced by the dispatch result, Markdown report, and CLI exit contract.
> **Source**: `docs/prd/V4.5.20_ocr-learnings_PRD.md` — E7 (this document), E1, E2,
> E3, E5, E8.
> **Drift gate**: `scripts/check_skill_contract.py` reverse-checks every clause below.
> **Audience**: whoever is calling DevSquad — a human or a host Agent — and needs to
> know what the deterministic layer promises before trusting it.

## 1. Why this document exists

`SKILL.md` discloses DevSquad's capability *layers* (prompt layer delegated to the
host LLM, script layer deterministic). It did not disclose the *contracts* inside
the deterministic layer: what each filter gate means, how a rule is selected, what
"coverage" means when some roles fail, whether a preview costs tokens, and what the
delegation mode requires of the host. A caller that does not know these four things
cannot use the layer correctly, and its failures look like bugs in DevSquad rather
than misuse of it.

This document is the spec. The code follows it, not the other way round.

## 2. What the gate does — and what it does not

`scripts/check_skill_contract.py` is a **drift alarm**, not a correctness proof:

| | |
|---|---|
| **Does verify** | Every clause id, its keywords, and its `Effective` token are still present in this file; the `Effective` token is read from the clause's **own index row**, so blanking one cell is caught even when other rows carry the same wave; every wave named in `Effective` still exists in the PRD (so an annotation cannot dangle); the four user-facing commitments in `SKILL.md` are still present. |
| **Does not verify** | That the behaviour is implemented. A keyword grep cannot prove semantics — this is the same false-green class as a gate whose scope is narrowed by a flag. Each clause below names its **Proven by** tests; those are the evidence. |

Consequence, stated plainly: a green `check_skill_contract.py` means "the contract
has not drifted", never "the contract is honoured". Do not cite it as the latter.

## 3. Clause index

`Effective` is load-bearing (PRD R7). A clause not yet shipped **must** name the
wave that ships it, because a document that promises more than the code delivers is
the same defect as a documented feature that never ran (PRD F4).

| # | Clause id | Scope | Effective |
|---|---|---|---|
| C1 | `gate.secret_exclude_priority` | Filter gates | W1-3 |
| C2 | `gate.named_exclusion_reasons` | Filter gates | W1-3 |
| C3 | `gate.exports_are_not_gates` | Filter gates | W1-3 |
| C4 | `rule.four_layer_chain` | Rule resolution | W1-1 |
| C5 | `rule.first_match_wins` | Rule resolution | W1-1 |
| C6 | `rule.system_layer_always_exists` | Rule resolution | W1-1 |
| C7 | `rule.security_exemption_hardcoded` | Rule resolution | W1-1 |
| C8 | `rule.explain_command` | Rule resolution | W1-2 |
| C9 | `coverage.nonzero_exit` | Coverage | shipped in V4.5.20 W1 |
| C10 | `coverage.named_failed_roles` | Coverage | shipped in V4.5.20 W1 |
| C11 | `preview.zero_llm_calls` | Preview | W1-4 |
| C12 | `preview.summary_by_default` | Preview | W1-4 |
| C13 | `preview.path_redaction` | Preview | W1-4 |
| C14 | `delegate.zero_api_key` | Delegation | shipped in V4.5.10 |
| C15 | `delegate.strict_marker_fail_closed` | Delegation | shipped in V4.5.10 |
| C16 | `delegate.degradation_ladder` | Delegation | shipped in V4.5.20 W1-6 |
| C17 | `delegate.no_silent_mock_fallback` | Delegation | shipped in V4.5.20 W1-6 |
| C18 | `review.multifile_input_contract` | Review input | shipped in V4.5.20 W1-5 |
| C19 | `failure.failure_taxonomy` | Failure attribution | shipped in V4.6.0 W1 |
| C20 | `review.break_vuln_taxonomy` | Review design findings | shipped in V4.7.0 W1 |
| C21 | `lifecycle.break_vuln_findings` | Lifecycle finding model and phase mapping | shipped in V4.7.0 W1 |
| C22 | `lifecycle.phase_finding_producers` | Deterministic P1-P11 finding producers and gate output | shipped in V4.7.0 W1 |
| C23 | `lifecycle.document_scan` | Deterministic read-only document scanning for explicitly supplied files; no SU/SFD | shipped in V4.7.0 W1 |
| C24 | `lifecycle.remediation_proposal` | Approval-gated remediation proposals with explicit approval, verified patch application, and no auto-fix | shipped in V4.7.0 W1 |
| C25 | `autonomy.hard_floor_nondegradable` | Autonomy ladder: human-gate action types are never grantable through any autonomy surface | shipped in V4.11.0 W1 |
| C26 | `verification.acceptance_not_weakened` | Authoring-side anti-cheating: acceptance criteria are never weakened to manufacture a pass | shipped in V4.11.1 |

---

## 4. Filter gates (E1)

The review pipeline decides *which files it will look at* before it looks at
anything. Every decision that drops a file must be attributable to a named gate, so
that "why wasn't my file reviewed?" always has an answer in the output.

### C1 `gate.secret_exclude_priority`

**Rule.** `secret_exclude` is evaluated **before** all user configuration and
**cannot be overridden by `include`**. If a path is judged secret, no project-level
or user-level `include` can pull it back into the review set.

**Why it is not a default but a wall.** `secret_exclude` protects the user from
leaking a credential into a report, a log, or a CI transcript. A protection that a
local config file can switch off is not a protection — it is a default. This is the
same hard constraint as `InputValidator` and `rbac_fail_closed=True`: forbidden to
fail open.

**Proven by** `tests/test_review_filter.py`,
`tests/integration/test_review_filter_dispatch_integration.py`, and
`tests/e2e/test_review_filter_e2e.py`: a config that `include`s a secret path
still sees it excluded, and the real review pipeline never passes it to a bundle.
Sensitive paths are redacted in serialized JSON and Markdown output.

### C2 `gate.named_exclusion_reasons`

**Rule.** Exactly eight gate names exist, and each dropped path carries one of them:

| Gate | Meaning |
|---|---|
| `secret_exclude` | Path matches the secret/credential pattern set (C1). |
| `binary` | Not text (detected by content, not by extension alone). |
| `unsupported_ext` | Text, but no rule in any layer claims this type. |
| `too_large` | Exceeds the per-file size budget. |
| `user_exclude` | Matched an `exclude` pattern supplied by the caller. |
| `user_include` | Kept, but reported, because an `include` pattern named it. |
| `default_path` | Dropped by the built-in path allow/deny defaults, with no user rule involved. |
| `deleted` | Present in the diff as a removal; nothing to review. |

**Naming.** These eight strings are part of the contract — they appear in reports
and in `--preview` output, and callers may match on them. Renaming one is a
breaking change.

**Proven by** `tests/test_review_filter.py` (one test per gate, plus
security-wall, malformed-rule, duplicate-candidate, and redaction cases),
`tests/integration/test_review_filter_dispatch_integration.py` (sync and async
production dispatch), and `tests/e2e/test_review_filter_e2e.py` (subprocess CLI
path).

The production order is:

```text
secret_exclude → deleted → binary → rule resolution → too_large
→ user_exclude → user_include → default_path → unsupported_ext / retained
```

The filter runs in `PreDispatchPipeline.prepare_execution()` before
`Coordinator.plan_review_bundles()`, `FileBundler`, review task creation, and
worker execution. The CLI review path accepts `--include`, `--exclude`,
`--max-file-size`, `--repo-root`, `--rule`, and `--deleted`; deleted paths are
explicitly supplied through the changeset input contract and are reported as the
`deleted` gate.

### C3 `gate.exports_are_not_gates`

**Rule.** A path that is *kept* is not reported as passing a gate. `user_include`
above is the exception and is deliberately listed, because an explicit `include` is a user decision worth confirming; the other seven describe drops only.
`user_include` is therefore a retained-path marker, not an exclusion count. The
candidate accounting is **kept + dropped**, with `user_include` included in kept
rather than counted as dropped.

The conservation invariant is:

```python
sum(count for gate, count in result.gate_counts.items() if gate != "user_include") + len(
    result.retained_paths
) == result.candidate_count
```

Each normalized candidate receives at most one final decision; duplicate path
spellings are de-duplicated before counting. Sensitive-path details are emitted
as `[REDACTED sensitive path]` with the generic reason `sensitive path excluded
before user configuration`.

**Proven by** `tests/test_review_filter.py` (count conservation, one final
decision per candidate, duplicate normalization, and redaction),
`tests/integration/test_review_filter_dispatch_integration.py` (report and
bundle assertions), and `tests/e2e/test_review_filter_e2e.py` (real CLI JSON and
Markdown output).

---

## 5. Rule resolution (E2)

Two questions are answered here: *which rule applies to this path*, and *why that
one*. The second question is the whole point — PRD F3 records that DevSquad's
decisions were not inspectable, and `rules check` is the answer to it.

### C4 `rule.four_layer_chain`

**Rule.** For any path, rules are tried in this order:

| Priority | Source | Location |
|---|---|---|
| 1 (highest) | CLI argument | `--rule <path>` |
| 2 | Project | `<repo>/.devsquad/rule.json` (safe to commit) |
| 3 | User | `~/.devsquad/rule.json` |
| 4 (lowest) | Built-in system | `system_rules.json`, shipped with the package |

**A missing layer is skipped silently**, not reported as an error: layers 1–3 are
optional, and their absence is the normal case.

**A layer that exists but cannot be parsed is an error** (`RuleConfigError`), not a
silent skip. Only *absence* is silent — a corrupt `rule.json` would otherwise drop
the caller's rules without saying so.

**Matching** uses `pathlib` glob semantics (`PurePath.match`, right-anchored), with
one extension: a leading `**/` may also match zero directories, so `**/*.py` covers
a top-level Python file as well as a nested one.

**Proven by** `tests/test_rule_engine.py` (one case per layer).

### C5 `rule.first_match_wins`

**Rule.** The **first** layer whose pattern matches wins. There is **no merge and
no override**. A lower layer cannot contribute half a rule, and a higher layer
cannot add one field to a lower layer's rule. **Within** a layer, **file order**
decides: the first matching entry wins.

**Why not merge.** Merging makes the effective rule a function of the entire
configuration stack, so reasoning about "what will happen" requires reading every
layer. First-match makes it a function of one layer, and `rules check` can print
which one. Predictability beats expressiveness here.

**Proven by** `tests/test_rule_engine.py` asserting the result is byte-identical to
the winning layer's rule — not a union of two layers.

### C6 `rule.system_layer_always_exists`

**Rule.** The system layer is always present, so resolution **always** returns a
rule. There is no "no rule found" state and therefore no undefined behaviour for an
unclaimed file type — it resolves to the system default.

**Proven by** `tests/test_rule_engine.py`: resolution with layers 1–3 all absent
still returns a rule, and that rule is the system one.

### C7 `rule.security_exemption_hardcoded`

**Rule.** Safety rules — the sensitive-path protections behind C1 — are evaluated
**before layers 1–3 and cannot be overridden by any of them**, including via
`include`. This exemption is **hardcoded, not configurable**.

**Why hardcoded.** `rule.json` at the project level is a committable file and at the
user level a locally writable one. Both are attack surfaces: without a hardcoded
exemption, a user layer could either force a sensitive path into the review set or
switch the protection off. Nothing that a local file can rewrite may guard against
that local file.

**Proven by** negative tests in `tests/test_rule_engine.py` that attempt each
bypass and must fail.

### C8 `rule.explain_command`

**Rule.** `devsquad rules check <path>` prints the **winning layer**, the **pattern**
that matched, and the **rule body**. For the same path under different layer
configurations it must print different output — a command that always prints the
same thing explains nothing.

**Proven by** `tests/test_cli_rules.py` and
`tests/e2e/test_rules_cli_e2e.py`: the subprocess command prints the winning
layer, pattern, origin, and body, and changes when the selected layer changes.

---

## 6. Coverage (E3)

### C9 `coverage.nonzero_exit`

**Rule.** If the requested coverage was not achieved, DevSquad exits **non-zero**.

This is a deliberate divergence from the OCR pipeline it was learned from, where a
budget-exhausted run stops dispatching, marks the skipped files as `failed(budget)`,
**still returns the partial result, and exits 0**. As an interactive tool that is
reasonable — the user can see the `failed` markers. As a CI gate it is a false
green: the build passes while part of the code was never examined.

A caller that wants the interactive behaviour should treat the partial result as
data and ignore the exit code. The default must be the safe one, because the
dangerous consumer (CI) is the one that will not read the report.

**Proven by** `tests/e2e/test_cli_subprocess.py`, `tests/e2e/test_real_user_journey.py`,
`tests/test_dispatch_steps.py`, and `tests/test_async_coordinator.py`: all requested
roles succeed → exit `0`; an explicit role failure or missing Worker result →
`DispatchResult.success == False`, non-zero CLI exit, and role-level attribution;
sync and async paths preserve the same semantics.

### C10 `coverage.named_failed_roles`

**Rule.** Every role that failed is listed **by name**, with its reason. A count of
failures is not sufficient: the caller's next action (re-run, narrow the request,
fix a credential) depends on *which* role failed.

**Proven by** `tests/e2e/test_cli_subprocess.py`, `tests/e2e/test_real_user_journey.py`,
`tests/test_dispatch_steps.py`, and `tests/test_async_coordinator.py`: every explicit
failure and missing result is emitted with `role_id`, localized `role_name`, and a
concrete reason in `DispatchResult.details`, JSON, and Markdown.

---

## 7. Preview (E1)

### C11 `preview.zero_llm_calls`

**Rule.** `review --preview` makes **zero LLM calls**. It reports the plan — which
files will be reviewed, which were dropped, and under which gate — and nothing else.
It exists so a caller can find out what a review would cost *without* paying for it.

**Implementation shape (W1-4).** The preview is an early deterministic CLI branch in
`scripts/collaboration/review_preview.py`, reached from **both** entries:
`devsquad dispatch --mode review --preview` and `devsquad review --preview`. It runs
after task validation but **before** backend construction, dispatcher
instantiation, and every sync/async dispatch path — `dry_run` cannot substitute
because it returns before review filtering and bundling.

**Proven by** `tests/integration/test_review_preview_no_http.py`, which traps the
**underlying transport and constructors** (`httpx.Client.send`,
`httpx.AsyncClient.send`, `openai.OpenAI.__init__`, `anthropic.Anthropic.__init__`,
`MultiAgentDispatcher.__init__`) and asserts zero violations; plus the subprocess
probe `tests/e2e/test_review_preview_e2e.py::test_preview_does_not_call_http`,
which launches the CLI with `--backend openai`, a fake key, and a closed-port base
URL — the same command without `--preview` exits 1 with `APIConnectionError`, so
preview's exit 0 is discriminating evidence. Patching only the backend interface
is explicitly insufficient: a `MockBackend` call counter proves the backend
interface was not entered, not that no request left the process.

### C12 `preview.summary_by_default`

**Rule.** The default output is **counts per gate plus totals**. `--verbose` expands
to the per-path detail. A large repository must not turn a preview into hundreds of
lines of output.

**Proven by** `tests/test_review_preview.py::test_summary_shape_is_default` (no
per-path keys by default, details appear with `verbose`) and the subprocess
assertions in `tests/e2e/test_review_preview_e2e.py::test_preview_json_summary_is_default`.

### C13 `preview.path_redaction`

**Rule.** When preview output would name a sensitive path, it is **redacted or
reduced to a count**. A path such as `.env.production` must not appear in plaintext
in a log, a report, or CI output.

**Why this is a delivery requirement, not polish.** The preview exists to be printed
and pasted — that is its purpose. Output designed to be pasted into an issue is
exactly where a leaked path does damage, so redaction belongs in the feature, not in
a follow-up.

**Proven by** `tests/test_review_preview.py::test_secret_path_is_redacted_even_in_verbose`
and the subprocess assertion in
`tests/e2e/test_review_preview_e2e.py::test_preview_redacts_secret_paths`: the
fixture sensitive path appears in no plaintext form, including with `--verbose`.

---

## 8. Delegation (E5)

Delegation is the mode where **DevSquad supplies the deterministic scaffolding and
the host Agent supplies the LLM**. It is the cheapest correct mode for anyone
already paying for a subscription coding Agent, because it needs no provider
credential at all — and requiring one anyway is pure friction.

### C14 `delegate.zero_api_key`

**Rule.** In delegated mode DevSquad reads **no** API-key environment variable. The
path works with `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` and `MOKA_API_KEY` all unset.

**Honest consequence.** "No key required" does **not** mean "real LLM output without
a key". The output quality is the host Agent's. A caller who reads this clause as
"DevSquad runs a real model for free" will form a wrong expectation about the
output — which is why the clause is stated as a boundary and not as a feature.

**Proven by** test running the delegated path with all provider credentials cleared
from the environment.

### C15 `delegate.strict_marker_fail_closed`

**Rule.** The v2 protocol uses a **strict seven-field marker**. Any missing field is
**rejected**, with no attempt to infer the missing value. Fail-closed, never
guess-and-continue.

**Proven by** negative test: a marker missing one field must raise, not proceed.

### C16 `delegate.degradation_ladder`

**Rule.** Degradation follows `host` → `auto` → `auto-fallback`, and **each step is
visible to the user**. Silent degradation is what makes a caller believe it is
talking to the host Agent when it is not.

**Proven by** `tests/test_llm_auto_fallback.py` and `tests/test_llm_backend_resolve.py` (host precedence, `auto`, and complete `auto-fallback` chain), plus `tests/e2e/test_cli_subprocess.py::TestCLISubprocessHostDelegation` for real JSON and Markdown CLI output through a spawned v2 host process. The backend status is observable as `requested`, `selected_path`, `state`, `chain`, and optional `degradation_reason`.

### C17 `delegate.no_silent_mock_fallback`

**Rule.** A **protocol violation raises**. It never quietly falls back to
`MockBackend`. A silent fallback produces plausible-looking text from a mock while
the user believes the host Agent wrote it — the most damaging possible failure for
this mode, because it is undetectable from the output.

**Proven by** `tests/test_host_llm_bridge_v2.py`, `tests/test_host_bridge_unit.py`, and `tests/e2e/test_host_bridge_v2_e2e.py::test_invalid_marker_fails_closed_before_mock_fallback`: a malformed v2 marker raises `BackendProtocolViolation`, the Mock backend is not called, and the failure is observed through a real host subprocess path.

### C18 `review.multifile_input_contract`

**Rule.** Review accepts a **diff or multiple files**, and the original single
`code` string remains supported with unchanged behaviour. The compatible path is a
requirement, not a courtesy: callers pinned to the single-string form must not have
to change.

**Proven by** `tests/unit/test_review_input.py`,
`tests/test_cli_lifecycle.py`,
`tests/integration/test_review_filter_dispatch_integration.py`, and
`tests/e2e/test_review_preview_e2e.py`: malformed diff input exits non-zero without a
traceback; sync and async dispatch have parity; the legacy `code` string API remains
compatible; and the original diff text is not copied into output metadata.

---

## 8c. Review design findings (V4.7.0 W1)

### C20 `review.break_vuln_taxonomy`

**Rule.** The deterministic review layer uses a closed ten-category taxonomy adapted from upstream page-level analysis to changeset-level evidence. It reports `BREAK-1` through `BREAK-5` and `VULN-1` through `VULN-5`. `BREAK-1`, `BREAK-5`, `VULN-1`, and `VULN-4` are `critical`; the other six categories are `warning`. The severity comes from the category table and cannot be overridden by a caller.

The checker runs only on route, navigation, or URLconf objects visible in the current changeset. It performs conservative same-file or same-changeset pattern checks. It does not claim whole-system coverage, infer hidden routes, or run an LLM. Each finding carries a stable rule id, the source `file_path`, and a `line_range` evidence field.

Scope is disclosed honestly: `applicable` runs the ten checks; a documentation-only or empty changeset is `not_applicable`; an unreadable or malformed files payload is `unparseable_input` and must never be presented as not applicable. A valid applicable changeset with no hits reports that the ten categories were checked and found no findings.

**Semantic adaptation.** Upstream categories describe page-level business flows. This contract adapts them to changeset-level Web route/navigation evidence. It does not promise Playwright crawling, BFS traversal, database introspection, or cross-file semantic inference.

**Proven by** `tests/unit/test_review_taxonomy.py`, `tests/integration/test_review_taxonomy_dispatch.py`, and `tests/e2e/test_review_taxonomy_e2e.py`.

### C21 `lifecycle.break_vuln_findings`

**Rule.** `LifecycleFinding` is the stable data model for BREAK/VULN findings. The deterministic mapping layer assigns the ten closed categories to their declared lifecycle phases and supports conversion to and from `ReviewFinding`. Gate results expose serialized `lifecycle_findings` and their count without changing existing gate field semantics.

This is a finding data model and deterministic phase mapping. `BREAK_VULN_PHASES` defines the category-to-phase mapping. It does not claim that the complete lifecycle is collected, nor that SU/SFD black-box traversal is implemented. The mapping preserves review location and description evidence and uses conservative phase assignments.

**Proven by** `tests/unit/test_lifecycle_break_vuln.py`.

### C22 `lifecycle.phase_finding_producers`

**Rule.** `PHASE_PRODUCERS` is a closed P1-P11 registry. Producers are deterministic,
use no LLM, network, SU, or SFD black-box collection, and emit findings only when
`artifacts` explicitly reports a missing artifact, failed check, failure, or applicable
`ReviewFinding`. Empty or absent artifacts produce no inference. Gate checks accept
optional artifacts and merge producer output into `GateResult.lifecycle_findings`.
The input contract preserves category, phase, rule, artifact, evidence, file path, and
line range; invalid phases or categories fail closed.

**Proven by** `tests/unit/test_lifecycle_finding_producers.py`,
`tests/integration/test_lifecycle_finding_gate.py`, and
`tests/e2e/test_lifecycle_finding_producer_e2e.py`.

### C23 `lifecycle.document_scan`

**Rule.** `DocumentScanResult`, `scan_document`, and `scan_phase_documents` provide a deterministic, read-only scan of only the explicitly supplied document paths. Markdown headings and YAML/JSON dotted keys are checked without directory traversal, network access, or SU/SFD collection. Parse and decode failures are reported as stable errors, and missing sections or keys produce conservative lifecycle findings only after phase/category validation.

**Proven by** `tests/unit/test_document_scanner.py` and `tests/integration/test_document_scan_lifecycle.py`.

### C24 `lifecycle.remediation_proposal`

**Rule.** `RemediationProposal`, `proposal_from_finding`, and `approval_required` generate stable, approval-gated suggestions. A patch preview is created before any write. `ApprovalRecord` is required before patch application. Application runs caller-supplied tests and a rescan; either failure rolls the target back. Findings become `resolved` only after both checks pass. No auto-fix or implicit approval is allowed.

**Proven by** `tests/unit/test_remediation.py`, `tests/e2e/test_document_scan_remediation_e2e.py`, and `tests/e2e/test_remediation_patch_e2e.py`.

---

## 8b. Failure attribution (V4.6.0 W1)

### C19 `failure.failure_taxonomy`

**Rule.** Every failed dispatch carries a `failure_class` in
`DispatchResult.details` with exactly one of two values: `product_failed`
(the product's own judgment said no — schema violation, empty content,
incomplete coverage, consensus rejection) or `environment_blocked`
(a prerequisite outside the product stopped the run — credentials, network,
quota, provider 5xx, timeout). The CLI exits `1` for `product_failed` and
`2` for `environment_blocked`; both remain non-zero, so C9/C10's
"incomplete coverage exits non-zero" promise is untouched. Inspired by
tester-army/e2e's three-verdict model (`docs/prd/V4.6.0_e2e-inspired-testing_PRD.md` §5).

The same attribution covers exceptions that escape the pipeline entirely:
a provider outage during pre-dispatch (RBAC, role matching) never reaches a
`DispatchResult`, so the CLI catch sites classify the raw exception text and
print a `failure_class:` disclosure to stderr before exiting (`exit_code_for_exception`).

CLI provider env vars are product-namespace-first: `DEVSQUAD_OPENAI_*` /
`DEVSQUAD_ANTHROPIC_*` win over the generic `OPENAI_*` / `ANTHROPIC_*`
fallbacks. A generic value loaded from `.env` must never silently override an
explicit product-level setting.

**Why blocked is never the default.** Attribution must be earned: an error the
taxonomy cannot recognize classifies as `product_failed` (fail-closed). Claiming
"blocked" without a known environment marker would turn retry into a way to hide
product regressions.

**Proven by** `tests/unit/test_failure_taxonomy.py` (exception/message mapping
table, aggregation precedence, exit-code mapping, escaped-exception
attribution), `tests/integration/test_failure_class_propagation.py`
(failure_class reaches JSON, Markdown, REST, and MCP), and
`tests/e2e/test_failure_taxonomy_e2e.py` (the blocked journey through the real
CLI subprocess: invalid credential → exit 2 + `environment_blocked` disclosure).

---

## 8d. Autonomy hard floor (V4.11.0 W1)

### C25 `autonomy.hard_floor_nondegradable`

**Rule.** The autonomy ladder (progressive approval: one-shot → session rule →
persistent allowlist, dual-source per the V4.11.0 W1 design) can never grant the
human-gate action types — `file_delete`, `process_spawn`, `environment`
(`HARD_FLOOR_ACTION_TYPES`). Allowlist
entries carrying them are rejected at load time on both faces (hand-edited
`.devsquad.yaml` and the machine-owned `.devsquad/autonomy_allowlist.json`) with an
audited `allowlist_entry_rejected` event, and the `PermissionGuard` human gate
(`HUMAN_GATE_ACTIONS`) still forces PROMPT regardless of any allowlist match. The
hard floor is not a default but a wall: no ladder rung, fuse state, or config edit
downgrades it — the same wall semantics as C1 (`gate.secret_exclude_priority`).

Honest positioning (upstream principle, absorbed from the OpenWorker survey): an
L3 judgment is a judgment, not a guarantee — the hard floor and the audit chain are
the actual safety net. Denials at the L3 chain feed a session fuse that downgrades
L3 to L2 (recoverable), and every approval record carries an approval-provenance
field (`auto` / `user` / `denied`) plus reviewer reasoning.

**Proven by** the V4.11.0 W1 autonomy ladder test suite (hard-floor rejection at
load and grant time, human-gate PROMPT under allowlist hit, fuse trip/reset,
dual-source merge precedence, CAS conflict retry).

### C26 `verification.acceptance_not_weakened`

**Rule.** C25 and the feature-gate SHA256 anchoring mechanically protect the
execution phase; they cannot protect the authoring phase. An AI that drafts the
verify command itself can manufacture a pass: it may write an always-passing
verify command (for example `true`, or an assertion with no target), weaken the
acceptance criteria until they are trivially satisfied, or append a
`waive_reason` after the checklist is anchored. None of these outputs counts as
verification. DevSquad therefore never manufactures a pass: when an acceptance
item cannot be honestly verified, the author names the open item and states why
verification is impossible (environment_blocked with evidence, or a registered
defect), instead of loosening the bar. Waivers are decided before anchoring, by
a human, and never added afterwards. This is the authoring-side binding of
SUB_SKILLS.md Iron Rule 2b and the CLAUDE.md FORBIDDEN line; it complements
Iron Rule 2 (never modify assertions to pass), which covers the same cheat on
the test code face.

**Proven by** contract drift-gate presence (this clause), feature-gate SHA256
anchoring tests (waivers cannot be injected after anchoring), and the C19
attribution suite (environment_blocked requires evidence, and reclassification
is audited). This clause is authoring discipline: the mechanical checks bound
its escape surface, and human review closes the rest.

---

## 真实用户路径证据（W1 收口前置条件）

**本轮实测日期：2026-10-01。** 在临时真实仓库中完成了一次模拟真实用户的 CLI E2E 运行。临时真实仓库包含：`src/keep.py`、`docs/readme.md`、`.env`、`.devsquad/rule.json`。项目 `rule.json` 为：`**/*.py => {review:true, kind:source}`；`**/*.md => {review:false, kind:unclaimed}`；`** => {review:false, kind:unclaimed}`。

用户风格命令（实际用 `.venv/bin/python` 执行）为：

```text
.venv/bin/python scripts/cli.py dispatch -t "review changed files" --mode review --changeset src/keep.py docs/readme.md .env --repo-root <temporary-repo> --format json --backend mock
```

provider keys 在子进程中显式置空；`returncode=0`。关键输出事实为：`retained_paths=["src/keep.py"]`；gate counts = `secret_exclude:1, binary:0, unsupported_ext:1, too_large:0, user_exclude:0, user_include:0, default_path:0, deleted:0`；`bundles=[["src/keep.py"]]`；`report_has_review=true`。

这证明了真实 CLI 的 **filtering → rule matching → review → report** 链路：`src/keep.py` 命中项目规则并保留；`docs/readme.md` 命中项目规则但 `kind=unclaimed`，因此由 `unsupported_ext` 排除；`.env` 在用户配置之前由 `secret_exclude` 排除；只有保留文件进入 bundling/review/report，正常报告生成。

同一运行有两个非阻断环境提示：`prometheus-client not installed`；`DEV_SQUAD_AUDIT_HMAC_KEY` 未设置，当前进程生成随机 HMAC key，因此跨进程审计链验证会失败。它们没有改变退出码或过滤、规则、审查、报告结果；这是本地证据运行的环境限制，不是产品功能通过证明，也未为此安装依赖。

这次证据证明 W1-5/C18 的真实用户路径；C16/C17 已在 W1-6 的独立 host subprocess E2E 中证明；W1-7 的角色候选生产路径及 CLI 可见性已由 W1-7 定向联合测试证明；C9/C10 已由同步/异步失败归因、CLI subprocess E2E 与模拟真实用户路径验证。W1 与 C9/C10 均已完成。

## W1-7 角色候选可观测性

**Effective: W1-7.** Existing role-matching sources share one normalized candidate contract and are visible through real Dispatch, `DispatchResult.details["role_candidates"]`, CLI JSON, and Markdown. Candidates are deduplicated by role, retain the highest score and its source, and use deterministic score/role-ID ordering; automatic caps apply after normalization while explicit roles remain authoritative.

**Proven by** `tests/test_collaboration_dispatcher_test.py`, `tests/integration/test_pipeline_integration.py`, `tests/e2e/test_cli_subprocess.py`, and `tests/e2e/test_real_user_journey.py` — **115 passed, 1 warning**.

## 9. Delegation is the default path

**Effective: W1-6.** Delegation is to be documented as the **default** mode rather
than as one option among several, in `SKILL.md` — a caller already inside an AI IDE
should start there.

**Proven by** `SKILL.md` (declaration) plus the W1-6 end-to-end run. The declaration
is checked by the drift gate; the behaviour is not.

## 10. Related documents

- `SKILL.md` — the three commitments a caller must know before choosing a mode.
- `docs/prd/V4.5.20_ocr-learnings_PRD.md` — the findings behind each clause (E1, E2,
  E3, E5, E7, E8) and the wave plan.
- `docs/reference/MODULE_REFERENCE.md` — where each capability lives in code.