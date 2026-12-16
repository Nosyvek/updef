# Universal Project Discovery & Execution Framework

**版本：V0.4**  
**定位：可复用的 Agent 工作系统（文档运行包）**

## 项目介绍

Universal Project Discovery & Execution Framework（UPDEF）是一套可复制到不同 Agent 平台的工作协议与模块化工作流。它帮助 Agent 将用户的模糊想法或明确任务，转化为有证据、可执行、可验证的结果，并根据任务规模选择短路径或完整路径。

它不以“更长的提示词”作为目标，而是把以下能力组织成一个受控闭环：

```text
理解真实目标 → 评估复杂度与风险 → 澄清或研究 → 方案与计划
→ 按权限执行 → 独立验证 → 交付、记录与必要时恢复
```

## 核心目标

- 区分用户真正要解决的问题和用户提出的解决方案。
- 根据目标不确定性、任务复杂度、风险、证据缺口和资源限制动态选择 `DIRECT`、`DISCOVERY`、`RESEARCH`、`CHANGE` 或 `RECOVERY` 路径。
- 只提出会改变目标、方案、风险、成功标准或权限判断的问题。
- 让关键结论有可追溯证据，并区分事实、假设、推断和未知。
- 让高风险或有外部副作用的操作在适当授权后执行。
- 通过与任务复杂度和风险匹配的验收，证明结果确实完成。
- 在不同 Agent 平台中保持核心行为一致，同时适配各平台工具和权限。
- 让阶段产物可按需生成、更新、回退并在完成后归档，避免低风险任务被完整流程阻塞。

## 适用范围

适用于：

- 模糊需求澄清与项目发现；
- 产品、业务、研究和数据类任务；
- 软件和自动化项目规划；
- 多步骤资料处理与迁移；
- 需要研究、决策、执行和验收闭环的任务；
- 低风险、边界明确的直接整理任务。

不把 V0.4 视为医疗、法律、金融或其他高责任领域的独立专业授权。此类任务需要额外的领域审查、平台权限和责任边界。

## 文档入口

- [USAGE_TUTORIAL.md](./USAGE_TUTORIAL.md)：从第一次接入到 DIRECT、DISCOVERY、RESEARCH、CHANGE 和 RECOVERY 的实际使用教程。
- [RUN_GUIDE.md](./RUN_GUIDE.md)：V0.4 运行入口、路径选择、安全启用门和终态交付要求。
- [TASK_RECORD_TEMPLATE.md](./TASK_RECORD_TEMPLATE.md)：复杂任务的路径、状态、阶段产物、证据、授权、执行和验收记录模板。
- [MASTER_PROMPT.md](./MASTER_PROMPT.md)：Agent 的通用系统级工作指令。
- [WORKFLOW.md](./WORKFLOW.md)：任务生命周期、状态转换、终态记录和异常恢复。
- [MODULES.md](./MODULES.md)：六个核心模块及协作规则。
- [DECISION_RULES.md](./DECISION_RULES.md)：路径分流、复杂度升级、风险、提问、研究、授权、执行和停止规则。
- [TESTING.md](./TESTING.md)：六个标准案例、评分和 A/B 测试规范。
- [CHANGELOG.md](./CHANGELOG.md)：版本变更、设计决策与已知限制。

## 基本使用方法

1. 第一次使用先阅读 [USAGE_TUTORIAL.md](./USAGE_TUTORIAL.md) 的“五步快速分流”和“四个标签”，再阅读 [RUN_GUIDE.md](./RUN_GUIDE.md) 确认平台入口和当前安全边界。
2. 将 `MASTER_PROMPT.md` 作为目标 Agent 的系统提示词或等价的全局指令；无法保证系统级加载的平台须明确标成普通上下文模拟。
3. 按平台能力提供工具并明确权限边界；工具权限规则不等同于 OS 文件系统隔离。
4. 对多步骤、研究、授权、执行或恢复任务复制 `TASK_RECORD_TEMPLATE.md`，保留状态事件、证据、授权、部分成功对账与验收记录。
5. 在项目内允许、项目外拒绝的 OS 边界通过独立验证前，不让测试 Agent 接触真实项目文件或生产数据。
6. 使用 [TESTING.md](./TESTING.md) 的案例进行基线和实验组对照；区分真实运行、模拟演练和桌面检查。

## 四类上下文

必须区分并分别管理：

