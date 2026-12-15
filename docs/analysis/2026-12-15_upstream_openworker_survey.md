# 上游 OpenWorker 调查分析（andrewyng/openworker）

> 文档类型：上游调查分析 | 日期：2026-12-15 | 分析基线：DevSquad V4.10.0（2026-11-27 已发布）
> 上游仓库：[andrewyng/openworker](https://github.com/andrewyng/openworker)（2026-07-20 创建，23.5k stars，pushed 2026-12-15，活跃开发中；无 release/tag 依赖约定，以 main HEAD 演进）
> 数据来源：`gh api` 实测（repo 元数据、README 全文、workerbots/README.md、harness/README.md、顶层目录树，2026-12-15 采集）
> 对照先例：[2026-10-20_upstream_traemultiagentskill_v2.12-v2.14_tracking.md](2026-10-20_upstream_traemultiagentskill_v2.12-v2.14_tracking.md)

---

## 1. 上游是什么

吴恩达团队的三件套（同一 monorepo）：

| 组件 | 技术栈 | 定位 |
|---|---|---|
| OpenWorker Desktop App | Python 引擎（`coworker/`） | 桌面 AI coworker：研究/写作/代码评审/跨工具执行，open beta |
| OpenWorker harness SDK | TypeScript SDK + **单 Rust 引擎**（`harness/`） | 嵌入式 agent harness：agent loop、tool calls、approvals、streaming、durable sessions、sub-agents/teams、OpenShell 沙箱、observability |
| WorkerBots / Agent Teams CLI | Node CLI（`workerbots/`，`owteams`） | 终端多角色编码团队：Lead 拆票分派 → Implementer 并行（各自 git worktree）→ 独立 Verifier → Lead 集成到本地分支，Work board 五态（Backlog/Active/Blocked/In review/Closed） |

治理面（"Governed by design"）为四层，明确宣称"治理是架构不是插件——agent 无法给自己授权，任何 prompt 都绕不过门"：

1. **Hard floors**：危险/不可逆操作永远 human-only，任何模式（含 full auto-approve）不可降级
2. **Earned autonomy ladder**：默认审批 → 一次性批准 → 常设规则 → config allowlist，逐级显式、可见、可撤销；auto-approve 模式由 reviewer model 放行常规操作、不确定即上报；**重复拒绝触发熔断器**暂停 reviewer 交还人类；"reviewer 判定只是判断不是保证——地板与审计链才是兜底"
3. **Audit trail**：每个 tool call 记录审批溯源（auto-approved / user-approved / denied + reviewer reasoning），随会话持久化
4. **Sandbox**：NVIDIA OpenShell 每 agent 一容器（无 key、仅白名单网络）；agent loop/model keys/connectors 留在墙外；无人值守 run 永不自批准，请求入 inbox 等人

## 2. 结论速览

1. **层次不同，直接集成不适用**：OpenWorker 是产品级进程内 harness（TS/Rust，管真实 tool 执行），DevSquad 是 prompt 编排 skill（host LLM 完成角色响应）。二者在治理理念上高度同源（ApprovalGate ↔ approvals、PermissionGuard ↔ autonomy ladder、AuditLogger ↔ audit trail），但代码层零集成面。**协议兼容性分析不适用，本轮为方法论借鉴。**
2. **已对齐项确认**（无需动作）：creator/tester 分离（WorkerBots 独立 Verifier ↔ V4.5.20 自验证陷阱规避）；跨会话记忆（Lead memory ↔ MemoryBridge/MCEAdapter）；危险操作人工确认（hard floors ↔ L4-BYPASS）；敏感数据边界（sandbox 无 key ↔ Scratchpad PRIVATE 区 + env-only API keys）。
3. **建议吸收（2 项，待用户裁定）**：
   - ① **渐进自主阶梯**（§3.1，借鉴价值最高）：ApprovalGate 增加"一次批准 → 常设规则 → `.devsquad.yaml` allowlist"演进链，全链留痕可撤销——直击 approval fatigue（长期使用导致盲批）。
   - ② **L3-AUTO reviewer + 拒绝熔断**（§3.2）：L3 引入 reviewer 判定语义（判定≠保证，地板+审计兜底）+ 连续拒绝熔断降回 L2。
4. **低成本顺手项（2 项）**：③ L4 硬地板语义强化（"任何模式不可降级"写入门禁契约）；④ AuditLogger 增加审批溯源字段（provenance + reviewer reasoning），与 V4.9.0 signal 体系同构。
5. **观察不立项**：git worktree per worker（V5 级工程）；Work board（dashboard 已有 dispatch views 近似面）；builder-skill 模式（对本仓 teach sub-skill 有启发但非核心）；无人值守 inbox（checkpoint/resume 已覆盖，语义可后续对齐）。

## 3. 借鉴点详析

### 3.1 渐进自主阶梯（earned autonomy ladder，借鉴价值最高）

上游四步链：**默认审批 → 一次性批准 → 常设规则 → config allowlist**，每一步显式、可见、可撤销。

与本仓亲缘：PermissionGuard 四级（L1-PLAN/L2-DEFAULT/L3-AUTO/L4-BYPASS）是**静态分级**；ApprovalGate 是**单次 human-in-the-loop**。缺的是时间维度——同一操作第 N 次请求批准时，用户要么疲劳盲批（安全性归零），要么中断流（效率归零）。上游的解法：批准即问"总是允许？"，升级写入 allowlist 并可随时降级撤销。

潜在落点：ApprovalGate 增加决策记忆 + `.devsquad.yaml` 权限 allowlist 段 + doctor 面输出当前 allowlist（可见性）。撤销 = 审计链事件。属 **P2 backlog 候选**（比 TraeMultiAgent 轮的 P3 更高：直击日常使用主路径）。

### 3.2 L3-AUTO reviewer 语义 + 拒绝熔断（与本仓 fuse 同构）

上游 auto-approve 模式不是放行，而是 **reviewer model 逐操作判定**：有把握放行、不确定上报人类；**重复拒绝 → 熔断器暂停 reviewer** 整体交还人类。且诚实定位："reviewer 的判定只是判断不是保证"——兜底交给 hard floors 和审计链。

与本仓亲缘：HostLLMBridge 已有 fuse（连续失败熔断降级 A 路径），模式可直接复用到权限层。L3-AUTO 目前只有"AI-judged safe ops"一句话定义，无判定语义、无熔断、无诚实披露。

潜在落点：PermissionGuard L3 增加 reviewer 判定 + 拒绝计数熔断（阈值可配）+ 判定理由进审计。与 §3.1 同批立项自然搭配。

### 3.3 审批溯源审计（低成本顺手项）

每个 tool call 的审计记录带 **approval provenance**（auto/user/denied）+ **reviewer reasoning**。本仓 AuditLogger 已记录事件但无审批来源显式字段；V4.9.0 defect ledger 的 signal 体系（mandatory_signal_types）可自然扩展一个 `approval_escalated` 类别。属字段级扩展，可随任意 touching AuditLogger 的批次顺带落地。

## 4. 与 TraeMultiAgentSkill 轮的对照

| 维度 | TraeMultiAgentSkill | OpenWorker |
|---|---|---|
| 与本仓关系 | 同为 skill/prompt 层，方法论同源 | 相邻层（harness/产品层），治理理念同源 |
| 可直接移植度 | 高（Python 对 Python，模式直接搬） | 低（TS/Rust 产品层），仅方法论 |
| 活跃度 | 47 天零更新（2026-12-04 实测） | 当日仍 push（23.5k stars，吴恩达背书） |
| 跟踪建议 | 事件驱动，v2.15+ 触发 | 同：建议每季度或大版本触发复查 |

## 5. 裁定记录

- 2026-12-15：本调查产出。**全部建议待用户裁定**：
  - 建议立项（P2 backlog 候选，可合并 1 个设计批）：渐进自主阶梯（§3.1）+ L3 reviewer 熔断（§3.2）。
  - 低成本顺手项（随批落地）：L4 硬地板语义（§2.③）+ 审批溯源字段（§3.3）。
  - 不立项：worktree 隔离、Work board、builder skill、inbox（§2.5）。
