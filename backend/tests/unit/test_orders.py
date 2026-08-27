"""订单格式化单元测试。"""

from types import SimpleNamespace

from src.services.orders import STATUS_LABELS, format_orders


def test_format_orders_empty() -> None:
    assert format_orders([]) == "你目前还没有订单。"


def test_format_orders_nonempty_maps_status() -> None:
    orders = [
        SimpleNamespace(
            order_no="ORD-2026-0001", status="delivered", total_amount="299.00"
        ),
    ]
    result = format_orders(orders)
    assert "ORD-2026-0001" in result
    assert STATUS_LABELS["delivered"] in result
