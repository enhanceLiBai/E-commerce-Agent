"""库存格式化与非法 id 兜底单元测试。"""

import asyncio
from types import SimpleNamespace

from src.services.inventory import format_inventory, get_inventory, get_product


def test_inventory_in_stock() -> None:
    product = SimpleNamespace(name="跑鞋")
    inventory = SimpleNamespace(quantity=10)
    assert format_inventory(product, inventory) == "跑鞋 有货，当前库存 10 件。"


def test_inventory_out_of_stock() -> None:
    product = SimpleNamespace(name="耳机")
    assert "缺货" in format_inventory(product, None)


def test_get_product_invalid_id_returns_none() -> None:
    assert asyncio.run(get_product(None, "not-a-uuid")) is None


def test_get_inventory_invalid_id_returns_none() -> None:
    assert asyncio.run(get_inventory(None, "not-a-uuid")) is None
