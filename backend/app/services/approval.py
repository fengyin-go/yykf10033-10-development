"""审批流程领域服务：审批通过后自动触发合同签订和抵押物关联。

审批人员字段只是展示文字，真正的代审资格由 approval_delegation 授权单限定到
「案件 + 审批节点」；一次签出还会绑定复核所用的风评版本，见 delegation.py。
"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService


class ApprovalService(BaseModuleService):
    MODULE = "approval"
    ENTITY = "审批单"
    OPERATION_TERM = "审批通过"
    LIST_FIELDS = ["关联申请", "审批节点", "审批人员", "审批意见", "审批时间", "审批结果", "下一节点", "备注说明"]
    REQUIRED_FIELDS = ["关联申请", "审批节点", "审批人员"]
    STATUS_ORDER = ["草稿", "审批中", "已通过", "已拒绝"]
    ACTION_RULES = {"审批通过": "已通过", "审批拒绝": "已拒绝", "退回补充": "审批中"}
    NEGATIVE_ACTIONS = []

    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        entry, missing = super().create_entry(values)
        if entry is not None:
            from app.services.delegation import case_key, latest_risk, risk_version
            case = case_key(entry)
            entry["案件"] = case
            entry["待办状态"] = "待领取"
            risk = latest_risk(case)
            if risk is not None:
                entry["风评ID"] = risk.get("id")
                entry["风评版本"] = risk_version(risk)
        return entry, missing

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        entry = self.get_entry(entry_id)
        if entry is not None and entry.get("待办状态") in ("已替代", "已作废"):
            return None, "该审批待办已被补评后的新待办替代，不能继续审批"
        result = super().run_action(entry_id, action)
        entry, msg = result
        if entry is not None and action == "审批通过":
            from app.services.data_flow import run_flow_for_action
            run_flow_for_action(self.MODULE, entry_id, entry.get("status", ""))
        return result
