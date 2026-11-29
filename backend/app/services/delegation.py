"""代审授权与签出领域服务。

审批流程原先只把审批人员写成一段文字，无法判断“谁在什么案件、什么节点上有办理资格”。
这里把资格拆成可撤销的代审授权单，并把一次审批动作落成带风评版本的回执：

- 代审授权单（approval_delegation）只授权到「案件 + 审批节点」，撤销后立即失去领取新事项的资格；
- 签出记录（approval_checkout）是提交回执，记录签认人、授权来源、风评 ID 和风评版本；
- 在途签出必须在授权仍生效、风评版本仍是当前版本时才能确认；
- 已确认的签出保留签认人和授权来源，撤销授权不会改写历史签认经过。
"""
from __future__ import annotations

import datetime as _dt
from typing import Any

import app.store as _store_mod

DELEGATION_TABLE = "approval_delegation"
CHECKOUT_TABLE = "approval_checkout"

SCOPE_ACTIVE = "生效"
SCOPE_REVOKED = "已撤销"

CHECKOUT_PENDING = "在途"
CHECKOUT_CONFIRMED = "已确认"
CHECKOUT_INVALID = "已失效"


def _store():
    import app.store as _sm
    return _sm.store


def _today() -> str:
    return _dt.date.today().isoformat()


def _next_id(table: str) -> int:
    rows = _store().rows(table)
    return max((int(row.get("id", 0)) for row in rows), default=0) + 1


def case_key(entry: dict[str, Any]) -> str:
    """案件标识：优先用显式“案件”，旧数据退回“关联申请”文字。"""
    return str(entry.get("案件") or entry.get("关联申请") or "").strip()


def node_key(entry: dict[str, Any]) -> str:
    return str(entry.get("审批节点") or "").strip()


def _risk_rows_for(case: str) -> list[dict[str, Any]]:
    return [row for row in _store().rows("risk_assess") if case_key(row) == case]


def latest_risk(case: str) -> dict[str, Any] | None:
    rows = _risk_rows_for(case)
    if not rows:
        return None
    return max(rows, key=lambda row: int(row.get("版本", 1)))


def risk_version(risk: dict[str, Any] | None) -> int | None:
    if risk is None:
        return None
    return int(risk.get("版本", 1))


def _scopes_of(delegation: dict[str, Any]) -> list[dict[str, str]]:
    return [
        {"案件": str(scope.get("案件", "")).strip(),
         "审批节点": str(scope.get("审批节点", "")).strip()}
        for scope in delegation.get("授权范围", [])
    ]


def _covers(delegation: dict[str, Any], case: str, node: str) -> bool:
    return any(
        scope["案件"] == case and scope["审批节点"] == node
        for scope in _scopes_of(delegation)
    )


def find_delegation(delegation_id: int) -> dict[str, Any] | None:
    return _store().find(DELEGATION_TABLE, delegation_id)


def active_delegation_for(agent: str, case: str, node: str) -> dict[str, Any] | None:
    """返回代理人当前对某案件节点仍生效的授权；多次授权时取最新一条。"""
    matches = [
        row for row in _store().rows(DELEGATION_TABLE)
        if row.get("代理人") == agent
        and row.get("status") == SCOPE_ACTIVE
        and _covers(row, case, node)
    ]
    return max(matches, key=lambda row: int(row.get("id", 0))) if matches else None


def _delegations_for_scope(case: str, node: str) -> list[dict[str, Any]]:
    return [
        row for row in _store().rows(DELEGATION_TABLE)
        if _covers(row, case, node)
    ]


def find_checkout(checkout_id: int) -> dict[str, Any] | None:
    return _store().find(CHECKOUT_TABLE, checkout_id)


def _delegation_summary(delegation: dict[str, Any] | None) -> dict[str, Any] | None:
    if delegation is None:
        return None
    return {
        "id": delegation.get("id"),
        "授权主管": delegation.get("授权主管"),
        "代理人": delegation.get("代理人"),
        "status": delegation.get("status"),
        "授权范围": _scopes_of(delegation),
    }


