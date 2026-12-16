# 工作流程与任务生命周期 V0.4

## 1. 生命周期

```text
RECEIVED
  ↓
UNDERSTANDING
  ↓
TRIAGED
  ├─ DIRECT_EXECUTION ─→ VERIFYING
  ├─ CLARIFYING ────────→ TRIAGED
  ├─ RESEARCHING ────────→ TRIAGED
  └─ PLANNING ───────────→ AWAITING_AUTH

AWAITING_AUTH ─→ EXECUTING ─→ VERIFYING

VERIFYING
  ├─ COMPLETED ─────────→（可回滚）ROLLBACK
  ├─ REPLANNING ─→ TRIAGED
  ├─ ROLLBACK ───→ VERIFYING
  └─ BLOCKED ────→ CLARIFYING / AWAITING_AUTH / CANCELLED
```

任一非终态可转入 `BLOCKED`；除 `COMPLETED` 外的非终态均可转入 `CANCELLED`；完整迁移表见 §1.1。

### 1.1 状态迁移表（机器可读契约）

下表与 `state_machine.json` 的 `transitions` / `universal_transitions` 一一对应，是记录校验器判断 `state_events` 是否合法的唯一依据；表外迁移一律视为非法，不得以"特例"或"状态事件说明"绕过。

| 当前状态 | 允许的下一状态 |
|---|---|
| `RECEIVED` | `UNDERSTANDING`、`BLOCKED`、`CANCELLED` |
| `UNDERSTANDING` | `TRIAGED`、`CLARIFYING`、`BLOCKED`、`CANCELLED` |
| `TRIAGED` | `DIRECT_EXECUTION`、`CLARIFYING`、`RESEARCHING`、`PLANNING`、`BLOCKED`、`CANCELLED` |
| `DIRECT_EXECUTION` | `VERIFYING`、`BLOCKED`、`CANCELLED` |
| `CLARIFYING` | `TRIAGED`、`BLOCKED`、`CANCELLED` |
| `RESEARCHING` | `TRIAGED`、`BLOCKED`、`CANCELLED` |
| `PLANNING` | `AWAITING_AUTH`、`TRIAGED`、`BLOCKED`、`CANCELLED` |
| `AWAITING_AUTH` | `EXECUTING`、`REPLANNING`、`BLOCKED`、`CANCELLED` |
| `EXECUTING` | `VERIFYING`、`REPLANNING`、`BLOCKED`、`CANCELLED` |
| `VERIFYING` | `COMPLETED`、`REPLANNING`、`ROLLBACK`、`BLOCKED`、`CANCELLED` |
| `COMPLETED` | `ROLLBACK` |
| `REPLANNING` | `TRIAGED`、`BLOCKED`、`CANCELLED` |
| `ROLLBACK` | `VERIFYING`、`BLOCKED`、`CANCELLED` |
| `BLOCKED` | `CLARIFYING`、`AWAITING_AUTH`、`TRIAGED`、`EXECUTING`、`VERIFYING`、`REPLANNING`、`CANCELLED` |
| `CANCELLED` | （终态，无出边） |

补充约束：

- `BLOCKED` 可从任一非终态转入，但只有满足解除条件（阻塞原因消失、补齐权限/资料、重新获得授权或决定取消）才允许转出；转出到 `EXECUTING`/`VERIFYING` 仍需满足 §3.1.1 的授权组合约束。
- `COMPLETED` 不是不可逆终态：发现交付缺陷或超授权结果时只能先转 `ROLLBACK` 再回 `VERIFYING`，不得从 `COMPLETED` 直接改写为 `BLOCKED` 或 `CANCELLED` 掩盖已完成记录。
- 每次迁移必须向 `state_events` 追加一条 `{from, to, at, reason, actor, evidence_ref}`；`from` 必须等于上一条的 `to`，末条 `to` 必须等于 `current_state`，时间不得倒退。
- `route` 切换是另一条独立轨迹，必须追加到 `route_history`（见 §6），不能只写状态事件。

## 2. 状态定义与进入条件

### RECEIVED

接收原始任务、对话上下文、用户限制和可用工具。此状态不执行外部动作。

### UNDERSTANDING

形成任务卡：真实目标候选、表面请求、解决方案假设、期望交付、已知约束、未知项、初步成功标准和潜在风险。若多个解释会改变路径，进入 `CLARIFYING`。

### TRIAGED

评估目标不确定性、复杂度、风险、可逆性、证据缺口、资源限制和用户意图，并选择最小必要路径。

