---
name: updef
description: 按 UPDEF V0.4 规范处理任务、生成任务记录并用 updef_check 校验；当用户要求按 UPDEF 流程工作、填写任务记录、审计文档一致性或校验记录契约时使用
---

# UPDEF V0.4 技能

## 何时使用

用户要求：按 UPDEF 流程处理任务、填写/校验 `TASK_RECORD`、审计文档一致性、设计测试或检查授权生命周期时。

## 步骤

1. 读取项目根目录 `AGENTS.md` 与 `docs/updef/WORKFLOW.md`（§1.1、§3.1、§3.1.1、§3.2、§8）。
2. 判断 `route` 与 `current_state`，按最小必要路径执行；有副作用且未获授权时停在 `AWAITING_AUTH`。
3. 参考 `docs/updef/TASK_RECORD_TEMPLATE.md` 或 `examples/example_task_record.json` 生成任务记录 `task_record.json`。
4. 运行校验并修正：
   - `python3 updef/updef_check.py record schema/TASK_RECORD.schema.json updef/state_machine.json task_record.json`
   - 文档审计（docs 门）仅用于 UPDEF 自身文档集审计；公开仓库使用相对链接，docs 门不适用，也不宣称通过该门。
5. 交付时说明：结论的 `result_status`、`evidence_level`、证据位置、是否经过独立验收（无独立验收人时最高 `PARTIAL`）。

## 硬约束

- 无独立验收人不得写 `VERIFIED`；`COMPLETED` 只能搭配 `VERIFIED` 或 `NOT_APPLICABLE`（需理由）。
- 不写拼接状态词；不改写历史事件；不删除失败证据；不把模拟/桌面检查说成真实运行。
- 无新授权不启动真实运行、模型请求、OpenCode 全局服务或 `--auto`；不改安全配置。
