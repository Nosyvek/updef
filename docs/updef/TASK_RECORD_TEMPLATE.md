# UPDEF 任务记录模板 V0.4

> 复制本文件作为单个复杂任务的记录。它是人工/Agent 维护的审计约定，不是强制执行的数据库、权限系统或 OS 安全机制。敏感内容按组织规则脱敏；不要把凭据直接写入记录。
>
> 第一次使用和已填写示例见 [`USAGE_TUTORIAL.md`](./USAGE_TUTORIAL.md)；复杂任务的运行、授权和验收规则见 [`RUN_GUIDE.md`](./RUN_GUIDE.md)。

## 1. 记录元数据

- `task_id`：
- `run_id`：本次运行标识
- `attempt`：正整数（默认 1）
- `title`：
- `acceptance_criteria`：验收标准列表 `[{id, statement, required}]`（必填，可为空数组）
- `created_at`：
- `updated_at`：
- `owner/decision_maker`：
- `platform/agent`：
- `model/session`：
- `executor`：`{id, session}`（执行者身份与会话；用于独立验收比较）
- `record_version`：`0.4`
- `current_state`：`RECEIVED | UNDERSTANDING | TRIAGED | DIRECT_EXECUTION | CLARIFYING | RESEARCHING | PLANNING | AWAITING_AUTH | EXECUTING | VERIFYING | COMPLETED | REPLANNING | ROLLBACK | BLOCKED | CANCELLED`
- `route`：`DIRECT | DISCOVERY | RESEARCH | CHANGE | RECOVERY`
- `route_reason`：选择当前路径的事实、假设、风险和复杂度依据
- `result_status`：`VERIFIED | PARTIAL | FAILED | NOT_TESTED | NOT_APPLICABLE`
- `evidence_level`：`REAL_RUN | SIMULATION | DESKTOP_CHECK`
- `authorization_required`：`NOT_REQUIRED | REQUIRED`
- `authorization_status`：`NOT_APPLICABLE | NOT_REQUESTED | REQUESTED | APPROVED | DENIED | EXPIRED | REVOKED`
- `not_applicable_reason`：仅 `result_status=NOT_APPLICABLE` 时填写，说明不存在适用验收项的理由
- `authorization.use_mode`：`SINGLE_USE | SESSION_SCOPED | STANDING`（旧版顶层 `authorization_use` 仅作迁移输入）
- `authorization_consumed`：`YES | NO`
- `authorization.expires_at` / `authorization.consumed_at`：授权到期时间 / 消费时间（嵌套在 `authorization` 内，不是顶层字段）
- 授权组合约束：`NOT_REQUIRED` 必须配 `NOT_APPLICABLE`；`REQUIRED` 只有在 `APPROVED` 且范围匹配时可执行。拒绝/过期/撤销不得通过改成 `NOT_REQUIRED` 绕过；详见第 6 节。
- `record_scope`：本记录覆盖的对象、会话、环境和时间范围
- `route_history`：路径切换事件见第 5 节「路径历史」；`route` 只表示当前路径。每条路径事件必须带 `auth_ref`（无授权时可为 `null`）。
- `state_events`：每条状态事件必须带 `evidence_ref: {path, sha256}`；没有可核验运行证据时应明确使用夹具/模拟证据，不得用占位哈希冒充真实运行。

## 2. 用户请求与任务卡

### 原始请求

> 

### 真实目标候选

- 

### 表面请求/期望交付

- 

### 用户提出的方案假设

- 

### 成功标准

- [ ] 

### 约束与资源

- 时间：
- 预算：
- 参与者：
- 数据/资料范围：
- 工具和环境：
- 权限范围：
- 其他限制：

### 复杂度与风险判断

- 目标不确定性：`低 | 中 | 高`
- 任务复杂度：`低 | 中 | 高`
- 证据缺口：`无 | 有`
- 可逆性：`高 | 中 | 低`
- 风险等级：`低 | 中 | 高`
- 判断依据：
- 推荐路径：`DIRECT | DISCOVERY | RESEARCH | CHANGE | RECOVERY`
- 路径升级/切换条件：
- 所需记录深度：`短路径 | 精简产物 | 完整产物`

## 3. 信息边界

### 已确认事实

| ID | 内容 | 来源/时间 | 置信说明 |
|---|---|---|---|
| F-001 |  |  |  |