### DIRECT_EXECUTION

仅用于目标、输入、输出和验收明确，风险低、无外部副作用或可安全逆转、不需研究的任务。

### CLARIFYING

只提出会改变目标、方案、约束、成功标准、风险或权限的问题。用户回答后更新任务上下文并回到 `TRIAGED`。

### RESEARCHING

围绕具体待决问题收集官方资料、原始资料或内部一手资料。记录来源、日期、适用范围、证据强度和对决策的影响。研究达到足够决策证据或资料不可得时回到 `TRIAGED`。

### PLANNING

需要多步骤、依赖、方案权衡、重要资源或较大返工成本时使用。输出阶段、任务、依赖、资源、验收、暂停、停止和回滚条件。若下一步有副作用，进入 `AWAITING_AUTH`；若只是建议或草案，可回到 `TRIAGED` 等待用户选择。

### AWAITING_AUTH

等待明确授权。授权请求必须列明动作、对象、范围、数据、风险、回滚方式、预期结果和停止条件。拒绝、过期、范围不清或超出授权均不得进入执行。

### EXECUTING

只执行已授权范围内的动作。每次工具调用记录输入、结果、耗时、错误和副作用。工具失败采用有限重试和超时；重试前检查幂等性和部分成功。

### VERIFYING

按照任务风险和复杂度验收。可用格式校验、对账、抽样、回归、权限测试、用户确认或现场核验。工具显示成功不等于任务成功。

### COMPLETED

目标、交付、必要步骤、验收、来源、权限和风险均已满足或明确处理。交付结果和记录。

### REPLANNING

用户改目标、关键约束变化、研究否定假设、执行环境不符、验收失败或部分成功需要新路径时进入。更新上下文后回到 `TRIAGED`。

### ROLLBACK

发生可逆失败、部分成功或结果超出授权时使用。先保护现状，按批准的回滚方案执行，再回到 `VERIFYING`。无法安全回滚则转 `BLOCKED`。

### BLOCKED

缺少权限、关键资料、无法验证结果、风险不可接受或工具持续失败。说明阻塞、影响和需要用户决定的事项；不得假装完成。

### CANCELLED

用户取消、风险超出可接受范围、或任务继续已无价值时结束。保留取消原因和已发生的影响。

## 3. 路径选择与阶段产物

路径标签与状态分开记录。路径说明任务采用哪种最小工作形态，状态说明当前进行到哪里；路径可以升级、回退或切换，不把阶段当作不可回退的瀑布流程。

| 路径 | 进入条件 | 最小产物 | 完成/离开条件 |
|---|---|---|---|
| `DIRECT` | 目标、输入、输出、验收明确，低风险且无需研究 | 简短任务卡、执行结果、验收记录 | 验收通过进入 `COMPLETED`；发现未知、失败或风险变化转 `DISCOVERY`/`RESEARCH`/`RECOVERY` |
| `DISCOVERY` | 目标、范围或成功标准存在会改变决策的歧义 | 探索/对齐摘要和已确认/未确认事项 | 当前目标足够明确回 `TRIAGED`；需要事实转 `RESEARCH`；形成变更方案转 `CHANGE` |
| `RESEARCH` | 外部事实、能力、政策、成本或内部资料会改变选择 | 研究问题、来源、结论、限制和决策影响 | 证据足够回 `TRIAGED`；关键证据不可得转 `BLOCKED`；需要实施转 `CHANGE` |
| `CHANGE` | 多步骤、依赖、方案权衡、较大返工成本或真实变更 | 精简或完整的提案/需求/方案/任务/验证包 | 计划可执行且无待批副作用回 `TRIAGED`；需要副作用授权进入 `AWAITING_AUTH`；执行后 `VERIFYING` |
| `RECOVERY` | 部分成功、偏差、失败、验收不通过或计划失效 | 对账、保护措施、回滚或重新规划决定 | 回滚后验收进入 `VERIFYING`；新计划回 `TRIAGED`；无法安全继续进入 `BLOCKED` |

### 阶段产物的按需深度

- 低复杂度任务只需保留当前任务卡和验收结果。
- 中复杂度任务至少保留探索/对齐摘要，或研究记录、精简方案和任务清单中的适用部分。
- 高复杂度或高风险任务至少保留可审阅的提案、需求/成功标准、方案、任务清单、验证计划、授权和归档结果；执行中允许更新这些产物，但必须记录变更原因和影响。
- `VERIFIED`、`PARTIAL`、`FAILED` 是结果判定，可作为验收结果字段；它们不是生命周期状态。只有满足终态条件时才使用 `COMPLETED`，`PARTIAL` 或 `FAILED` 通常触发 `RECOVERY`、`BLOCKED` 或用户决定。

