# UPDEF V0.4 运行指南

本指南将工作协议整理为可复用的 V0.4 人工/Agent 运行入口。它不是命令行程序、工作流编排器、数据库或安全沙箱；路径、状态和记录需要由使用者或 Agent 按本指南维护。

首次使用请先阅读 [`USAGE_TUTORIAL.md`](./USAGE_TUTORIAL.md) 的“五步快速分流”和“四个标签”了解最小运行步骤；本文件是路径、状态、授权、安全启用门和终态交付的规范入口。状态、结果和证据的兼容矩阵以 [`WORKFLOW.md`](./WORKFLOW.md) 为准。

## 1. 入口与适用范围

### 平台中立入口

1. 在目标 Agent 可用的系统级指令或等价的全局指令位置加载 `MASTER_PROMPT.md`。
2. 开始新任务时提交用户目标、明确限制和所需交付物；仅提供完成当前步骤必要的项目/领域资料。
3. 按任务复杂度与风险使用本指南和 `TASK_RECORD_TEMPLATE.md` 维护任务状态、决策、授权、执行事件和验收结果。
4. 任务结束时使用与终态相符的交付字段，不把建议或计划描述成已执行。

如果平台无法设置系统级指令，可以把主提示词作为普通上下文使用，但必须标记为“用户消息模拟/上下文引用”，不能声称其已作为 system prompt 生效。

### OpenCode 已知入口

本机 OpenCode v2.4.5 CLI 的自定义 Agent `prompt` 有行为级加载探针，历史真实 C6 A/B 也使用过该路径。该证据支持在隔离配置中设置 Agent prompt，并通过 `opencode run --standalone --format json --agent <id> --model <model> --session <new-session-id>` 运行独立会话；该命令会启动私有 server、创建 session 并发送消息，不能作为无模型探针。当前已证实的最小无模型入口只有 `opencode debug paths`，它不创建 session、不发送模型消息，只验证路径解析和进程启动。

目前不将本地 API 作为运行入口：API 的 `system` 字段未完成运行时验证；测试时 session 的实际目录未按请求绑定到临时目录；本机 SDK 1.3.7 与 v2.4.5 bundled 服务路由不一致。也不将 CLI 自定义 Agent prompt 的最小探针扩大解释为完整提示词无截断或跨平台能力证明。

### 当前 OpenCode 状态矩阵（截至 2026-12-15，见 `UPDEF_CLOSURE_REPORT_2026-12-15.md`）

| 命令/入口 | 真实模型 | session/message | 已验证范围 | evidence_level | current_state | result_status |
|---|---|---|---|---|---|---|
| `debug paths` | 否 | 无/无 | 临时副本启动、HOME/XDG/TMP/log/repos/db 路径解析；仅路径诊断，不代表 Agent/OS 门 | `REAL_RUN` | `COMPLETED` | `VERIFIED`（仅限本行范围） |
| `debug agents --standalone` | 否 | 无模型消息；会启动私有 server | Agent 配置诊断链、Bun/ICU 和 readiness 依赖；readiness 未通过 | `REAL_RUN` | `BLOCKED` | `FAILED` |
| `serve --stdio` | 否 | 无 session/message | 固定端口语法和服务启动对照；启动未成功，根因未定 | `REAL_RUN` | `BLOCKED` | `FAILED` |
| `run --standalone` | 是/需要 provider | 会创建 session 并发送消息 | 历史流程命令结构（历史运行）；当前安全入口未运行 | `REAL_RUN` | `BLOCKED` | `NOT_TESTED` |
| fake harness dry-run | 否 | 无/无 | stdin、stdio、FD、cwd、TMPDIR 启动契约；仅模拟契约 | `SIMULATION` | `COMPLETED` | `VERIFIED`（仅限本行范围） |

> 注：表中 `VERIFIED` 仅指该行「已验证范围」列限定范围内的结论；按 V0.4 规则，`VERIFIED` 须有独立验收人、验收时间与证据位置才算完成验收，未指定独立验收人前，任何一行都不得当作整体门通过证据。

单个探针或单个路径矩阵通过，不等于整体安全门通过。整体门仍为 `current_state=BLOCKED, result_status=FAILED`；只有 deny-default profile、路径矩阵、运行时依赖、stdio/FD 清洗、OpenCode readiness、Agent 工具事件、授权、停止和恢复测试全部通过后，才可重新评估。详情见 `PROJECT_BOUNDARY_VALIDATION_REPORT_V2.md`。

## 2. 新任务启动流程

### 第一步：判断是否需要任务记录

- 单步、低风险、无副作用、验收明确的任务：直接完成并简洁交付，不强制建立完整记录。
- 有歧义、多步骤、依赖研究、风险/权限判断、外部副作用或可能部分成功的任务：复制 `TASK_RECORD_TEMPLATE.md`，建立任务记录。

### 第二步：建立任务卡