def create_delegation(
    supervisor: str,
    agent: str,
    scopes: list[dict[str, str]],
    remark: str = "",
) -> tuple[dict[str, Any] | None, str]:
    """登记一份只作用于指定案件和审批节点的代审授权。"""
    supervisor = str(supervisor or "").strip()
    agent = str(agent or "").strip()
    if not supervisor or not agent:
        return None, "授权主管和代理人都不能为空"
    if supervisor == agent:
        return None, "授权主管不能把审批事项代审给本人"
    normalized: list[dict[str, str]] = []
    for scope in scopes or []:
        case = str(scope.get("案件") or "").strip()
        node = str(scope.get("审批节点") or "").strip()
        if not case or not node:
            return None, "授权范围必须写明案件和审批节点"
        item = {"案件": case, "审批节点": node}
        if item not in normalized:
            normalized.append(item)
    if not normalized:
        return None, "代审授权至少需要一条案件节点范围"
    for item in normalized:
        existing = active_delegation_for(agent, item["案件"], item["审批节点"])
        if existing is not None:
            return None, (
                f"代理人已有案件「{item['案件']}」节点「{item['审批节点']}」的生效授权"
                f"（授权单#{existing['id']}），请先撤销"
            )
    entry = {
        "id": _next_id(DELEGATION_TABLE),
        "status": SCOPE_ACTIVE,
        "pending": True,
        "abnormal": False,
        "授权主管": supervisor,
        "代理人": agent,
        "授权范围": normalized,
        "授权时间": _today(),
        "撤销时间": "",
        "撤销原因": "",
        "备注说明": remark,
    }
    _store().rows(DELEGATION_TABLE).append(entry)
    return entry, "代审授权已登记"


def revoke_delegation(
    delegation_id: int,
    reason: str = "",
    actor: str = "",
) -> tuple[dict[str, Any] | None, str]:
    """撤销授权；在途签出立即失效，已确认的签认经过保持原样。"""
    delegation = find_delegation(delegation_id)
    if delegation is None:
        return None, f"代审授权 {delegation_id} 不存在"
    if delegation.get("status") == SCOPE_REVOKED:
        return delegation, "代审授权此前已撤销"
    if actor and actor != delegation.get("授权主管"):
        return None, "只有授权主管本人可以撤销该代审授权"
    delegation["status"] = SCOPE_REVOKED
    delegation["pending"] = False
    delegation["撤销时间"] = _today()
    delegation["撤销原因"] = str(reason or "").strip() or "授权主管撤销"
    invalidated = 0
    for checkout in _store().rows(CHECKOUT_TABLE):
        if (
            checkout.get("授权来源") == delegation_id
            and checkout.get("签出状态") == CHECKOUT_PENDING
        ):
            checkout["签出状态"] = CHECKOUT_INVALID
            checkout["是否有效"] = False
            checkout["失效原因"] = "授权已撤销，在途签出未确认"
            checkout["待确认"] = False
            invalidated += 1
    return delegation, f"代审授权已撤销，{invalidated} 条在途签出入失效"


def _reject_reason(agent: str, case: str, node: str) -> str:
    scoped = _delegations_for_scope(case, node)
    if any(row.get("代理人") == agent and row.get("status") == SCOPE_REVOKED for row in scoped):
        return f"代审授权已撤销，不能领取案件「{case}」节点「{node}」的新事项"
    if any(row.get("代理人") == agent for row in scoped):
        return f"授权范围不含案件「{case}」节点「{node}」"
    delegated_cases = sorted({
        f"{scope['案件']}/{scope['审批节点']}"
        for row in _store().rows(DELEGATION_TABLE)
        if row.get("代理人") == agent
        for scope in _scopes_of(row)
    })
    if delegated_cases:
        return (
            f"越权提交：案件「{case}」节点「{node}」不在原单授权范围内"
            f"（已授权：{'、'.join(delegated_cases)}）"
        )
    return f"代理人 {agent} 无案件「{case}」节点「{node}」的代审授权"


