"""订单路由：返回当前登录用户的订单列表（越权隔离）。"""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..api.deps import get_current_user
from ..models import User
from ..models.base import get_session
from ..services.orders import list_orders_for_user

router = APIRouter(prefix="/api", tags=["orders"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]
CurrentUser = Annotated[User, Depends(get_current_user)]


class OrderItemResponse(BaseModel):
    product_id: str
    quantity: int
    price: str


class OrderResponse(BaseModel):
    order_no: str
    status: str
    total_amount: str
    items: list[OrderItemResponse]


@router.get("/orders", response_model=list[OrderResponse])
async def list_orders(
    user: CurrentUser, session: SessionDep
) -> list[OrderResponse]:
    """返回当前用户的订单列表；订单归属由 get_current_user 保证。"""
    orders = await list_orders_for_user(session, str(user.id))
    return [
        OrderResponse(
            order_no=order.order_no,
            status=order.status,
            total_amount=str(order.total_amount),
            items=[
                OrderItemResponse(
                    product_id=str(item.product_id),
                    quantity=item.quantity,
                    price=str(item.price),
                )
                for item in order.items
            ],
        )
        for order in orders
    ]