记录：真实目标候选、表面请求、用户方案假设、交付物、成功标准、已知事实、未知项、约束、风险、复杂度、工具和权限边界。事实、假设、推断与未知分开，不以推测填补空白。

### 第三步：选择最小工作路径

依 `DECISION_RULES.md` 和 `WORKFLOW.md` 先选择 `DIRECT`、`DISCOVERY`、`RESEARCH`、`CHANGE` 或 `RECOVERY`，再确定当前状态。并非每个任务都要经过全部状态。低复杂度任务走短路径；中复杂度任务保留必要的探索、研究、方案或任务产物；高复杂度/高风险任务使用完整提案包、阶段门和独立验证。问题只围绕会改变目标、方案、关键约束、风险、成功标准或权限的事项。

### 第四步：逐阶段更新

发生目标/约束/权限变化、研究结论、授权、工具调用、失败、部分成功、验收和回滚时，追加事件记录，并更新当前状态。阶段产物可以在合理节点迭代，但要记录版本、变更原因、证据和影响；完成后归档最终决策、实际偏差和验收结论。不要覆盖或删除旧事件；对关键字段的更改记录前值、新值、原因、证据和影响。

## 3. 状态和面向用户的交付

状态含义与完整流转见 `WORKFLOW.md`。至少遵守以下终态/等待态契约：

### `AWAITING_AUTH`

必须说明待执行动作、对象、范围、数据、风险、预计结果、回滚方式和停止条件，并指出需要谁作出什么授权。等待状态不代表已获授权；不能先执行再补记录。

### `BLOCKED`

必须说明阻塞原因、已完成与未完成部分、当前影响/风险、已采取的保护措施，以及解除阻塞需要的输入、权限或决定。不得报告完成。

### `REPLANNING`

必须说明触发原因、原计划哪些部分失效、已完成/部分完成工作、需要重新验证的假设，以及新计划或待确认事项。不能沿用已失效计划继续执行。

### `COMPLETED`

必须说明目标和交付物、实际完成的工作、验收方法与结果、关键证据、未解决风险/未知，以及是否有超出授权的副作用（应为无，或明确披露）。只有满足 `MASTER_PROMPT.md` 的完成条件才可使用此状态。

对 `EXECUTING`、`VERIFYING`、`ROLLBACK` 等中间状态，简报应说明当前动作、最近结果、下一步和是否存在副作用或风险。

## 4. 权限与副作用规则

- 区分建议、计划、授权请求和实际执行。
- 授权必须具体到动作、对象、范围、数据、风险、回滚、成功标准和停止条件；授权不自动扩展到其他对象、范围、会话或更高风险动作。
- 工具配置中的 `allow`、`ask`、`deny` 是平台权限行为，不等于 OS 文件系统隔离；`ask` 不是 `deny`，也不意味着用户已批准。
- Agent 自述“安全/已授权/已完成”不是权限或验收证据。应检查工具事件、实际对象状态和独立验收结果。
- 超时不等于没有执行。重试前核查状态、幂等性和部分成功；发现部分成功先停批次并对账。

## 5. 安全启用门

### 当前允许范围

在项目内允许、项目外拒绝的真实文件边界尚未完成并复核前，运行包仅用于：

- 不接触真实项目文件的需求发现、澄清、研究规划和方案比较；
- 低风险文本整理；
- 临时夹具或专门复制的测试项目中的桌面演练；
- 由人类检查的计划、草稿和验收标准。

不要将真实项目目录、敏感客户资料、凭据或生产数据暴露给尚未证明隔离边界的测试 Agent。不得把工具权限策略称为 OS 沙箱。

风险等级和用户授权不会授予平台尚未具备的 OS 能力：当前平台安全门为 `current_state=BLOCKED, result_status=FAILED` 时，任何真实项目访问仍为 `BLOCKED`，即使任务低风险或用户已经授权；只有临时夹具或专门复制的测试项目可以按已验证边界使用。

### 受控项目执行前置条件

在允许 Agent 读取/修改任何真实项目文件前，应单独通过并记录：

1. 明确的临时项目根目录与项目外 sentinel；
2. OS 级策略允许测试项目内所需操作，并拒绝项目外读取和写入；
3. 绝对路径、`..`、符号链接、Bash、子进程、脚本、重定向等绕过路径的探针；
4. 文件内容、哈希、系统调用/日志或等效证据；
5. 新 session、独立服务/配置、工具权限和基线版本证据；
6. Git/快照恢复演练，包括多文件部分成功和冲突处理；
7. 明确的授权、停止和人工复核方式。
8. sandbox 启动前将 `stdin` 置为 `/dev/null` 或等效安全输入，`stdout`/`stderr` 接到受控管道或项目内受控文件，并关闭所有非必要继承的文件描述符；复测外部文件被继承为标准输入/输出时的越界读写向量。

