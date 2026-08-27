"""退款路由：提交退款申请（判断 + 申请，不执行资金）。"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..api.deps import get_current_user
from ..models import User
from ..models.base import get_session
from ..services.refund import apply_refund

router = APIRouter(prefix="/api", tags=["refunds"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]


class RefundRequest(BaseModel):
    order_no: str


class RefundResponse(BaseModel):
    refund_id: str | None = None
    status: str
    verdict: str


@router.post("/refunds", response_model=RefundResponse)
async def create_refund(
    payload: RefundRequest, user: CurrentUser, session: SessionDep
) -> RefundResponse:
    """提交退款申请；越权 403（不泄露订单存在性），不符合规则返回 verdict。"""
    result = await apply_refund(session, str(user.id), payload.order_no)
    if result.status == "forbidden":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="你没有权限操作该订单。"
        )
    status_value = "pending" if result.status == "granted" else "rejected"
    return RefundResponse(
        refund_id=result.refund_id, status=status_value, verdict=result.message
    )
