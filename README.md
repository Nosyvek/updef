# UPDEF — Universal Project Discovery & Execution Framework

**版本：v0.4.6-rc3（候选实现 / pre-release）** · 契约：`TASK_RECORD` schema v2.2

> **状态声明（请先阅读）**
> 本仓库是 UPDEF 的**候选实现公开快照**：已完成隔离验证（`DESKTOP_CHECK` + `SIMULATION`）**但待独立复核**；记录级 `result_status=PARTIAL`；独立验收未完成；G2–G7 保持 `BLOCKED`。本仓库**不是**独立验收结论，**不构成**生产可用保证，也不对真实运行、真实授权生命周期或 OS 安全边界作任何承诺。

UPDEF 是一套平台无关的任务处理规范与任务记录校验工具：把模糊需求或明确任务，通过 `route`（`DIRECT` / `DISCOVERY` / `RESEARCH` / `CHANGE` / `RECOVERY`）和 `current_state`（15 状态）组织成可追溯、可验收的任务记录，并区分结论状态（`result_status`）与证据等级（`evidence_level`）。

## 快速开始

环境要求：Python 3.9+（实测 3.9.6 / 3.13.12）+ `jsonschema`（>= 4，实测 4.25.1 / 4.26.0）；未声明完整兼容矩阵。

```bash
export PYTHONDONTWRITEBYTECODE=1

# 1) 正例自检：预期 3 行 PASS，退出码 0
python3 updef/updef_check.py record schema/TASK_RECORD.schema.json updef/state_machine.json \
  examples/example_task_record.json updef/tests/valid_*.json

# 2) 负例自检：预期 1 行 FAIL（no-op route change CHANGE -> CHANGE），退出码 1
python3 updef/updef_check.py record schema/TASK_RECORD.schema.json updef/state_machine.json \
  updef/tests/invalid_route_history.json

# 3) 显式跨记录夹具：预期 8 个 case PASS，退出码 0
python3 updef/updef_check.py record-cross schema/TASK_RECORD.schema.json updef/state_machine.json \
  updef/tests_cross/cases.json
```

说明：
- `record` 是**单记录校验**；一次传入多个文件也不会触发 `SINGLE_USE` 跨记录规则。
- `updef_check.py docs …` 是维护者本地文档审计门，依赖本地绝对路径链接与内部 `release_v0.4` 计数口径，**不适用于本公开仓库**，本仓库不宣称通过 docs 门。
- `selftest` / `sim` / `mutations.py` / `regress.py` 依赖完整内部布局，未包含在本公开版中。

## 目录结构

```text
.
├── LICENSE                        # MIT
├── AGENTS.md                      # Agent 协作约定与硬规则（通用版）
├── docs/updef/                    # 规范文档（WORKFLOW / 模板 / 测试 / 决策 / 模块 / 教程 / 变更记录）
├── schema/TASK_RECORD.schema.json # 任务记录 JSON Schema v2.2
├── examples/example_task_record.json
├── updef/                         # 参考校验器 V0.4.6、状态机与契约夹具
│   ├── updef_check.py
│   ├── state_machine.json
│   ├── tests/                     # 16 invalid_* 应 FAIL + 2 valid_* 应 PASS + manifest.json
│   ├── tests_cross/               # 12 个跨记录夹具 + cases.json + manifest.json
│   └── docs_cases/
├── .workbuddy/skills/updef/SKILL.md   # WorkBuddy 技能适配示例（可选）
└── .codebuddy/agents/updef.md         # CodeBuddy 主 Agent 适配示例（可选）
```

## 文档入口

- [使用教程](docs/updef/USAGE_TUTORIAL.md)
- [运行指南](docs/updef/RUN_GUIDE.md)
- [工作流与状态机](docs/updef/WORKFLOW.md)
- [任务记录模板](docs/updef/TASK_RECORD_TEMPLATE.md)
- [测试协议](docs/updef/TESTING.md)
- [决策规则](docs/updef/DECISION_RULES.md)
- [核心模块](docs/updef/MODULES.md)
- [通用系统指令](docs/updef/MASTER_PROMPT.md)
- [变更记录](docs/updef/CHANGELOG.md)

## 硬规则摘要

- 无独立验收人不得写 `VERIFIED`（自检最高 `PARTIAL` / `NOT_TESTED`）。
- `COMPLETED` 只能搭配 `VERIFIED` 或 `NOT_APPLICABLE`（后者须 `not_applicable_reason`）。
- `claim_scope × evidence_level` 仅允许：`REAL_BEHAVIOR → REAL_RUN`；`FLOW` / `RECORD_CONTRACT → SIMULATION` 或 `REAL_RUN`；`STATIC_DOC` / `STATIC_CONFIG → DESKTOP_CHECK` 或 `REAL_RUN`。
- `evidence_ref.sha256` 必须是真实 64 位小写十六进制；拿不到就省略 `sha256` 字段。
- 不改写历史事件、不删除失败证据、不写非枚举拼接状态词、不把未真实运行的写成 `REAL_RUN`。

完整规则见 [AGENTS.md](AGENTS.md) 与 [docs/updef/WORKFLOW.md](docs/updef/WORKFLOW.md)。

## 已知限制

- 独立复核 / 独立验收尚未完成；G2–G7 门保持 `BLOCKED`。
- 未验证真实 Agent 工具行为、OS 安全边界与真实授权生命周期；不要在未做额外隔离与授权的情况下直接用于高风险操作。
- 示例记录中的 `evidence_ref.path` 为原工作区相对路径占位，不指向本仓库文件，仅作填写范本。
- 公开仓库使用相对链接，`updef_check.py docs` 文档审计门不适用，本仓库不宣称通过该门。

## 许可证与第三方说明

- 本项目采用 MIT 许可证，见根目录 [LICENSE](LICENSE) 文件。
- 第三方名称（WorkBuddy、CodeBuddy、ZCode、OpenCode 等）仅用于说明兼容对象，不代表任何官方合作、认可或背书；本项目与上述平台无隶属关系。
