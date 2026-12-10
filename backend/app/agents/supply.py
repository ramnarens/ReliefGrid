from __future__ import annotations

from sqlalchemy.orm import Session

from app.agents.state import SupplyOutput
from app.models.domain import Inventory


def run_supply_agent(db: Session) -> SupplyOutput:
    wh_invs = db.query(Inventory).filter(Inventory.owner_type == "WAREHOUSE").all()
    sup_invs = db.query(Inventory).filter(Inventory.owner_type == "SUPPLIER").all()

    total_available: dict[str, float] = {}
    low_stock: list[dict] = []

    for inv in wh_invs:
        avail = max(0.0, round(inv.on_hand - inv.reserved, 2))
        total_available[inv.resource_id] = round(total_available.get(inv.resource_id, 0.0) + avail, 2)
        if avail <= inv.reorder_level:
            low_stock.append(
                {
                    "warehouse_id": inv.owner_id,
                    "resource_id": inv.resource_id,
                    "available": avail,
                    "reorder_level": inv.reorder_level,
                }
            )

    supplier_capacity: dict[str, float] = {}
    for inv in sup_invs:
        avail = max(0.0, round(inv.on_hand - inv.reserved, 2))
        supplier_capacity[inv.resource_id] = round(supplier_capacity.get(inv.resource_id, 0.0) + avail, 2)

    return SupplyOutput(
        low_stock_items=low_stock,
        total_available=total_available,
        supplier_capacity=supplier_capacity,
    )