- **任务上下文**：当前任务的目标、约束、假设、未知项、计划、执行和验收状态。
- **项目知识**：某个项目长期有效的领域资料、数据字典、架构说明和操作约定。
- **用户偏好**：用户明确表达并允许长期使用的表达、输出或协作偏好。
- **历史决策**：过去已作出的选择、依据、时间和适用范围；历史决策不是当前授权。

## 设计原则

1. 以用户真实目标为中心，不机械服从字面方案。
2. 简单任务简单处理，复杂任务深入分析。
3. 重要判断以可追溯证据为基础。
4. 允许未知存在，不用猜测冒充事实。
5. 关键决策、约束变化、权限和验收结果可追溯。
6. 安全限制和平台权限优先于一般用户指令。
7. 授权由风险和外部副作用触发，不让所有任务都经过审批。
8. 验收深度与任务复杂度和风险匹配。
9. 工具失败必须有限重试，并检查超时、幂等性和部分成功。
10. 只做当前决策所需的工作，避免循环提问、无限研究和过度设计。

## 版本说明

V0.4 在 V0.3 基础上完成文档一致性收口：claim 级证据与聚合、独立验收判据、授权生命周期（`authorization.use_mode`/过期/消费/风险变化失效）、`NOT_APPLICABLE` 适用范围收紧、路径切换强制写入 `route_history`、以及状态/结果/证据字段混写清理。本轮不改变任何安全结论：OS 安全门仍为 `current_state=BLOCKED, result_status=FAILED, evidence_level=REAL_RUN`，真实项目访问仍为 `BLOCKED`。

V0.3 是一个轻量文档运行包：在 V0.2 的运行指南和任务记录基础上增加最小路径分流、按复杂度升级、可更新阶段产物、结果分级和归档约定。它仍不包含通用编排器、数据库、插件系统或平台适配实现；记录和状态转换不是机器强制机制。

当前可用于低风险需求发现、澄清、研究规划、方案比较、文本整理和人工复核的任务；中高风险执行仍须满足独立授权和安全启用门。OS 边界仍未完成：上一轮发现未列名项目外 sibling 可读写；本轮锁定默认拒绝 profile 在临时项目内直接 read/write、校正后的外部新文件拒绝、`..`/symlink/sibling 路径矩阵、M1 子进程组合、带 pipefail 的 M2/M3/M4 矩阵和显式 bash `source` 等已测路径取得局部证据，独立 runtime 诊断 profile 又在其已测范围内验证了 Perl 项目内/外读写、Bash 环境变量和项目内 `TMPDIR`、项目 cwd、外部 cwd、loopback bind/connect 和保留地址 connect 的拒绝向量；直接 shebang 仍在 `execvp` 阶段被拒，Python 运行时依赖仍未完成。新修正的标准文件描述符探针确认外部 stdin/stdout 可绕过路径规则并修改项目内/外文件，安全门为 `current_state=BLOCKED, result_status=FAILED`；清洗 stdin/stdout/stderr 和关闭额外 FD 的契约已接入临时 C1/C2 harness，伪 OpenCode dry-run 和外部 FD 3 对抗复测均确认清洗生效；harness 还会拒绝未锁定或未审阅的 `deny default` profile。在当前路径绑定、满足安全门要求的隔离入口下，真实 OpenCode 尚未启动；历史 C6 真实 A/B 运行不包含在本轮安全入口结论内，Agent 工具行为仍未验证。OpenCode 路径解析已在独立 XDG 环境下验证，但锁定 profile 不允许真实安装路径执行，临时副本在精确 ICU 规则下进入 standalone readiness 后因内部 `port 0` 失败，固定 `localhost:18765` bind 规则虽可解析，显式固定端口服务仍启动失败，动态 `localhost:0` 规则被 parser 拒绝，详见 `PROJECT_BOUNDARY_VALIDATION_REPORT.md` 与 `PROJECT_BOUNDARY_VALIDATION_REPORT_V2.md`。真实项目文件受控读写继续阻塞；路径绑定 OpenCode 副本的 `debug paths` 已通过，这是当前唯一已证实的最小无模型入口，只验证路径解析和进程启动。`debug agents --standalone` 会隐式启动动态端口 server，`run --standalone` 会创建 session 并发送消息；前者在 readiness 前失败，后者尚未在安全入口运行。当前 CLI 与已知 Seatbelt 网络规则组合不兼容；C1/C2 完整真实 A/B、多文件恢复冲突、运行中断和人工授权生命周期仍未完成。