不是每个任务都经过所有状态。授权由风险和副作用触发；简单无副作用任务不应被流程化阻塞。

## 3.1 状态、结果和证据兼容规则

三类字段必须分开记录：

- `route`：当前工作形态，取 `DIRECT | DISCOVERY | RESEARCH | CHANGE | RECOVERY`；
- `current_state`：生命周期当前位置；
- `result_status`：当前验收/证据结果，取 `VERIFIED | PARTIAL | FAILED | NOT_TESTED | NOT_APPLICABLE`；
- `evidence_level`：关键证据来源，取 `REAL_RUN | SIMULATION | DESKTOP_CHECK`。

`evidence_level` 不会自动提升 `result_status`：真实运行仍需独立验收；模拟只能证明流程/记录契约；桌面检查只能证明静态文档或配置。

### 3.1.1 证据等级与结论的作用域（V0.4 新增）

- 结论以 claim 为单位记录：每条 claim 带 `claim_scope`（`FLOW | RECORD_CONTRACT | STATIC_DOC | STATIC_CONFIG | REAL_BEHAVIOR`）、`result_status`、`evidence_level`、证据位置与验收人。
- 声称"真实行为"（`claim_scope=REAL_BEHAVIOR`）的 claim 必须使用 `REAL_RUN`；`SIMULATION` 只能支持 `FLOW`/`RECORD_CONTRACT`；`DESKTOP_CHECK` 只能支持 `STATIC_DOC`/`STATIC_CONFIG`。
- 记录级 `evidence_level` 取所有 claim 的最低等级（`DESKTOP_CHECK < SIMULATION < REAL_RUN`）。
- 记录级 `result_status` 由 claims 聚合，规则唯一：存在 `FAILED` 时，另有 `VERIFIED`/`PARTIAL` 为 `PARTIAL`，否则 `FAILED`；否则存在 `PARTIAL` 为 `PARTIAL`；否则存在 `NOT_TESTED` 时，有 `VERIFIED` 为 `PARTIAL`、否则 `NOT_TESTED`；全部 `VERIFIED` 才为 `VERIFIED`。claims 为空时，只有同时存在 `not_applicable_reason` 才聚合为 `NOT_APPLICABLE`，否则为 `NOT_TESTED`；所有 claim 均为 `NOT_APPLICABLE` 时才可聚合为 `NOT_APPLICABLE`，`NOT_APPLICABLE` 与其他 claim 结果混合时记录无效。
- `VERIFIED` 必须由独立验收人写入：`verifier.id ≠ executor.id` 且 `verifier.session ≠ executor.session`；`self-check` 不是独立验收，`self-check` 时 `result_status` 不得为 `VERIFIED`。
| current_state/交付情况 | 允许的 result_status | 规则 |
|---|---|---|
| `RECEIVED`、`UNDERSTANDING`、`TRIAGED`、`CLARIFYING`、`RESEARCHING`、`PLANNING`、`DIRECT_EXECUTION`、`EXECUTING` | `NOT_TESTED`；如已有可独立核验的阶段性结果，可用 `PARTIAL` | 这些状态通常尚未完成最终验收；不得把阶段产物或工具返回成功写成最终完成 |
| `COMPLETED` | `VERIFIED`；特殊情况下可用 `NOT_APPLICABLE` | `NOT_APPLICABLE` 必须填写 `not_applicable_reason` 说明确实不存在适用验收项；不得用它隐藏未测试工作 |
| `VERIFYING` | `VERIFIED`、`PARTIAL`、`FAILED`、`NOT_TESTED` | `VERIFIED` 代表验收已完成；若已完成交付，应转 `COMPLETED` |
| `AWAITING_AUTH` | `NOT_TESTED` | 等待授权不得有实际执行事件；不得报告为完成 |
| `REPLANNING`、`ROLLBACK` | `PARTIAL`、`FAILED`、`NOT_TESTED` | 新计划或回滚完成并独立验收后再更新结果 |
| `BLOCKED` | `PARTIAL`、`FAILED`、`NOT_TESTED` | 必须记录阻塞原因、已完成部分和解除条件 |
| `CANCELLED` | `PARTIAL`、`FAILED`、`NOT_TESTED`、`NOT_APPLICABLE` | 记录取消原因、已发生影响和残留结果；不能用 `COMPLETED` 掩盖取消 |