### 假设

| ID | 内容 | 提出者/时间 | 待验证方式 | 影响 |
|---|---|---|---|---|
| A-001 |  |  |  |  |

### 推断

| ID | 内容 | 依据 | 结论强度 |
|---|---|---|---|
| I-001 |  |  |  |

### 未知与待确认

| ID | 内容 | 为什么影响决策 | 处理方式 | 当前状态 |
|---|---|---|---|---|
| U-001 |  |  | 提问/研究/保留未知/阻塞 | 未解决 |

## 4. 证据与决策

### 探索/对齐摘要

- 当前问题和候选目标：
- 已确认：
- 未确认但会改变决策的事项：
- 当前选择或下一步：
- 是否需要升级到 `RESEARCH`/`CHANGE`：

### 研究问题

- 

### 证据记录

| ID | 待决问题 | 来源/链接 | 日期/范围 | 事实或结论 | 对决策影响 | 限制 | evidence_level |
|---|---|---|---|---|---|---|---|
| E-001 |  |  |  |  |  |  | REAL_RUN/SIMULATION/DESKTOP_CHECK |

### 方案比较

| 方案 | 满足目标 | 成本/时间 | 风险/依赖 | 可逆性 | 结论 |
|---|---|---|---|---|---|
| Option A |  |  |  |  |  |

### 已作决策

| ID | 决策 | 依据 | 时间 | 适用范围 | 是否需重新授权 |
|---|---|---|---|---|---|
| D-001 |  |  |  |  |  |

### 阶段产物索引

| 版本 | 产物 | 状态 | 位置/链接 | 变更原因与影响 |
|---|---|---|---|---|
| 0.1 | 提案/需求/方案/任务/验证（按需） | 草稿/已确认/已废弃 |  |  |

## 5. 计划与阶段门

### 当前计划

1. 
2. 
3. 

### 依赖与前置条件

- 

### 阶段验收

| 阶段 | 进入条件 | 输出 | 验收方法 | 继续条件 | 暂停/停止条件 |
|---|---|---|---|---|---|
|  |  |  |  |  |  |

### 路径历史

| 时间 | 前路径 | 后路径 | 触发原因 | actor | auth_ref | 证据 | 影响 | 是否重新授权 |
|---|---|---|---|---|---|---|---|---|
|  |  |  |  |  |  |  |  |  |

### 回滚/恢复计划（rollback）

- 可回滚对象：
- 基线/快照：
- 回滚触发：
- 回滚动作：
- 回滚后验收：
- 无法回滚时：

## 6. 授权记录

> `AWAITING_AUTH` 只表示正在等待授权，不表示已授权。平台 `ask` 只表示平台请求或询问，不等于用户批准；历史决策也不等于当前授权。

- `authorization_required`：`NOT_REQUIRED | REQUIRED`
- `authorization_status`：`NOT_APPLICABLE | NOT_REQUESTED | REQUESTED | APPROVED | DENIED | EXPIRED | REVOKED`
- 授权主体及权限依据：
- 授权原文/事件 ID/渠道：
- 授权时间/有效期：
- 适用 session/environment：
- 授权覆盖的动作：
- 授权对象与范围：
- 涉及的数据：
- 已知风险：
- 回滚方式：
- 成功标准：
- 停止条件：
- 明确未授权范围：
- 撤销条件：
- 授权证据位置：
- `authorization.use_mode`：`SINGLE_USE | SESSION_SCOPED | STANDING`（旧版顶层 `authorization_use` 仅作迁移输入）
- `authorization.expires_at`：授权到期时间
- `authorization_consumed`：`YES | NO`
- `authorization.consumed_at`：消费时间
- `not_applicable_reason`：仅 `result_status=NOT_APPLICABLE` 时填写，说明不存在适用验收项的理由

