"""通用接口契约；模块字段由领域服务持有，不再为每个模块复制一份模型类。"""
from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PageResult(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = 1
    size: int = 20


class ActionResult(BaseModel):
    ok: bool
    message: str
    entry: dict[str, Any] | None = None


class EntryPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)
    remark: str | None = None


class ActionPayload(BaseModel):
    action: str
    remark: str | None = None


class DelegationScope(BaseModel):
    """授权范围里的一条：只对某个案件的某个审批节点生效。"""

    case: str = Field(alias="案件")
    node: str = Field(alias="审批节点")

    model_config = {"populate_by_name": True}


class DelegationPayload(BaseModel):
    supervisor: str = Field(default="", alias="授权主管")
    agent: str = Field(default="", alias="代理人")
    scopes: list[DelegationScope] = Field(default_factory=list, alias="授权范围")
    remark: str = Field(default="", alias="备注说明")

    model_config = {"populate_by_name": True}


class RevokePayload(BaseModel):
    reason: str = Field(default="", alias="撤销原因")
    actor: str = Field(default="", alias="操作人")

    model_config = {"populate_by_name": True}


class CheckoutPayload(BaseModel):
    agent: str = Field(default="", alias="签认人")
    opinion: str = Field(default="", alias="审批意见")
    result: str = Field(default="", alias="审批结果")
    risk_id: int | None = Field(default=None, alias="风评ID")
    version: int | None = Field(default=None, alias="风评版本")

    model_config = {"populate_by_name": True}


class ConfirmPayload(BaseModel):
    actor: str = Field(default="", alias="确认人")

    model_config = {"populate_by_name": True}


class ReassessPayload(BaseModel):
    evaluator: str = Field(default="", alias="评估人员")
    remark: str = Field(default="", alias="备注说明")

    model_config = {"populate_by_name": True}
