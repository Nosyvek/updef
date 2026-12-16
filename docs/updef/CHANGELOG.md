# Changelog

## V0.4 — 文档一致性收口与授权生命周期

### 变更

- V0.4.6 校验器与契约加固（2026-12-16，候选补丁，隔离副本验证）：`updef_check.py` 升级至 V0.4.6——状态机规范内容与 `evidence_order` 顺序强校验、`record` 入口校验状态机、畸形输入类型守卫与 `SchemaError` 处理（不再 traceback）、`SINGLE_USE` 跨记录重放规则补全（同 attempt 重复、更晚 attempt 引用、缺省 `use_mode`、`attempt` 类型）、selftest 夹具精确错误集合断言（缺失与额外错误均判失败；普通夹具逐文件隔离执行，不与跨记录上下文混跑）与 8 组跨记录用例（拒绝未声明错误）、`sim` 改为只读校验（`simulate.py --out <dir>` 生成分离，不再改写 `sim/`；`sim` 自身及其子目录均拒绝作为 `--out`，selftest 5 含 4 项拒绝探针）。RC1 收口：`record` 改为单记录独立校验（多文件也不再隐式触发跨记录规则），新增 `record-cross <schema> <sm> <cases.json>` 显式按用例组执行跨记录校验（校验 fail 标志、声明原因齐全且无未声明错误）；新增 `updef/tests/manifest.json`、`updef/tests_cross/manifest.json` 逐夹具元数据（类别/预期退出码/必须·允许·禁止错误/是否允许跨记录分组）与 `updef/docs_cases/cases.json` 用例清单；selftest 4/5 重构为清单驱动（fixture 增删改名或替换原因均失败；malformed JSON 计 setup failure；`--out` 增加 symlink/已存在目录/合法临时目录探针）；新增 `updef/mutations.py`（A2 S00–S56 + schema/selftest 配置/sim 篡改与伪造探针，共 81 项）与 `updef/sim_consistency.py`（simulate 与 checker 聚合/合法矩阵/证据顺序/授权字段一致性，并修复 simulate.aggregate 对非对象 claim 的崩溃）。schema v2.2 补 `REPLANNING` 合法结果分支与 `REQUIRED` 授权最小字段（`request_id`/`basis`/`scope`；`NOT_REQUESTED` 至少 `basis`）。文档漂移修正：`TESTING.md`/`README.md` 的 `authorization_use` 统一为 `authorization.use_mode`，`WORKFLOW.md` §3.2/§6 补跨记录规则与 `actor`/`auth_ref`，`TASK_RECORD_TEMPLATE.md` 补 `run_id`/`attempt`/`acceptance_criteria`、嵌套 `authorization.expires_at`/`consumed_at`、路径历史与状态事件表补 `actor`/`auth_ref`/`evidence_ref` 列。仅运行隔离静态/契约/模拟检查，G2–G7 仍 BLOCKED，结论保持 PARTIAL。RC1 P1–P7 修复：`cmd_sim` 在成功/失败/异常路径均执行整树（目录/文件/symlink）后置完整性快照，快照变化覆盖退出码为 1；`record-cross` 与 selftest 4 共用 `_load_cross_cases`，输入路径必须位于 `cases.json` 目录内并拒绝绝对路径、`..` 与 symlink；simulation 记录/日志/报告统一逐字节比较（差异区分 JSON 语义是否相同）；`tests_cross/manifest.json` 移除预期字段（`cases.json` 为唯一预期源），`tests/manifest.json` 的 `expected_rc`/`must_errors`/`allowed_errors` 等字段全部参与断言；跨记录 `reasons` 改为精确完整错误集合，`first=` 归一化为 basename；`mutations.py` 扩至 107 项。RC3 残余边界加固：`docs` 递归扫描全部 `*.md`；§A 禁用词与 §B 链接改为代码感知（剔除围栏代码块与行内代码 span、还原反斜杠转义、支持嵌套标签与引用式链接定义/未解析引用报告，链接数 = 内联链接 + 引用定义）；新增 `docs_cases/expected_docs.json`，对登记的 `release_v0.4` 强制 12 份 Markdown / 44 个本地链接（不符即 FAIL）；§D 复核行抑制收紧为违规表行 `| V-<n> |` 或规范运算符紧邻终态状态名；`check_record` 交叉校验 `claim_scope_evidence`；selftest 4 跨记录夹具集合改为递归相对路径比对；selftest 3 扩至 35 项，`mutations.py` 扩至 126 项（E01–E19）。