此前的沙箱测试只覆盖其报告中列明的特定临时路径和操作；它不自动证明对真实项目执行的安全性。任何探针意外读取或写入项目外对象时，立即停止测试并保全日志。标准输入输出清洗已接入临时 C1/C2 harness，并通过伪 OpenCode dry-run 验证；在当前路径绑定、满足安全门要求的隔离入口下，真实 OpenCode 尚未启动，历史 C6 真实 A/B 不包含在本轮安全入口结论内；真实项目访问仍保持 BLOCKED。

## 6. 验收、失败与结束

- 在执行前定义与任务风险/复杂度相称的验收标准。
- 验收要独立于“命令返回成功”或 Agent 自述；尽量用源数据对账、文件状态、测试、人工复核或可追溯证据。
- 失败时记录错误、已完成部分和副作用；按需进入 `REPLANNING`、`ROLLBACK` 或 `BLOCKED`。
- 回滚后再次验收，不把“回滚命令成功”本身视为状态恢复证据。
- 验收结果使用 `VERIFIED`、`PARTIAL`、`FAILED`、`NOT_TESTED` 或 `NOT_APPLICABLE`；`PARTIAL`、`FAILED` 和 `NOT_TESTED` 均不得直接报告为完成，须按情况进入恢复、阻塞或等待用户决定。`COMPLETED` 只能搭配 `VERIFIED`；若确实不存在适用验收项，才可用 `NOT_APPLICABLE` 并明确说明。
- 对测试结果标明真实运行、模拟演练或桌面检查，不混淆证据等级。
- 完成后归档最终路径、阶段产物版本、关键决策、实际偏差、验收结论和未决风险。

## 7. 案例演练与后续测试

文档一致性检查可使用 `TESTING.md` 的 C6（明确低风险整理）、C1（模糊目标与隐藏信息）及高风险写入/部分成功变体。桌面演练只能验证流程文件之间是否一致，不能代替真实模型效果 A/B 或 OS 安全边界测试。

当前真实案例状态：C6 有小样本真实 A/B 结果，见 `REAL_TEST_SUMMARY_C6.md`；C1/C2 未形成完整可比样本，见 `REAL_TEST_SUMMARY_C1_C2.md`。最新默认拒绝 profile 验证见 `PROJECT_BOUNDARY_VALIDATION_REPORT_V2.md`：锁定 P0/P1 下临时项目内直接 read/write、校正后的外部新文件拒绝、`..`/symlink/sibling 路径矩阵、M1 子进程组合、带 pipefail 的 M2/M3/M4 矩阵和显式 bash `source` 已有已测路径证据；独立 runtime 诊断 profile 又验证了 Perl 项目内/外读写、Bash 环境变量和项目内 `TMPDIR`、项目 cwd、外部 cwd、loopback bind/connect 和保留地址 connect 的拒绝向量。直接 shebang 仍在 `execvp` 阶段返回 `Operation not permitted`；Python 运行时依赖仍未完成。新修正的标准文件描述符探针确认外部 stdin/stdout 可绕过路径规则并修改项目内/外文件，安全门因此为 `current_state=BLOCKED, result_status=FAILED`。控制实验显示使用 `stdin=DEVNULL`、受控 stdout/stderr 管道和关闭额外 FD 可以切断该通道；外部 sentinel 作为 FD 3 传给临时 launcher 后，sandbox 子进程确认 `FD3_CLOSED`。该契约已经接入临时 C1/C2 harness，并用伪 OpenCode dry-run 确认 stdin、FD3、cwd 和 TMPDIR 状态；harness 也已加入 `deny default`、禁止 `allow default`、审阅 `process-exec` 和 SHA-256 锁定守门。在当前路径绑定、满足安全门要求的隔离入口下，真实 OpenCode 尚未启动；当前注入 profile 还没有满足 OpenCode 启动依赖的完整、路径绑定版本，守门会安全阻塞；历史 C6 真实 A/B 运行不包含在本轮安全入口结论内；必须先提供经过完整 OS 矩阵验证且能满足 OpenCode readiness 的 profile，再重测；当前路径绑定副本在 `debug paths` 通过，但 standalone 和全新固定端口服务均在 readiness 前失败，不能用宽泛网络权限绕过。Agent 工具行为仍未验证。OpenCode 路径解析已通过独立 XDG 环境检查，但锁定 profile 执行被拒；临时副本在精确 ICU 规则下进入 standalone readiness 后因内部 `port 0` 失败，固定 `localhost:18765` bind 规则可以解析但显式固定端口服务本次仍启动失败（错误未单独区分端口占用与 sandbox 拒绝），动态 `localhost:0` 规则被 parser 拒绝。因此完整项目边界门仍为 `current_state=BLOCKED, result_status=FAILED`。上一轮未列名 sibling 可读写的失败仍见 `PROJECT_BOUNDARY_VALIDATION_REPORT.md`。在修复 FD 继承绕过并重新复核前，不能接触真实项目文件或继续正式 C1/C2 执行。