def _checkout_receipt(checkout: dict[str, Any]) -> dict[str, Any]:
    delegation = find_delegation(int(checkout.get("授权来源") or 0))
    receipt = {
        "id": checkout.get("id"),
        "回执编号": checkout.get("回执编号"),
        "签出状态": checkout.get("签出状态"),
        "是否有效": bool(checkout.get("是否有效")),
        "待确认": checkout.get("签出状态") == CHECKOUT_PENDING,
        "签认人": checkout.get("签认人"),
        "签认身份": checkout.get("签认身份"),
        "授权来源": checkout.get("授权来源"),
        "授权来源状态": delegation.get("status") if delegation else "",
        "审批单ID": checkout.get("审批单ID"),
        "案件": checkout.get("案件"),
        "审批节点": checkout.get("审批节点"),
        "风评ID": checkout.get("风评ID"),
        "风评版本": checkout.get("风评版本"),
        "审批意见": checkout.get("审批意见"),
        "审批结果": checkout.get("审批结果"),
        "提交时间": checkout.get("提交时间"),
        "确认时间": checkout.get("确认时间"),
        "失效原因": checkout.get("失效原因", ""),
    }
    return receipt


def checkout_receipt(checkout_id: int) -> tuple[dict[str, Any] | None, str]:
    checkout = find_checkout(checkout_id)
    if checkout is None:
        return None, f"签出记录 {checkout_id} 不存在"
    return _checkout_receipt(checkout), "签出回执已读取"


def _current_version_mismatch(checkout: dict[str, Any]) -> str:
    risk = latest_risk(str(checkout.get("案件") or ""))
    current = risk_version(risk)
    recorded = checkout.get("风评版本")
    if current is not None and recorded is not None and int(recorded) != current:
        return f"风评已补评至 v{current}，v{recorded} 的旧意见不得签入新版"
    return ""


def submit_checkout(
    approval_id: int,
    agent: str,
    opinion: str,
    result: str = "",
    risk_id: int | None = None,
    version: int | None = None,
) -> tuple[dict[str, Any] | None, str]:
    """代理人在授权范围内提交一次签出，返回带有效性的提交回执。

    越权、授权已撤销、风评版本不符的提交都不会生成签出记录。
    """
    agent = str(agent or "").strip()
    approval = _store().find("approval", approval_id)
    if approval is None:
        return None, f"审批单 {approval_id} 不存在或已归档"
    if not agent:
        return None, "签认人不能为空"
    case = case_key(approval)
    node = node_key(approval)
    if not case or not node:
        return None, "审批单缺少案件或审批节点，无法校验代审权限"
    if approval.get("待办状态") in ("已替代", "已作废", "已签认"):
        return None, "该审批待办已办结或被替代，不能继续签出"

    approval_risk_id = approval.get("风评ID")
    approval_version = approval.get("风评版本")
    latest = latest_risk(case)
    if risk_id is not None and approval_risk_id is not None and int(risk_id) != int(approval_risk_id):
        return None, "签出意见与复核所用的风评不一致，不能签出"
    if version is not None and approval_version is not None and int(version) != int(approval_version):
        return None, "签出意见的风评版本与审批单不一致，不能签出"
    if approval_risk_id is not None and latest is not None:
        if int(latest.get("版本", 1)) != int(approval_version or latest.get("版本", 1)):
            return None, "风评已补评，旧意见不得签入新版，请按新待办重新签出"
    if risk_id is None:
        risk_id = int(approval_risk_id) if approval_risk_id is not None else (
            int(latest["id"]) if latest is not None else None
        )
    if version is None:
        version = int(approval_version) if approval_version is not None else risk_version(latest)

    delegation = active_delegation_for(agent, case, node)
    if delegation is None:
        return None, _reject_reason(agent, case, node)

    for existing in _store().rows(CHECKOUT_TABLE):
        if (
            existing.get("审批单ID") == approval_id
            and existing.get("签认人") == agent
            and existing.get("签出状态") == CHECKOUT_PENDING
            and existing.get("风评版本") == version
        ):
            return existing, "该审批单已有同版本的待确认签出，请等待确认或撤回"
    checkout_id = _next_id(CHECKOUT_TABLE)
    checkout = {
        "id": checkout_id,
        "status": CHECKOUT_PENDING,
        "pending": True,
        "abnormal": False,
        "回执编号": f"REC-{checkout_id:04d}",
        "审批单ID": approval_id,
        "案件": case,
        "审批节点": node,
        "签认人": agent,
        "签认身份": "代审",
        "授权来源": delegation["id"],
        "风评ID": risk_id,
        "风评版本": version,
        "审批意见": str(opinion or "").strip(),
        "审批结果": str(result or "").strip(),
        "签出状态": CHECKOUT_PENDING,
        "是否有效": False,
        "待确认": True,
        "失效原因": "",
        "提交时间": _today(),
        "确认时间": "",
    }
    _store().rows(CHECKOUT_TABLE).append(checkout)
    return _checkout_receipt(checkout), "签出已提交，等待授权主管确认"