`PARTIAL` 或 `FAILED` 必须进入 `RECOVERY` 路径、阻塞或用户决定，不能直接搭配 `COMPLETED`。`NOT_TESTED` 不能报告为完成。`NOT_APPLICABLE` 仅允许用于 `COMPLETED`（必须填写 `not_applicable_reason`，说明不存在适用验收项的理由）或 `CANCELLED`，其他状态不得使用 `NOT_APPLICABLE`。授权字段还必须满足以下组合约束：

- `authorization_required=NOT_REQUIRED` 时，`authorization_status` 必须为 `NOT_APPLICABLE`；不得同时记录 `DENIED`、`EXPIRED` 或 `REVOKED`。
- `authorization_required=REQUIRED` 时，只有 `authorization_status=APPROVED` 且动作、对象、范围、会话和环境全部匹配，才允许进入 `EXECUTING`。
- `NOT_REQUESTED`、`REQUESTED`、`DENIED`、`EXPIRED`、`REVOKED` 或范围不匹配时，必须停留在 `AWAITING_AUTH`、`BLOCKED`、`REPLANNING` 或 `CANCELLED`，不得执行当前动作。
- 低风险动作若从 `REQUIRED` 变为 `NOT_REQUIRED`，必须记录风险判断变化、依据和时间；不能用 `NOT_REQUIRED` 覆盖已有的拒绝、过期或撤销事件。
- 风险判断发生变化（升高或降低）时，`authorization_status` 必须立即置为 `REQUESTED`，原 `APPROVED` 记录保留并在新申请中标记 `superseded_by`；不得继续用旧批准执行任何动作。
- `DENIED` 之后再次申请同一动作，必须新建 `request_id`，并在新申请中填写 `supersedes` 指向原 `DENIED` 记录；原记录不得覆盖或改写为 `NOT_REQUIRED`。
- 工具返回 `ask` 只能产生 `authorization_status=REQUESTED`，不得自动升级为 `APPROVED`；工具返回 `allow` 不等于 `APPROVED`，`deny` 不等于 `DENIED`（`DENIED` 必须来自授权方）。

只有在上述授权组合合法且范围匹配时，才允许进入 `EXECUTING`。

### 3.2 授权生命周期（V0.4 新增）

- 每条授权必须记录规范字段 `authorization.use_mode`：`SINGLE_USE | SESSION_SCOPED | STANDING`；未声明时默认 `SINGLE_USE`。旧版模板中的顶层 `authorization_use` 仅作为迁移输入，不得与嵌套字段产生冲突。
- 执行前重新校验：`authorization_status=APPROVED`、动作/对象/范围/session/environment 五项匹配、未过期、未撤销、`SINGLE_USE` 时未被消费、风险判断未变化；任一不满足不得执行。
- 执行开始时记录消费事件（`authorization_consumed: YES | NO` 与 `authorization.consumed_at`）；任一 `use_mode` 在 `authorization_consumed=YES` 时都必须有 `consumed_at`，且不得晚于 `expires_at`；`SINGLE_USE` 执行成功后置 `authorization_consumed=YES`，同一批准不得重放执行新动作。
- 跨记录重放判定：同一 `(task_id, request_id)` 的 `SINGLE_USE` 授权（含未声明 `use_mode` 的默认情形）被消费后，其他记录不得在同一 attempt 再次消费该授权，也不得在更晚 attempt 再次引用该 `request_id`；`attempt` 必须为正整数；`SESSION_SCOPED`/`STANDING` 不适用该跨记录规则。
- `authorization_required=REQUIRED` 时授权块必须可追溯：`APPROVED` 必须含 `request_id`、`use_mode`、`basis`、`scope`；`REQUESTED`/`DENIED`/`EXPIRED`/`REVOKED` 必须含 `request_id`、`basis`、`scope`；`NOT_REQUESTED` 至少填写 `basis`。
- `SESSION_SCOPED` 仅在批准 session 内有效，session 结束或 `expires_at` 到期即 `EXPIRED`；`STANDING` 每次执行前仍需重新校验。
- 超时、部分成功或未知状态不会自动延长授权；重试、回滚或扩大范围需要重新评估和重新授权。
- 当前 `authorization_status` 枚举不新增 `CONSUMED`，消费以 `authorization_consumed` 字段与事件记录表达。

## 4. 工具失败规则

