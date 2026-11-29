"""代审授权与签出接口：授权、撤销、签出回执确认、补评和审批待办。

全部业务判断都在 app/services/delegation.py，路由只负责参数和响应包装。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from app.schemas import (
    ActionResult,
    CheckoutPayload,
    ConfirmPayload,
    DelegationPayload,
    ReassessPayload,
    RevokePayload,
)
from app.services import delegation as svc

router = APIRouter(prefix="/api", tags=["代审授权"])


@router.get("/approval-delegations")
def list_delegations(status: str | None = Query(default=None)) -> dict[str, Any]:
    rows = svc.list_delegations(status)
    return {"items": rows, "total": len(rows)}


@router.post("/approval-delegations", response_model=ActionResult)
def create_delegation(payload: DelegationPayload) -> ActionResult:
    entry, message = svc.create_delegation(
        payload.supervisor,
        payload.agent,
        [scope.model_dump(by_alias=True) for scope in payload.scopes],
        payload.remark,
    )
    return ActionResult(ok=entry is not None, message=message, entry=entry)


@router.post("/approval-delegations/{delegation_id}/revoke", response_model=ActionResult)
def revoke_delegation(delegation_id: int, payload: RevokePayload | None = None) -> ActionResult:
    body = payload or RevokePayload()
    entry, message = svc.revoke_delegation(delegation_id, body.reason, body.actor)
    return ActionResult(ok=entry is not None, message=message, entry=entry)


@router.get("/approval-checkouts")
def list_checkouts(approval_id: int | None = Query(default=None)) -> dict[str, Any]:
    rows = svc.list_checkouts(approval_id)
    return {"items": rows, "total": len(rows)}


@router.get("/approval-checkouts/{checkout_id}")
def get_checkout(checkout_id: int) -> dict[str, Any]:
    receipt, message = svc.checkout_receipt(checkout_id)
    return {"ok": receipt is not None, "message": message, "receipt": receipt}


@router.post("/approval/{approval_id}/checkout", response_model=ActionResult)
def submit_checkout(approval_id: int, payload: CheckoutPayload) -> ActionResult:
    receipt, message = svc.submit_checkout(
        approval_id,
        payload.agent,
        payload.opinion,
        payload.result,
        payload.risk_id,
        payload.version,
    )
    return ActionResult(ok=receipt is not None, message=message, entry=receipt)


@router.post("/approval-checkouts/{checkout_id}/confirm", response_model=ActionResult)
def confirm_checkout(checkout_id: int, payload: ConfirmPayload | None = None) -> ActionResult:
    body = payload or ConfirmPayload()
    receipt, message = svc.confirm_checkout(checkout_id, body.actor)
    return ActionResult(ok=receipt is not None, message=message, entry=receipt)


@router.post("/risk_assess/{risk_id}/reassess", response_model=ActionResult)
def reassess_risk(risk_id: int, payload: ReassessPayload | None = None) -> ActionResult:
    body = payload or ReassessPayload()
    entry, message = svc.reassess_risk(risk_id, body.evaluator, body.remark)
    return ActionResult(ok=entry is not None, message=message, entry=entry)


@router.get("/approval-todos/{agent}")
def approval_todos(agent: str) -> dict[str, Any]:
    return svc.todo_summary(agent)
