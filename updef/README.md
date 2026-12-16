# UPDEF V0.4.6 参考校验器与契约夹具（公开版）

> 本目录是 UPDEF 公开预发布快照（`v0.4.6-rc3`）的一部分：参考校验器、状态机、单记录夹具与跨记录夹具。
> 证据等级：`DESKTOP_CHECK` + `SIMULATION`；不证明真实 Agent 工具行为或 OS 边界。独立验收未完成。

## 文件

| 文件 | 作用 |
|---|---|
| `updef_check.py` | 参考校验器（V0.4.6）：`record`（单记录）/ `record-cross`（显式跨记录）/ `docs`（维护者文档审计门）/ `sim`、`sim-generate`、`selftest`（维护者完整布局下使用，未随公开版发布） |
| `state_machine.json` | 机器可读契约：15 状态、允许迁移（含通用 `→BLOCKED`/`→CANCELLED`）、`current_state × result_status` 合法矩阵、`claim_scope × evidence_level` 映射 |
| `tests/*.json` + `tests/manifest.json` | 单记录契约夹具：16 个应 FAIL（`invalid_*`）+ 2 个应 PASS；manifest 逐夹具声明类别、预期退出码、必须/允许/禁止错误、是否允许跨记录分组（均为 false） |
| `tests_cross/*.json` + `cases.json` + `manifest.json` | 显式跨记录 `SINGLE_USE` 夹具：12 个记录文件、8 组用例（重放 / 同 attempt / 缺省 `use_mode` / `attempt` 类型 + 正例对照）；**`cases.json` 是唯一预期源**（fail 标志 + 精确完整错误串） |
| `docs_cases/cases.json` | selftest 3 文档/状态机变异用例清单（35 项）与 selftest 5 模拟 `--out` 探针清单（9 项） |
| `docs_cases/expected_docs.json` | docs 门期望计数（按目录名登记：`release_v0.4` 为 12 份 Markdown / 44 个本地链接） |
| `../schema/TASK_RECORD.schema.json` | 任务记录 JSON Schema v2.2 |
| `../examples/example_task_record.json` | 示例记录（`evidence_ref.path` 为原工作区相对路径占位，不指向本仓库文件，仅作填写范本） |

> 内部审计/变异脚本（`mutations.py`、`sim_consistency.py`、`regress.py`）、模拟产物目录 `sim/` 与内部报告未包含在本公开版中；需要完整布局时请基于内部 handoff 发行物另行获取。

## 命令语义（V0.4.6 RC1 + P1–P7 修复 + RC3 残余边界加固）

- `record [--explain] <schema> <state_machine> <record.json> [...]`：**单记录校验**。每个文件独立校验；无论一次传入多少文件，**都不触发**跨记录 `SINGLE_USE` 规则。退出码 0 全部通过、1 有 FAIL、2 setup/用法/读取错误。
- `record-cross <schema> <state_machine> <cases.json>`：**显式跨记录校验**。按 `cases.json` 的每个 case 组应用跨记录规则；每文件须 fail 标志一致、声明 `reasons` 全部出现且**为完整精确错误串**、**无未声明错误**；`files` 必须是 `cases.json` 目录内的相对路径——**绝对路径、任何 `..` 部件、任何 symlink、解析后越出目录均为 setup 错误（rc=2）**。
- `docs …`：维护者本地文档审计门，要求文档链接为本地绝对路径且按内部目录名（`release_v0.4`）计数；公开仓库使用相对链接，**不适用，也不宣称通过该门**。
- `sim` / `sim-generate` / `selftest`：依赖完整内部布局（`sim/`、`release_v0.4/`、`deliverables/`），未随本公开版发布。

## 用法（在仓库根目录执行）

```bash
export PYTHONDONTWRITEBYTECODE=1

# 正例自检：预期 3 行 PASS（example + 2 个 valid_*），退出码 0
python3 updef/updef_check.py record schema/TASK_RECORD.schema.json updef/state_machine.json \
  examples/example_task_record.json updef/tests/valid_*.json

# 负例自检：预期 1 行 FAIL（no-op route change CHANGE -> CHANGE），退出码 1
python3 updef/updef_check.py record schema/TASK_RECORD.schema.json updef/state_machine.json \
  updef/tests/invalid_route_history.json

# 全量夹具：16 个 invalid_* 应 FAIL，2 个 valid_* 应 PASS（整体退出码 1）
python3 updef/updef_check.py record schema/TASK_RECORD.schema.json updef/state_machine.json \
  updef/tests/invalid_*.json updef/tests/valid_*.json
# 注意：updef/tests/manifest.json 是夹具元数据清单而非记录，不要传给 record（传入会按记录校验并报 schema 缺失字段）

# 显式跨记录校验：预期 8 个 case PASS，输出 PASS  record-cross: 8 case(s) matched（退出码 0）
python3 updef/updef_check.py record-cross schema/TASK_RECORD.schema.json updef/state_machine.json \
  updef/tests_cross/cases.json
```

退出码：0 全部通过，1 有 FAIL，2 用法/环境错误。

## 说明

- `record` / `record-cross` 对每个 claim 交叉校验 `state_machine.json` 的 `claim_scope_evidence`（schema `allOf` 已编码同一映射，checker 再做一次防御性核对）；不符报 `claims/<id>: evidence_level '<ev>' not allowed for claim_scope '<scope>' (allowed: ...)`。
- `record` 与 `record-cross` 的执行上下文严格分离：批量 `record` 不会出现 `SINGLE_USE` 跨记录错误行；跨记录规则只在 `record-cross` 的 case 组内生效。跨记录错误文本中的 `first=` 使用文件名（basename），与调用路径无关。
- `tests/manifest.json` 的 `category` / `expected_rc` / `must_errors` / `allowed_errors` / `forbidden_errors` / `cross_group_allowed` 字段由内部 `selftest` 断言；`tests_cross/manifest.json` 不含预期字段，`cases.json` 是唯一权威预期源（`expectation_authority: "cases.json"`）。
- 本校验器的结论等级为 `DESKTOP_CHECK` + `SIMULATION`；不证明真实 Agent 工具行为、真实授权生命周期或 OS 安全边界。