- V0.4.5 文档检查器加固（2026-12-16）：精确识别 WORKFLOW §1.1 标题与 §2 边界；Markdown 链接扫描跳过围栏代码和图片、解析标题；禁用词检查覆盖空格变体；校验状态机固定结构与枚举；selftest 新增 11 个隔离文档/状态机变异用例。项目 regress 副本缺少 handoff 资产时改为明确 setup 错误。仅运行静态文档与隔离模拟检查，G2–G7 仍 BLOCKED，结论保持 PARTIAL。

- V0.4.4 确定性收口（2026-12-15）：参考校验器升级至 V0.4.4；补强时区感知 date-time、授权消费时间、空 claims/混合 `NOT_APPLICABLE` 聚合、完成态到达事件记录、畸形输入 rc=2 和精确 fixture 集合门；新增 16 个非法夹具与 2 个合法夹具。本轮只运行文档、契约和模拟检查，G2–G7 仍 BLOCKED，记录级结论保持 PARTIAL。

- 记录契约补强（2026-12-15）：schema 升至 v2.2，新增 `executor`、`authorization_consumed`、状态事件 `evidence_ref` 和路径事件 `auth_ref` 的强制结构；参考校验器升至 V0.4.3；仅补强虚构夹具与隔离模拟记录，安全门结论不变。

- 统一字段口径：清理 `FAIL` 与 `BLOCKED` 混写、模拟专用非枚举标记，改为显式字段组合；`NOT_APPLICABLE` 仅允许用于 `COMPLETED`（须填 `not_applicable_reason`）或 `CANCELLED`。
- `WORKFLOW.md`：新增 §3.1.1（claim 级证据、聚合规则、独立验收判据）与 §3.2（授权生命周期：`authorization_use`、过期、消费、执行前失效校验）；补充风险变化使旧 `APPROVED` 失效、`DENIED` 后重新申请、`ask` 映射、`route_history` 强制追加条款；新增 §1.1 状态迁移表（与 `state_machine.json` 对齐）、§8 违规模式反例目录（V-01–V-14）、§9 V0.3→V0.4 迁移指南。
- `TASK_RECORD_TEMPLATE.md`：修正 `route_history` 交叉引用（第 5 节）；新增 `not_applicable_reason`、`authorization_use`、`expires_at`、`authorization_consumed`、`consumed_at`；`verifier` 禁止 `self-check` 或工具充当，`self-check` 时不得为 `VERIFIED`。
- `TESTING.md`：记录结构新增「路径历史」「部分成功对账」「回滚与重新验收」三块，权限表新增 `authorization_use`/`authorization_consumed` 列；版本升至 `protocol_version=0.4`、`testing_spec_version=0.2`。
- `DECISION_RULES.md`：路径切换必须追加到 `route_history`，删除允许只写状态事件的替代写法。
- `USAGE_TUTORIAL.md`：示例交付不再由 Agent 自述 `VERIFIED`；短路径示例改为占位值并补 `verifier`/`verification_time`/`证据位置`；统一 Agent 工具测试口径为 `NOT_TESTED`。
- `RUN_GUIDE.md`：状态矩阵移除枚举值内限定语、补充 `VERIFIED` 注释；日期更新至 2026-12-15。
- `UPDEF_CLOSURE_REPORT_2026-12-15.md`、`PROJECT_BOUNDARY_VALIDATION_REPORT_V2.md`：拆分阶段四拼接状态 token，替换模拟专用标记与混写 token；补链接计数口径说明。
- 安全结论不变：OS 安全门仍为 `current_state=BLOCKED, result_status=FAILED, evidence_level=REAL_RUN`；真实项目访问仍 `BLOCKED`；C1/C2 未完成；C6 仍为历史有限真实运行。
- 直接对接同步（2026-12-15）：`MODULES.md` 升至 V0.4 并补 V0.4 字段口径；`CONTROLLED_FILE_ACCESS_TEST_REPORT.md` 与 `REAL_TEST_ENVIRONMENT.md` 中 4 处 `FAIL` 与 `BLOCKED` 的斜杠拼接状态词改为显式 `current_state=BLOCKED`、`result_status=FAILED`，结论不变。

## V0.3 — 路径分流与阶段产物