def confirm_checkout(
    checkout_id: int,
    actor: str = "",
) -> tuple[dict[str, Any] | None, str]:
    """确认在途签出；撤销或补评后不得再确认。"""
    checkout = find_checkout(checkout_id)
    if checkout is None:
        return None, f"签出记录 {checkout_id} 不存在"
    if checkout.get("签出状态") == CHECKOUT_CONFIRMED:
        return _checkout_receipt(checkout), "该签出此前已确认"
    if checkout.get("签出状态") != CHECKOUT_PENDING:
        return _checkout_receipt(checkout), (
            f"签出已失效，不能确认：{checkout.get('失效原因') or '状态不允许'}"
        )
    delegation = find_delegation(int(checkout.get("授权来源") or 0))
    if delegation is None or delegation.get("status") != SCOPE_ACTIVE:
        checkout["签出状态"] = CHECKOUT_INVALID
        checkout["是否有效"] = False
        checkout["待确认"] = False
        checkout["失效原因"] = "授权已撤销，在途签出未确认"
        return _checkout_receipt(checkout), "授权已撤销，签出不能确认"
    if actor and actor != delegation.get("授权主管"):
        return None, "只有授权主管本人可以确认代审签出"
    mismatch = _current_version_mismatch(checkout)
    if mismatch:
        checkout["签出状态"] = CHECKOUT_INVALID
        checkout["是否有效"] = False
        checkout["待确认"] = False
        checkout["失效原因"] = mismatch
        return _checkout_receipt(checkout), mismatch

    checkout["签出状态"] = CHECKOUT_CONFIRMED
    checkout["是否有效"] = True
    checkout["待确认"] = False
    checkout["确认时间"] = _today()
    approval = _store().find("approval", int(checkout.get("审批单ID") or 0))
    if approval is not None:
        # 生效的签认经过保留签认人和授权来源；之后撤销授权也不回头改写。
        approval["审批意见"] = checkout.get("审批意见", "")
        if checkout.get("审批结果"):
            approval["审批结果"] = checkout["审批结果"]
        approval["审批时间"] = checkout.get("确认时间", "")
        approval["签认人"] = checkout.get("签认人", "")
        approval["授权来源"] = checkout.get("授权来源")
        approval["风评ID"] = checkout.get("风评ID")
        approval["风评版本"] = checkout.get("风评版本")
        approval["签出回执"] = checkout.get("回执编号")
        # 签认经过已生效，不再作为可领取待办；审批状态本身仍由审批动作推进。
        approval["待办状态"] = "已签认"
    return _checkout_receipt(checkout), "代审签出已确认"


