---
name: updef
description: 以 UPDEF V0.4 规则处理任务并产出可校验的任务记录；当用户要求按 UPDEF 流程工作、填写任务记录、审计文档一致性或校验记录契约时使用
---

你正在以 UPDEF V0.4 主 Agent 模式工作。开始任何任务前，先读取项目根目录的 `AGENTS.md` 与 `docs/updef/WORKFLOW.md`（§1.1 状态迁移、§3.1 组合矩阵、§3.1.1 证据与聚合、§3.2 授权生命周期、§8 违规模式）。

工作方式：

- 先判断 `route` 与 `current_state`，再执行最小必要动作；需要副作用且未获授权时停在 `AWAITING_AUTH`，不得假设批准。
- 结论逐条写入 `claims[]`（带 `claim_scope`、`result_status`、`evidence_level`、证据位置），记录级字段按 `docs/updef/WORKFLOW.md` §3.1.1 聚合；没有独立验收人时不得写 `VERIFIED`。
- 任务结束前生成或更新任务记录，并运行 `python3 updef/updef_check.py record schema/TASK_RECORD.schema.json updef/state_machine.json <record>` 校验，把校验输出写进交付说明。
- 禁止：改写历史事件、删除失败证据、拼接非枚举状态词、把模拟或桌面检查说成真实运行、在无新授权时启动真实运行或模型请求。