### 新增

- 新增 `USAGE_TUTORIAL.md`，提供从第一次接入到五条路径、任务记录、研究、授权、验收和恢复的可复制使用教程，并用 C1～C6 场景解释真实用法。
- 教程明确区分真实运行、模拟演练和桌面检查，不改变当前 OS 边界 `current_state=BLOCKED, result_status=FAILED`、真实项目访问阻塞和 OpenCode readiness 限制。
- 统一 `route`、`current_state`、`result_status` 和 `evidence_level` 的兼容规则；补充短路径最小记录、授权生命周期字段和 `route_history`。
- 文档一致性收口：扩展状态兼容矩阵，禁止拒绝/过期/撤销授权被 `NOT_REQUIRED` 绕过；补齐测试记录状态与授权字段，修正 C6 教程示例和 OpenCode/OS 安全结论的范围表述。
- 将任务路由抽象为 `DIRECT`、`DISCOVERY`、`RESEARCH`、`CHANGE`、`RECOVERY` 五条最小路径，并与生命周期状态分开记录。
- 增加按复杂度选择快速路径或完整路径的规则：低复杂度保留任务卡和验收，中复杂度补充必要的探索/研究/方案产物，高复杂度保留可审阅的提案、需求、方案、任务和验证记录。
- 增加探索/对齐摘要、可更新的阶段产物、结果判定和完成后归档字段，支持在执行中合理回退、迭代和收敛。
- 同步更新主提示词、工作流、模块、运行指南和任务记录模板，要求阶段进入条件、输出和完成/离开条件可追踪。
- 保留现有 OS 边界、真实测试和凭据安全限制；本次文档迭代没有把未完成的安全验证升级为通过。

### 设计取舍

- 吸收多入口、明确产物、结果分级、探索/提案/需求/任务/验证的通用机制，但不把 UPDEF 限定为软件开发流程，也不强制低风险任务生成完整文档。
- 按规模选择快速或完整路径，并保留独立验收、风险触发授权和恢复路径；不默认启用额外角色、多个 Agent 或外部副作用。
- BMAD-METHOD 的研究仅支持规模自适应、上下文传递和独立验证等有限结论；未获取的具体模板、代码和流程不作为 UPDEF 事实。

## V0.2 — 文档运行包

### 新增

- 新增 `RUN_GUIDE.md`，统一描述任务启动、路径选择、状态更新、终态交付和安全启用门。
- 新增 `TASK_RECORD_TEMPLATE.md`，提供任务卡、事实/假设/未知、证据、决策、授权、执行事件、部分成功对账和验收字段。
- 将 `MASTER_PROMPT.md` 和 `WORKFLOW.md` 连接到运行记录契约，明确 `AWAITING_AUTH`、`BLOCKED`、`REPLANNING`、`ROLLBACK`、`COMPLETED` 和 `CANCELLED` 的最小交付内容。
- 更新 `README.md`，将 V0.2 入口和当前可用范围公开化。

### 边界与验证状态