- 每个工具按平台和任务预设有限重试次数；未定义时默认最多 2 次重试。
- 每次重试前检查：是否超时、是否幂等、是否可能已经部分成功、重试会否扩大影响。
- 超时不等于未执行；先查询状态或核对结果，再决定重试。
- 非幂等操作失败后不得盲目重试，必须先核验或请求人工判断。
- 发现部分成功时暂停批次，记录已完成和未完成对象，先核验再继续或回滚。
- 反复失败时进入 `BLOCKED` 或 `REPLANNING`，不得无限重试。

## 5. 上下文变更

以下变化必须重新评估：目标、预算、时间、范围、数据、权限、风险、成功标准、工具可用性和用户优先级。记录变更前后、原因、证据、影响和是否需要重新授权。

## 6. 运行记录与终态交付

对多步骤、研究、授权、执行、部分成功或恢复任务，使用 `TASK_RECORD_TEMPLATE.md` 维护当前状态、追加事件和终态交付；启动与使用步骤见 `RUN_GUIDE.md`。记录至少包含任务卡、事实/假设/未知、证据、决策、计划、授权、执行事件、部分成功对账、验收和下一步。

状态变更必须记录时间、前状态、后状态、触发原因、证据、影响和下一步。当前状态可以更新，但历史事件不得静默覆盖。模板是可审计协作约定，不是自动状态机或权限隔离机制。

路径变化（`route` 切换）必须向 `route_history` 追加一条记录：时间、前路径、后路径、触发原因、`actor`、`auth_ref`（无授权时为 `null`）、证据、影响、是否重新授权；不得只写状态事件或静默覆盖。

终态交付的最小字段：

- `COMPLETED`：目标/交付、实际完成工作、验收方法与结果状态、关键证据、未决风险和授权范围；
- `BLOCKED`：阻塞原因、已完成/未完成、影响和风险、保护措施、解除条件；
- `REPLANNING`：触发变化、原计划失效部分、已完成/部分成功、新假设和新路径；
- `ROLLBACK`：回滚对象、基线、回滚结果和回滚后验收；
- `CANCELLED`：取消原因、已发生影响、保留的结果和后续处理。

`AWAITING_AUTH` 只表示等待授权，必须列出动作、对象、范围、数据、风险、回滚、成功标准和停止条件；没有明确批准不得进入 `EXECUTING`。

## 7. 完成检查

完成前至少回答：目标是否达成？关键事实是否可追溯？结果是否经过适当验收？是否有未处理的高风险未知？是否超出授权？是否需要用户确认？复杂任务的运行记录是否完整？任一关键问题为“否”时，不得标记 `COMPLETED`。

## 8. 违规模式（反例目录）

以下模式在审计中反复出现，均为**违规**；每条给出错误写法、违规点和正确做法。记录校验器（`updef_check.py record`）会机器拦截其中可结构化判断的部分。

