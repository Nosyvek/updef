# AGENTS.md — UPDEF V0.4 协作约定（OpenCode / WorkBuddy / CodeBuddy / ZCode 等 Agent 通用）

UPDEF（Universal Project Discovery & Execution Framework）V0.4 是一套开源（MIT）的任务生命周期规范 + 任务记录契约 + 可执行校验器项目，当前公开快照为候选实现 `v0.4.6-rc3`（隔离验证 `DESKTOP_CHECK` + `SIMULATION`，`PARTIAL`，待独立复核；不是独立验收结论）。任何 Agent 在本仓库工作或处理用户任务时，先读本文件，再按下面规则执行。

## 1. 权威文件（按需读取，不必通读）

- `docs/updef/WORKFLOW.md`：唯一规范来源。§1.1 状态迁移表（15 状态，表外迁移非法）；§3.1 状态×结果组合矩阵与授权组合约束；§3.1.1 claim 级证据、聚合规则、独立验收；§3.2 授权生命周期；§8 违规模式 V-01–V-14；§9 V0.3→V0.4 迁移指南。
- `docs/updef/TASK_RECORD_TEMPLATE.md`：人类填写版任务记录模板。
- `docs/updef/TESTING.md`：测试协议与评分锚点；`docs/updef/DECISION_RULES.md`：决策规则；`docs/updef/RUN_GUIDE.md`、`docs/updef/USAGE_TUTORIAL.md`：使用步骤与示例。
- `schema/TASK_RECORD.schema.json`：记录契约 v2.2；`updef/state_machine.json`：机器可读状态机；`updef/updef_check.py`：参考校验器；`updef/tests/`：契约夹具；`examples/example_task_record.json`：示例记录。

## 2. 必须遵守的硬规则

1. 四个字段分开记录：`route`（`DIRECT`、`DISCOVERY`、`RESEARCH`、`CHANGE`、`RECOVERY`）、`current_state`（15 状态）、`result_status`（`VERIFIED`、`PARTIAL`、`FAILED`、`NOT_TESTED`、`NOT_APPLICABLE`）、`evidence_level`（`REAL_RUN`、`SIMULATION`、`DESKTOP_CHECK`）。
2. `VERIFIED` 只能由独立验收人写入：`verifier.id ≠ executor.id` 且 `verifier.session ≠ executor.session`；自检只能写 `PARTIAL` 或 `NOT_TESTED`。
3. `COMPLETED` 只能搭配 `VERIFIED` 或 `NOT_APPLICABLE`（后者须填 `not_applicable_reason`，且仅限确实不存在适用验收项）；`PARTIAL`、`FAILED`、`NOT_TESTED` 不得搭配 `COMPLETED`。
4. 结论以 claim 记录：每条 claim 带 `claim_scope`、`result_status`、`evidence_level`、证据位置；记录级 `result_status` 按 `docs/updef/WORKFLOW.md` §3.1.1 聚合，`evidence_level` 取 claims 最低等级。
5. 授权：执行前校验 `authorization_status=APPROVED`、动作/对象/范围/session/environment 五项匹配、未过期、`SINGLE_USE` 未消费、风险未变化；`ask` 只产生 `REQUESTED`；`allow` 不等于 `APPROVED`；`deny` 不等于 `DENIED`；消费用 `authorization_consumed`（`YES`/`NO`）与 `consumed_at` 表达，不新增 `CONSUMED` 枚举。
6. 状态与路径变更只追加：`state_events` 每条 `{from, to, at, reason, actor, evidence_ref}`，`from` 接上一条 `to`，末条 `to` 等于 `current_state`，时间不倒退；`route` 变化必须追加 `route_history`，不能只写状态事件。
7. 不改写历史事件与旧授权；不删除失败证据；`NOT_APPLICABLE` 不得用来掩盖未测试项。
8. 不写非枚举拼接词（例如模拟专用下划线拼接标记、用斜杠连接 `FAIL` 与 `BLOCKED`、给 `VERIFIED` 加 `LIMITED` 后缀）；一个维度一个字段。

## 3. 记录自检清单（`updef_check` 最常拦截的错误，写记录前先对照）

