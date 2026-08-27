"""库存路由：按商品 id 查询库存（公开只读）。"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.base import get_session
from ..services.inventory import get_inventory, get_product

router = APIRouter(prefix="/api", tags=["inventory"])

SessionDep = Annotated[AsyncSession, Depends(get_session)]


class InventoryResponse(BaseModel):
    product_id: str
    in_stock: bool
    quantity: int


@router.get("/products/{product_id}/inventory", response_model=InventoryResponse)
async def query_inventory(product_id: str, session: SessionDep) -> InventoryResponse:
    """返回商品库存状态；商品不存在返回 404。"""
    product = await get_product(session, product_id)
    if product is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="没有找到该商品。"
        )
    inventory = await get_inventory(session, product_id)
    quantity = inventory.quantity if inventory else 0
    return InventoryResponse(
        product_id=product_id, in_stock=quantity > 0, quantity=quantity
    )