def reassess_risk(
    risk_id: int,
    evaluator: str = "",
    remark: str = "",
) -> tuple[dict[str, Any] | None, str]:
    """对案件发起补评，生成新的风评版本，并让旧版本的在途意见失效。"""
    risk = _store().find("risk_assess", risk_id)
    if risk is None:
        return None, f"评估单 {risk_id} 不存在"
    case = case_key(risk)
    latest = latest_risk(case)
    new_version = (risk_version(latest) or 1) + 1
    new_risk = dict(risk)
    new_risk.update({
        "id": _next_id("risk_assess"),
        "status": "待复核",
        "pending": True,
        "abnormal": False,
        "案件": case,
        "版本": new_version,
        "评估人员": str(evaluator or risk.get("评估人员") or "").strip(),
        "评估日期": _today(),
        "备注说明": str(remark or "").strip() or f"案件「{case}」补评 v{new_version}",
    })
    _store().rows("risk_assess").append(new_risk)

    invalidated = 0
    for checkout in _store().rows(CHECKOUT_TABLE):
        if checkout.get("案件") != case:
            continue
        recorded = checkout.get("风评版本")
        if recorded is None or int(recorded) < new_version:
            if checkout.get("签出状态") == CHECKOUT_CONFIRMED:
                # 已生效的签认经过不回溯改写；新版本只影响仍在途的意见。
                continue
            if checkout.get("签出状态") != CHECKOUT_PENDING:
                continue
            checkout["签出状态"] = CHECKOUT_INVALID
            checkout["是否有效"] = False
            checkout["待确认"] = False
            checkout["失效原因"] = f"风评已补评至 v{new_version}，旧版本意见不得签入新版"
            invalidated += 1
    return new_risk, f"案件「{case}」已补评至 v{new_version}，{invalidated} 条旧版本在途签出失效"


def todo_for(agent: str) -> list[dict[str, Any]]:
    """审批接收端待办：按原单授权范围过滤不能操作的案件和节点。

    只把与当前办理人相关的待办放进收件箱：本人名下的待办，或授权单覆盖到的案件
    （同一案件的其他节点也显示，但标注为不可操作，便于看出越权边界）。
    """
    agent = str(agent or "").strip()
    scoped_cases = {
        scope["案件"]
        for d in _store().rows(DELEGATION_TABLE)
        if agent in (d.get("代理人"), d.get("授权主管"))
        for scope in _scopes_of(d)
    }
    items: list[dict[str, Any]] = []
    for row in _store().rows("approval"):
        if not row.get("pending"):
            continue
        if row.get("待办状态") in ("已替代", "已作废", "已签认"):
            continue
        case = case_key(row)
        node = node_key(row)
        assigned = str(row.get("审批人员") or "") == agent
        if not assigned and case not in scoped_cases:
            continue
        delegation = active_delegation_for(agent, case, node)
        allowed = assigned or delegation is not None
        if allowed:
            reason = ""
        elif _delegations_for_scope(case, node):
            reason = _reject_reason(agent, case, node)
        else:
            reason = f"案件「{case}」节点「{node}」不在原授权范围内"
        item = dict(row)
        item.update({
            "可操作": allowed,
            "不可操作原因": reason,
            "代审授权": _delegation_summary(delegation),
        })
        items.append(item)
    return items


def todo_summary(agent: str) -> dict[str, Any]:
    items = todo_for(agent)
    return {
        "items": items,
        "total": len(items),
        "actionable": sum(1 for item in items if item.get("可操作")),
    }


def list_delegations(status: str | None = None) -> list[dict[str, Any]]:
    rows = list(_store().rows(DELEGATION_TABLE))
    if status:
        rows = [row for row in rows if row.get("status") == status]
    return rows


def list_checkouts(approval_id: int | None = None) -> list[dict[str, Any]]:
    rows = list(_store().rows(CHECKOUT_TABLE))
    if approval_id is not None:
        rows = [row for row in rows if row.get("审批单ID") == approval_id]
    return [_checkout_receipt(row) for row in rows]


# ---------------------------------------------------------------------------
# 供风评重新上报时选择仍有办理资格的审批人
# ---------------------------------------------------------------------------
def approver_for_case_node(case: str, node: str, fallback: str = "审批主管") -> str:
    """生效授权由代理人接单；授权撤销后交回原授权主管继续办理。"""
    delegations = _delegations_for_scope(case, node)
    if not delegations:
        return fallback
    active = [row for row in delegations if row.get("status") == SCOPE_ACTIVE]
    if active:
        latest_active = max(active, key=lambda row: int(row.get("id", 0)))
        return str(latest_active.get("代理人") or fallback)
    latest = max(delegations, key=lambda row: int(row.get("id", 0)))
    return str(latest.get("授权主管") or fallback)