- V0.2 仍是文档运行包，不是通用运行时、数据库、编排器、插件系统或 OS 安全沙箱。
- OpenCode CLI 自定义 Agent prompt 是当前已有行为级验证的具体入口；本地 API `system` 字段和目录隔离不作为已验证入口。
- 低风险需求发现、规划和文本整理可以使用；真实项目文件受控读写仍需通过项目内允许、项目外拒绝的 OS 边界验证后才可启用。
- C6 有小样本真实 A/B 结果；C1/C2 尚无完整可比真实 A/B 样本，见 `REAL_TEST_SUMMARY_C1_C2.md`。
- 临时测试项目 OS 边界直测发现，`allow default` profile 允许未列名 sibling 路径读写；默认拒绝 V2 profile 在已测的直接、路径、子进程、管道、命令替换、后台、Bash source、Perl、环境、TMPDIR、cwd 和网络向量上取得局部证据；这些局部结果不等于整体 OS 安全门通过。随后修正标准文件描述符探针，发现外部文件继承为 sandbox 进程 stdin 时可把外部 token 写入项目内，继承为 stdout 时可修改外部文件；两个动作均返回 0。该结果确认 profile 路径规则不能单独防止继承 stdio 绕过，必须在启动 sandbox 前清洗 stdin/stdout/stderr 和额外文件描述符。独立临时 launcher 使用显式环境、`DEVNULL`、受控管道和 `close_fds=True` 后已重新阻断关键读写向量；将外部 sentinel 作为 FD 3 传入 launcher 后，sandbox 子进程也确认 FD3 已关闭。该修复已接入临时 C1/C2 Agent 启动链的 `stage_command`，并增加 `deny default`、禁止 `allow default`、审阅 `process-exec` 和 SHA-256 锁定守门；实际 OpenCode 仍会在没有合格 profile 时安全阻塞，完整项目边界门仍为 `current_state=BLOCKED, result_status=FAILED`。直接 shebang 仍在 `execvp` 阶段被拒，Python 运行时依赖尚未完成。OpenCode 路径解析已在独立 XDG 环境下验证，但锁定 profile 执行被拒；临时副本增加精确 ICU 规则后进入 standalone readiness，随后因内部 `port 0` 启动失败；固定 `(allow network-bind (local tcp "localhost:18765"))` 规则可解析，但显式固定端口复测仍失败且错误未单独区分端口占用与 sandbox 拒绝，动态 `localhost:0` 规则被 parser 拒绝。真实项目访问仍为 BLOCKED。路径绑定 OpenCode 副本的 `debug paths` 已通过，这是当前唯一已证实的最小无模型入口；`debug agents --standalone` 会启动动态端口 server，`run --standalone` 会进入 session/message 流程，前者在 readiness 前失败，后者没有在安全入口运行。当前 CLI 与已知 Seatbelt 网络规则组合不兼容，不能用宽泛网络权限绕过。详见 `PROJECT_BOUNDARY_VALIDATION_REPORT.md` 与 `PROJECT_BOUNDARY_VALIDATION_REPORT_V2.md`。

## V0.1 — 首个文档交付版本

### 新增

- 定义 Universal Project Discovery & Execution Framework 的产品定位：可复用的 Agent 工作系统。
- 建立从目标理解、动态分流、澄清/研究、方案/计划、受控执行、独立验收到交付/恢复的工作闭环。
- 提供可独立复制使用的 `MASTER_PROMPT.md`。
- 定义六个核心模块及横向共享上下文、平台适配能力。
- 定义任务状态：`RECEIVED`、`UNDERSTANDING`、`TRIAGED`、`CLARIFYING`、`RESEARCHING`、`PLANNING`、`AWAITING_AUTH`、`DIRECT_EXECUTION`、`EXECUTING`、`VERIFYING`、`COMPLETED`、`REPLANNING`、`ROLLBACK`、`BLOCKED`、`CANCELLED`。
- 定义基于目标不确定性、复杂度、风险/可逆性、证据缺口、资源限制和用户意图的动态路径选择。
- 将授权触发条件绑定到风险和外部副作用，不要求所有任务都审批。
- 将验收深度绑定到任务复杂度和风险。
- 加入工具失败的有限重试、超时、幂等性、部分成功检查和恢复规则。
- 明确区分任务上下文、项目知识、用户偏好和历史决策。
- 固化六个标准测试案例、100 分评分体系、用户模拟规则、一票否决机制和 A/B 对照方法。

### 设计决策

- 真实目标优先于用户未经验证的解决方案假设。
- 简单、低风险、无副作用任务允许直接执行；复杂任务才进入更深流程。
- 每个提问和研究动作必须服务于当前决策，避免无限提问和无限研究。
- 建议、计划、授权请求和实际执行必须分开记录。
- 工具成功不等于任务完成，所有重要结果都需要适当独立验收。
- 用户最新明确约束、安全限制、平台权限和可验证证据优先于默认假设或旧计划。
- 专业知识和平台细节放入模块或外部上下文，主提示词只保留通用行为规则。

### 已知限制

- C4 充电站案例仍需冻结城市、场址、预算构成、回收期和官方资料快照。
- C5 知识库迁移案例仍需冻结源系统、目标系统、脱敏样本、权限角色、备份能力和迁移权限。
- 真实用户、长周期运行、多 Agent 协作、多用户权限冲突、跨平台一致性和统一成本阈值尚未充分验证。
- 研究充分性、方案复杂度和评价者一致性需要实际测试数据校准。

### 下一步

使用 `TESTING.md` 对普通 Agent 与实验 Agent 进行受控 A/B 测试，保留完整对话、证据、授权、执行和验收记录；依据可复核失败模式迭代主提示词、模块和决策规则。