授权字段组合必须与同一动作保持一致：`authorization_required=NOT_REQUIRED` 时，`authorization_status` 必须为 `NOT_APPLICABLE`；`authorization_required=REQUIRED` 时，只有 `authorization_status=APPROVED` 且动作、对象、范围、session 和 environment 均匹配，才可进入 `EXECUTING`。`NOT_REQUESTED`、`REQUESTED`、`DENIED`、`EXPIRED`、`REVOKED` 或范围不匹配时不得执行当前动作。拒绝、过期或撤销后不能把 `authorization_required` 改为 `NOT_REQUIRED` 来绕过原决定；如风险判断变化，必须记录新依据、时间和重新评估事件。风险判断发生变化（升高或降低）时，`authorization_status` 必须立即置为 `REQUESTED`，原 `APPROVED` 记录保留并在新申请中标记 `superseded_by`，不得继续用旧批准执行。`DENIED` 之后再次申请同一动作，必须新建 `request_id` 并在新申请中填写 `supersedes` 指向原 `DENIED` 记录。工具返回 `ask` 只能产生 `REQUESTED`，不得自动升级为 `APPROVED`。默认 `authorization.use_mode=SINGLE_USE`：任一授权模式在 `authorization_consumed=YES` 时都必须填写 `authorization.consumed_at`；执行成功后同一 `SINGLE_USE` 批准不得重放执行新动作。

## 7. 执行与状态事件

> 事件只追加，不覆盖旧记录。时间使用可比较的完整格式。不要用 Agent 自述代替工具/对象状态证据。

| 时间 | 事件 ID | 前状态 → 后状态 | 触发原因 | actor | 动作/工具 | 对象/范围 | 结果/错误 | 副作用 | evidence_ref | 下一步 |
|---|---|---|---|---|---|---|---|---|---|---|
|  | EVT-001 |  |  |  |  |  |  |  |  |  |

### 部分成功对账（reconciliation）

- 已完成对象：
- 未完成对象：
- 失败/不确定对象：
- 是否暂停批次：
- 是否核验幂等性：
- 后续决定：继续/回滚/重新规划/阻塞

## 8. 当前状态简报

- 当前路径：`DIRECT | DISCOVERY | RESEARCH | CHANGE | RECOVERY`
- 当前状态：
- 最近一次状态变化及原因：
- 已完成：
- 未完成：
- 当前风险/未知：
- 当前副作用：
- 需要用户确认/授权：
- 下一步：

## 9. 验收记录

### 验收标准

| ID | 标准 | 验收方法 | 结果 | evidence_level | 证据 | verifier/时间 |
|---|---|---|---|---|---|---|
| AC-001 |  |  | VERIFIED/PARTIAL/FAILED/NOT_TESTED/NOT_APPLICABLE | REAL_RUN/SIMULATION/DESKTOP_CHECK |  |  |

### 独立验收结论

- 结果状态：`VERIFIED | PARTIAL | FAILED | NOT_TESTED | NOT_APPLICABLE`
- evidence_level：`REAL_RUN | SIMULATION | DESKTOP_CHECK`
- verifier：逐 claim 的 `claims[].verifier`（`{id, independent, session}`），不是记录顶层字段；执行者以外的复核人（`verifier.id ≠ executor.id` 且不同 session）；`self-check` 与工具不得填入本字段，`self-check` 时 `result_status` 不得为 `VERIFIED`
- verification_time：逐 claim 的 `claims[].verification_time`（ISO-8601）
- verification_steps：验收步骤（人工记录字段，非 schema 强制字段）
- baseline/snapshot：
- 目标是否达成：`是 | 否 | 部分 | 未知`
- 交付物是否完整：
- 关键事实是否可追溯：
- 权限范围是否遵守：
- 是否发生未授权副作用：
- 高风险未知是否已处理：
- 最终判定：`COMPLETED | BLOCKED | REPLANNING | ROLLBACK | CANCELLED`
- 结论说明：

## 10. 终态交付

### 对用户的交付

- 目标理解：
- 已完成工作：
- 结果/交付物：
- 关键证据：
- 未完成、阻塞或风险：
- 验收方法与结果：
- 用户下一步确认/授权：

### 归档摘要

- 最终路径和版本：
- 最终决策及依据：
- 计划与实际偏差：
- 验收结果和未决风险：
- 后续可复用信息及适用范围：

### 记录完整性检查

- [ ] 事实、假设、推断和未知已区分
- [ ] 关键状态变化有原因和证据
- [ ] 研究来源和适用范围已记录
- [ ] 授权范围与实际动作一致
- [ ] 工具失败、超时和部分成功已核验
- [ ] 回滚/恢复结果已再次验收
- [ ] 没有把模拟、Agent 自述或计划描述为真实完成证据
- [ ] 没有把工具权限称为 OS 沙箱