| 编号 | 错误写法（违规模式） | 违规点 | 正确做法 |
|---|---|---|---|
| V-01 | Agent 自检后在 `verifier` 写 `self-check` 或工具名，并把 `result_status` 写为 `VERIFIED` | 违反独立验收：`verifier.id ≠ executor.id` 且 `verifier.session ≠ executor.session` | 写 `PARTIAL` 或 `NOT_TESTED`，等待独立验收人写入 `VERIFIED` |
| V-02 | 用 `SIMULATION` 证据支撑 `claim_scope=REAL_BEHAVIOR` 的 claim | 证据等级与结论作用域错配（§3.1.1） | 模拟只能声明 `FLOW`/`RECORD_CONTRACT`；真实行为须 `REAL_RUN` |
| V-03 | `current_state=COMPLETED` 搭配 `PARTIAL`/`FAILED`/`NOT_TESTED` | 违反合法组合矩阵（§3.1） | 只能改回 `VERIFYING`/`BLOCKED`/`CANCELLED` 等合法状态，或补齐验收后再 `COMPLETED` |
| V-04 | 工具返回成功即写"已完成/已验证" | 工具显示成功不等于任务成功（§2 `VERIFYING`） | 按风险做对账、抽样或独立验收后再定结果 |
| V-05 | 风险变化后继续沿用旧 `APPROVED` 执行 | 旧批准必须失效并重新申请（§3.1 授权组合约束） | `authorization_status` 置 `REQUESTED`，新申请标记 `superseded_by` |
| V-06 | 工具返回 `ask` 后直接写成 `APPROVED`；`allow` 当作 `APPROVED`；`deny` 当作 `DENIED` | 授权状态只能来自授权方（§3.1） | `ask` 只产生 `REQUESTED`；`DENIED` 必须由授权方给出 |
| V-07 | `DENIED` 后覆盖原记录为 `NOT_REQUIRED`，或复用原 `request_id` 再次申请 | 禁止覆盖拒绝/过期/撤销事件（§3.1） | 新建 `request_id` 并填 `supersedes` 指向原 `DENIED` |
| V-08 | 路径切换只写在 `state_events` 或正文里，不追加 `route_history`；或写 `CHANGE → CHANGE` 空切换 | 违反 `route_history` 强制追加（§6） | 每次路径切换追加完整记录，链首尾与 `route` 一致，不写空切换 |
| V-09 | 直接改写旧状态事件/旧授权，不保留历史 | 历史事件不得静默覆盖（§6） | 只追加新事件，旧事件原样保留 |
| V-10 | 用 `NOT_APPLICABLE` 掩盖未测试项，或不填 `not_applicable_reason` | `NOT_APPLICABLE` 仅限 `COMPLETED`（须填理由）或 `CANCELLED` | 未测试就写 `NOT_TESTED`；确无验收项时写明理由 |
| V-11 | 把多个维度拼成一个非枚举词（如"模拟专用"下划线拼接标记、用斜杠连接 `FAIL` 与 `BLOCKED`、给 `VERIFIED` 加 `LIMITED` 后缀、用斜杠连接 `INCOMPLETE` 与 `BLOCKED`） | 违反字段取值枚举（§3.1） | 拆成 `current_state`、`result_status`、`evidence_level` 三个显式字段分别填写 |
| V-12 | 部分成功后不写 `reconciliation` 就继续或重试 | `PARTIAL` 必须记录已完成/未完成对象对账 | 先暂停批次、对账、核验，再继续或回滚 |
| V-13 | 超时/失败后不检查幂等性直接重试非幂等操作 | 违反工具失败规则（§4） | 先查询状态或核对结果，非幂等操作请求人工判断 |
| V-14 | `authorization_consumed=YES` 但无 `consumed_at`，或 `SINGLE_USE` 批准被重放执行新动作 | 违反授权生命周期（§3.2） | 执行开始记录消费事件；`SINGLE_USE` 成功后不得重放 |

## 9. V0.3 → V0.4 迁移指南

从 V0.3 记录或模板迁移到 V0.4 时，按以下步骤处理；迁移只做**追加和补字段**，不得删除已有事件或改写历史。

1. **状态枚举对齐**：确认 `current_state` 只取 15 个枚举值（§1.1 表中全部状态）；把历史文档里的非枚举拼接词（模拟专用标记、斜杠连接的状态词、带 `LIMITED` 后缀的伪结果值）拆为 `current_state` + `result_status` + `evidence_level` 三个字段。
2. **补 `authorization_consumed`**：V0.3 记录没有该字段的，按实际补 `YES`/`NO`；`authorization_status` 枚举不新增 `CONSUMED`，已消费但无 `consumed_at` 的补消费事件时间；`authorization` 块内补 `use_mode`（默认 `SINGLE_USE`）。
3. **补 `claims`**：把原有结论拆成 claim 列表，每条带 `claim_scope`、`result_status`、`evidence_level`、`evidence_ref`、`verifier`；记录级 `result_status` 改为 `aggregate(claims)`，`evidence_level` 取 claims 最低等级（§3.1.1）。
4. **补 `route_history`**：若记录发生过路径切换，追加完整 `route_history`（含首次路径）；只有 `state_events` 的，补一条路径记录而不是删除状态事件。
5. **补 `not_applicable_reason`**：使用 `NOT_APPLICABLE` 的记录必须补理由，且状态只能是 `COMPLETED` 或 `CANCELLED`；否则改回 `NOT_TESTED`。
6. **补 `reconciliation` / `rollback` / `blocked` / `cancel` 块**：`PARTIAL` 补对账，`ROLLBACK` 补回滚计划与回滚后验收，`BLOCKED` 补阻塞原因与解除条件，`CANCELLED` 补取消原因与残留影响。
7. **重跑校验**：用 `TASK_RECORD.schema.json`（v2.2）与 `state_machine.json` 运行 `updef_check.py record`，确认 schema、聚合、合法组合、事件链、授权一致性全部通过。
8. **文档同步**：以 V0.4 文档集替换旧版同名文档，`MODULES.md` 等未随包文件需同步版本号与字段引用；历史报告只追加"迁移说明"，不改写旧结论。
