# 上游 anthropics/rattle 调查分析

> 文档类型：上游调查分析 | 日期：2026-12-22 | 分析基线：DevSquad V4.11.0（2026-12-15 已发布）
> 上游仓库：[anthropics/rattle](https://github.com/anthropics/rattle)（2026-12-17 创建，5 天 29,893 stars，Rust，Apache-2.0，无 release）
> 数据来源：`gh api` 实测（repo 元数据、README 全文、AGENTS.md、CLAUDE.md、THREAT_MODEL.md 章节树、skills/ 目录与两份 SKILL.md 全文，2026-12-22 采集）
> 对照先例：[2026-12-15_upstream_openworker_survey.md](2026-12-15_upstream_openworker_survey.md)
> 上游声明：**Research preview. Not maintained and not accepting contributions.**（一次性调查即可，无需持续跟踪）

---

## 1. 上游是什么

Anthropic 的 **Rattle**：一门 Rust 风格的**依赖类型语言**，目标是通用程序的端到端形式化验证——从 `requires`/`ensures` 契约 → MIR 上的证明义务 → 已验证的 x86 后端，直至可执行字节。仓库三大工件：

| 工件 | 内容 |
|---|---|
| `rattle/` | 语言本体：编译器、程序逻辑、标准库、示例（已验证 zlib/ray tracer/exprc 编译器） |
| `antt/` | AnTT：依赖类型论证明助手（契约与证明的载体），几乎全部 Lean Mathlib（23 万+ 定理）已翻译校验 |
| `x86-model/` | x86 处理器与 Linux 进程的形式模型（Linux/GCC/Python/Java/nginx/Doom 可在其上运行） |

定位声明（README）：**"formal verification of programs is a critical technology for enabling the correct and secure development of software when LLMs write most code"**——LLM 写代码时代的正确性兜底技术。威胁模型显式枚举信任基与已知洞；明确警示未安全审计、不可用于不可信代码。

**与 DevSquad 的层关系**：Rattle 是语言/工具链层（证明即产物），DevSquad 是 prompt 编排层（角色协作即产物）。**零直接集成面，方法论借鉴**（同 OpenWorker 轮口径）。但两层在三个面上同构：诚实披露文化、Agent Skills 形态、防"AI 蒙混过关"的纪律设计。

## 2. 结论速览

1. **已对齐项确认**（无需动作）：诚实披露文化（Rattle README 的 Security considerations / THREAT_MODEL ↔ DevSquad SKILL.md G6 诚实披露 + DETERMINISTIC_CONTRACT 的 Effective 波次）；防自证（Rattle"判定不是保证" ↔ DevSquad"判定≠保证，审计链兜底"）。
2. **建议吸收（2 项，待用户裁定）**：
   - ① **TRUST_MODEL 信任基文档**（§3.1，借鉴价值最高）：枚举"我们信什么 / 保证什么 / 已知洞"，Rattle 章节结构可直接套用。
   - ② **技能层反作弊纪律条款**（§3.2）：把"Never get a pass by weakening..."式禁令写进 DevSquad 测试/验收技能正文。
3. **低成本候选（2 项）**：③ 技能形态的渐进披露模式体检（§3.3）；④ CLAUDE.md 单行间接规范（§3.4，需先验证 TRAE 解析行为）。
4. **不立项**：依赖类型/证明/已验证编译器层、Bazel monorepo、x86-model、直接集成（§2.5）。

## 3. 借鉴点详析

### 3.1 TRUST_MODEL：信任基 + 已知洞的成文枚举（借鉴价值最高）

Rattle 的 `rattle/docs/THREAT_MODEL.md` 章节结构：**What a verified build guarantees / What is trusted（The machine）/ With foreign code / With axioms in proofs / Known holes / Known bugs in the front end / Testing**——把"信任什么、保证什么、哪里有洞、洞怎么测"写成一份正式文档。

DevSquad 现状：诚实披露散落三处（SKILL.md §诚实披露五条、DETERMINISTIC_CONTRACT 的承诺与 Effective、设计文档内的"诚实披露/已知限制"段），**没有一份单一的信任基文档**。用户问"这个结论能信到什么程度"时，答案分散在 25 个契约条款和多个文档角落。

落点建议：新 `docs/reference/TRUST_MODEL.md`，套用 Rattle 章节骨架：
- **What a dispatch verdict guarantees**（0/1/2 退出码语义、覆盖即非零、验收矩阵现算）
- **What is trusted**（host LLM 的角色输出、清单/规则作者、CI 配置与工具 pin、PyPI 供应链、`.devsquad.yaml` 手写面、TRAE 缓存内容）
- **Known holes**（reviewer 判定≠保证、`--dry-run` 不产 bundle、机器面 TOCTOU 微秒窗、自证式计数器残留 27 个——V4.5.20 已披露、证明不了的验收项靠 waive 留痕）
- **Testing**（10,619 回归 + UAT 纪律 + CI 权威口径）

与 DETERMINISTIC_CONTRACT.md 互相引用；变动随批次维护（同契约文档纪律）。属文档批，可随任意 touching docs 的批次落地，也可独立小批。

### 3.2 技能层反作弊纪律条款（"不许靠放宽契约拿 pass"）

Rattle 的 `skills/rattle/SKILL.md` 有一段面向 AI 的成文禁令（原文）：

> Never get a pass by weakening a contract, strengthening a `requires`, or adding `proved = False`, `unproved` or `axioms`, unless you were asked to. If a claim can't be proved, say which goal is open and why.

这是"防 AI 蒙混验证器"在**提示词层**的成文化——机械层防不住的作弊路径（AI 自己改验收标准、自己加豁免、自己降门槛）靠技能正文禁令兜住，且给出诚实出口（"说哪个 goal 还开着、为什么"）。

DevSquad 对应面：机械层已有（feature gate SHA256 锚定防执行期改清单、defect ledger 强制立案、woven waive 必须留痕），但**提示词层无此成文纪律**——host LLM 在角色扮演中"帮用户把验收标准改松"没有任何成文禁令。

落点建议：三处植入（措辞对齐本仓语义）：
- `SUB_SKILLS.md` 测试铁律：新增"Never get a pass by weakening an acceptance item, adding a `waive_reason` after anchoring, or skipping a verify command; if a claim can't be verified, name the open item and why."
- `SKILL.md` / 角色提示词（tester/solo-coder 模板）：同义短句。
- `DETERMINISTIC_CONTRACT.md` 可选：作为 C26 条款注册（"verification.acceptance_not_weakened"），使漂移门禁保护该表述。

### 3.3 技能形态：渐进披露 + token 预算指引（低成本体检项）

Rattle 两份技能是 Agent Skills 形态的规范样本：
- SKILL.md ≈ 16KB 紧凑正文 + `references/{errors.md, large.md, lemmas.md}` 按题检索；
- token 纪律成文："Read `rattle/docs/GUIDE.md` **once (5,000 tokens)**. This page adds what the guide leaves you to find out... Search the long documents **by heading, and don't read them whole**"；
- frontmatter description 精确圈定触发场景（.rt 文件/specs/proofs/契约/循环不变量）。

DevSquad 体检点：主 SKILL.md 与 8 个子技能 manifest 是否有等价的"按需加载"指引；SUB_SKILLS/MODULE_REFERENCE 是否标注了 token 量级与"按标题检索"提示。属技能作者体检，不动语义，P3 级文档批。

### 3.4 CLAUDE.md 单行间接（需先验证，暂缓）

Rattle 的 `CLAUDE.md` 内容仅一行 `@AGENTS.md`——权威内容单源 AGENTS.md，Claude 生态的 `@import` 语义消双源漂移。DevSquad 的 CLAUDE.md 是全量副本（V4.5.16 曾做 18 面 SSOT 同步，本仓对"多副本漂移"有切肤之痛）。

**暂缓理由**：`@import` 是 Claude Code 的解析语义，**TRAE 对 CLAUDE.md 的读取行为未实测**（TRAE 主要读 SKILL.md frontmatter + 工作区 `.trae/skills/`）；若 TRAE 不解析 `@`，CLAUDE.md 变单行会让 TRAE 场景丢全部指令。先做一个一次性行为实测再裁定，否则不动。

## 4. 与 OpenWorker 轮的对照

| 维度 | OpenWorker（2026-12-15） | Rattle（本轮） |
|---|---|---|
| 层关系 | 相邻层（harness/产品层），治理架构同源 | 不相邻层（语言/证明层），**文化与技能形态**同源 |
| 可移植度 | 中（方法论：审批阶梯/熔断/溯源已落地 V4.11.0） | 低（零代码移植），文档与提示词纪律可直接搬 |
| 维护状态 | 活跃（当日 push） | **声明不维护、不接受贡献**（research preview） |
| 跟踪建议 | 季度或大版本触发复查 | **一次性调查即可**，无演进要追 |

## 5. 裁定记录

- 2026-12-22：本调查产出。**全部建议待用户裁定**：
  - 建议立项：① TRUST_MODEL 信任基文档（P2 文档批）；② 技能层反作弊纪律条款（P2，随任意 touching SKILL/SUB_SKILLS 的批次搭车，或注册为契约 C26）。
  - 低成本候选：③ 技能渐进披露体检（P3）；④ CLAUDE.md 单行间接（暂缓，待 TRAE 解析行为实测）。
  - 不立项：语言/证明层、Bazel、x86-model、直接集成。