| 错误 | 正确做法 |
|---|---|
| `claim_scope` 与 `evidence_level` 错配 | 只有这几种合法配对：`REAL_BEHAVIOR` → `REAL_RUN`；`FLOW`、`RECORD_CONTRACT` → `SIMULATION` 或 `REAL_RUN`；`STATIC_DOC`、`STATIC_CONFIG` → `DESKTOP_CHECK` 或 `REAL_RUN`。真实文件操作任务用 `FLOW` 或 `REAL_BEHAVIOR` + `REAL_RUN` |
| `evidence_ref.sha256` 写占位值或短哈希 | 必须是真实 64 位小写十六进制（用 `shasum -a 256 <文件>` 计算）；拿不到就省略 `sha256` 字段 |
| `verifier` 写成 `null` | 没有验收人就**省略** `verifier` 键，不要写 `null`；此时该 claim 只能是 `PARTIAL`/`NOT_TESTED`/`FAILED` |
| `reconciliation` 结构不对 | 固定为 `{"planned": ["..."], "done": ["..."], "missing": ["..."], "residual_risk": "..."}`，前三个必须是字符串数组 |
| `route_history` 写了状态名或空切换 | `route_history` 元素的 `from`/`to` 只能是 route 值（`DIRECT`/`DISCOVERY`/`RESEARCH`/`CHANGE`/`RECOVERY`）；没有路径切换就写空数组 `[]`，不要写 `from == to` |
| `state_events` 断链或末条不匹配 | 首条 `from` 之后每条 `from` 等于上一条 `to`，最后一条 `to` 等于 `current_state`；迁移必须在 `docs/updef/WORKFLOW.md` §1.1 表内 |
| 记录级 `result_status` 与 claims 不一致 | 记录级必须等于 `aggregate(claims)`；`evidence_level` 等于 claims 中最低等级 |
| `NOT_APPLICABLE` 用在早期状态或 `BLOCKED` | 只允许 `COMPLETED`（须填 `not_applicable_reason`）或 `CANCELLED` |

## 4. 生成任务记录的流程

1. 从 `docs/updef/TASK_RECORD_TEMPLATE.md` 或 `examples/example_task_record.json` 复制结构，生成 `task_record.json`。
2. 运行校验并修正直到通过（或明确记录失败原因）：
   - 单条记录：`python3 updef/updef_check.py record schema/TASK_RECORD.schema.json updef/state_machine.json task_record.json`
   - 夹具自检：`python3 updef/updef_check.py record schema/TASK_RECORD.schema.json updef/state_machine.json updef/tests/*.json`（16 个 `invalid_*` 应 FAIL，2 个 `valid_*` 应 PASS）
3. 文档审计（docs 门）仅用于 UPDEF 自身文档集审计，依赖本地绝对路径链接与内部 `release_v0.4` 计数口径；本公开仓库使用相对链接，docs 门不适用，也不宣称通过该门。
4. 没有独立验收人时，记录停在 `VERIFYING` + `PARTIAL`（或 `NOT_TESTED`），并在备注/下一步写明待独立验收。

## 5. 安全与边界（本仓库当前状态）

- OS 安全门历史结论：`current_state=BLOCKED`、`result_status=FAILED`、`evidence_level=REAL_RUN`；真实项目访问保持 `BLOCKED`；不得据此推断可运行真实测试。
- 未获得新授权前：不启动真实运行或模型请求，不启动 OpenCode 全局服务，不使用 `--auto`，不放宽目录/网络权限，不改安全配置。
- 文档、契约、模拟类工作可直接进行，但结论只能是 `DESKTOP_CHECK` 或 `SIMULATION` + `PARTIAL`。

## 6. 各 Agent 的加载方式

- 通用：把本 `AGENTS.md` 放在仓库/项目根目录，Agent 启动时读取本文件；规范文档按需读取 `docs/updef/`。
- WorkBuddy：读取本 `AGENTS.md` 与项目文档；技能适配示例见 `.workbuddy/skills/updef/SKILL.md`。
- CodeBuddy / WorkBuddy CLI：读取本 `AGENTS.md` 与项目文档；主 Agent 适配示例见 `.codebuddy/agents/updef.md`。
- OpenCode / ZCode 等其他平台：读取本 `AGENTS.md` 与项目文档，直接按 `docs/updef/WORKFLOW.md` 执行；可按各自规则把 `.codebuddy/agents/updef.md` 或 `.workbuddy/skills/updef/SKILL.md` 改写为对应格式。
