"""风险评估领域服务：复核通过后自动触发审批流程创建，并支持补评生成新版本。"""
from __future__ import annotations

from typing import Any

from app.services.base import BaseModuleService


class RiskAssessService(BaseModuleService):
    MODULE = "risk_assess"
    ENTITY = "评估单"
    OPERATION_TERM = "复核评估"
    LIST_FIELDS = ["关联申请", "信用评分", "收入负债比", "抵押物估值", "评估结论", "评估人员", "评估日期", "备注说明"]
    REQUIRED_FIELDS = ["关联申请", "信用评分", "收入负债比"]
    STATUS_ORDER = ["草稿", "待复核", "已复核", "已退回"]
    ACTION_RULES = {"复核评估": "已复核", "退回重评": "草稿", "上报审批": "已复核"}
    NEGATIVE_ACTIONS = []

    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        entry, missing = super().create_entry(values)
        if entry is not None:
            # 案件是代审授权和签出版本校验的锚点，新建风评时就固定下来。
            entry["案件"] = str(values.get("案件") or values.get("关联申请") or "").strip()
            entry["版本"] = int(values.get("版本") or 1)
        return entry, missing

    def run_action(self, entry_id: int, action: str) -> tuple[dict[str, Any] | None, str]:
        result = super().run_action(entry_id, action)
        entry, msg = result
        if entry is not None and action in ("复核评估", "上报审批") and entry.get("status") == "已复核":
            from app.services.data_flow import run_flow_for_action
            run_flow_for_action(self.MODULE, entry_id, entry.get("status", ""))
        return result

    def reassess(
        self,
        entry_id: int,
        evaluator: str = "",
        remark: str = "",
    ) -> tuple[dict[str, Any] | None, str]:
        """发起补评：复制原评估生成新版本，旧版本的在途签出随之失效。"""
        from app.services.delegation import reassess_risk
        return reassess_risk(entry_id, evaluator=evaluator, remark=remark)
