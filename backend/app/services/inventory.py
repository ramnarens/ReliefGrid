from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.domain import Inventory, InventoryTransaction


class InventoryError(ValueError):
    """Raised when an inventory invariant would be violated."""


def _get_or_create_inventory(
    db: Session, owner_type: str, owner_id: str, resource_id: str
) -> Inventory:
    inv = (
        db.query(Inventory)
        .filter(
            Inventory.owner_type == owner_type,
            Inventory.owner_id == owner_id,
            Inventory.resource_id == resource_id,
        )
        .first()
    )
    if inv is None:
        inv = Inventory(
            owner_type=owner_type,
            owner_id=owner_id,
            resource_id=resource_id,
            on_hand=0.0,
            reserved=0.0,
            reorder_level=0.0,
        )
        db.add(inv)
        db.flush()
    return inv


def available_qty(inv: Inventory) -> float:
    return max(0.0, round(inv.on_hand - inv.reserved, 4))


def reserve_stock(
    db: Session,
    *,
    owner_type: str,
    owner_id: str,
    resource_id: str,
    quantity: float,
    reason: str,
    reference_id: str,
    sim_time_min: float,
) -> Inventory:
    if quantity <= 0:
        raise InventoryError("Reservation quantity must be positive")
    inv = _get_or_create_inventory(db, owner_type, owner_id, resource_id)
    avail = inv.on_hand - inv.reserved
    if quantity > avail + 1e-6:
        raise InventoryError(
            f"Insufficient available stock at {owner_id} for {resource_id}: "
            f"requested {quantity}, available {avail}"
        )
    inv.reserved = round(min(inv.on_hand, inv.reserved + quantity), 4)
    db.add(
        InventoryTransaction(
            owner_type=owner_type,
            owner_id=owner_id,
            resource_id=resource_id,
            delta_on_hand=0.0,
            delta_reserved=round(quantity, 4),
            reason=reason,
            reference_id=reference_id,
            sim_time_min=sim_time_min,
        )
    )
    db.flush()
    return inv


def release_reservation(
    db: Session,
    *,
    owner_type: str,
    owner_id: str,
    resource_id: str,
    quantity: float,
    reason: str,
    reference_id: str,
    sim_time_min: float,
) -> Inventory:
    if quantity <= 0:
        raise InventoryError("Release quantity must be positive")
    inv = _get_or_create_inventory(db, owner_type, owner_id, resource_id)
    release_amt = min(inv.reserved, quantity)
    inv.reserved = round(max(0.0, inv.reserved - release_amt), 4)
    db.add(
        InventoryTransaction(
            owner_type=owner_type,
            owner_id=owner_id,
            resource_id=resource_id,
            delta_on_hand=0.0,
            delta_reserved=-round(release_amt, 4),
            reason=reason,
            reference_id=reference_id,
            sim_time_min=sim_time_min,
        )
    )
    db.flush()
    return inv


def deduct_for_departure(
    db: Session,
    *,
    owner_type: str,
    owner_id: str,
    resource_id: str,
    quantity: float,
    reason: str,
    reference_id: str,
    sim_time_min: float,
) -> Inventory:
    if quantity <= 0:
        raise InventoryError("Departure quantity must be positive")
    inv = _get_or_create_inventory(db, owner_type, owner_id, resource_id)
    if quantity > inv.on_hand + 1e-6:
        raise InventoryError(
            f"Cannot deduct {quantity} from {owner_id} {resource_id}: on_hand={inv.on_hand}"
        )
    release_amt = min(inv.reserved, quantity)
    inv.on_hand = round(max(0.0, inv.on_hand - quantity), 4)
    inv.reserved = round(max(0.0, inv.reserved - release_amt), 4)
    if inv.reserved > inv.on_hand:
        inv.reserved = inv.on_hand
    db.add(
        InventoryTransaction(
            owner_type=owner_type,
            owner_id=owner_id,
            resource_id=resource_id,
            delta_on_hand=-round(quantity, 4),
            delta_reserved=-round(release_amt, 4),
            reason=reason,
            reference_id=reference_id,
            sim_time_min=sim_time_min,
        )
    )
    db.flush()
    return inv


def credit_stock(
    db: Session,
    *,
    owner_type: str,
    owner_id: str,
    resource_id: str,
    quantity: float,
    reason: str,
    reference_id: str,
    sim_time_min: float,
) -> Inventory:
    if quantity <= 0:
        raise InventoryError("Credit quantity must be positive")
    inv = _get_or_create_inventory(db, owner_type, owner_id, resource_id)
    inv.on_hand = round(inv.on_hand + quantity, 4)
    db.add(
        InventoryTransaction(
            owner_type=owner_type,
            owner_id=owner_id,
            resource_id=resource_id,
            delta_on_hand=round(quantity, 4),
            delta_reserved=0.0,
            reason=reason,
            reference_id=reference_id,
            sim_time_min=sim_time_min,
        )
    )
    db.flush()
    return inv


def adjust_stock(
    db: Session,
    *,
    owner_type: str,
    owner_id: str,
    resource_id: str,
    delta: float,
    reason: str,
    reference_id: str,
    sim_time_min: float,
) -> Inventory:
    inv = _get_or_create_inventory(db, owner_type, owner_id, resource_id)
    new_on_hand = round(inv.on_hand + delta, 4)
    if new_on_hand < inv.reserved - 1e-6:
        raise InventoryError(
            f"Cannot reduce on_hand below reserved ({inv.reserved}) at {owner_id} for {resource_id}"
        )
    if new_on_hand < 0:
        raise InventoryError("Stock cannot become negative")
    inv.on_hand = max(0.0, new_on_hand)
    db.add(
        InventoryTransaction(
            owner_type=owner_type,
            owner_id=owner_id,
            resource_id=resource_id,
            delta_on_hand=round(delta, 4),
            delta_reserved=0.0,
            reason=reason,
            reference_id=reference_id,
            sim_time_min=sim_time_min,
        )
    )
    db.flush()
    return inv
