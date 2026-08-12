from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from server.database import get_db
from server import models
from server.auth import get_current_user

router = APIRouter()


class OrderItemIn(BaseModel):
    product_id: int
    quantity:   int


class PlaceOrder(BaseModel):
    items:            List[OrderItemIn]
    shipping_address: str


def _order_dict(order: models.Order) -> dict:
    return {
        "id":               order.id,
        "status":           order.status,
        "total_amount":     float(order.total_amount),
        "shipping_address": order.shipping_address,
        "created_at":       order.created_at.isoformat(),
        "items": [
            {
                "product_id":        oi.product_id,
                "product_name":      oi.product_name or "N/A",
                "quantity":          oi.quantity,
                "price_at_purchase": float(oi.price_at_purchase),
            }
            for oi in order.items
        ],
    }


def _create_order(
    data:         PlaceOrder,
    db:           Session,
    current_user: models.User,
    clear_cart:   bool,
) -> models.Order:
    total       = 0.0
    order_items = []

    for item_in in data.items:
        product = db.query(models.Product).filter(
            models.Product.id == item_in.product_id,
            models.Product.is_active == True,
        ).first()
        if not product:
            raise HTTPException(
                status_code=404,
                detail=f"Product {item_in.product_id} not found",
            )
        if product.stock < item_in.quantity:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient stock for '{product.name}' (available: {product.stock})",
            )
        product.stock -= item_in.quantity
        total += float(product.price) * item_in.quantity
        order_items.append(models.OrderItem(
            product_id=product.id,
            product_name=product.name,
            quantity=item_in.quantity,
            price_at_purchase=float(product.price),
        ))

    order = models.Order(
        user_id=current_user.id,
        total_amount=round(total, 2),
        shipping_address=data.shipping_address,
        status="confirmed",
    )
    db.add(order)
    db.flush()

    for oi in order_items:
        oi.order_id = order.id
        db.add(oi)

    if clear_cart:
        db.query(models.CartItem).filter(
            models.CartItem.user_id == current_user.id
        ).delete()

    db.commit()
    db.refresh(order)
    return order


# ── Routes ────────────────────────────────────────────────────────────────────
@router.post("/", status_code=201)
def place_order(
    data:         PlaceOrder,
    db:           Session     = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    try:
        order = _create_order(data, db, current_user, clear_cart=True)
        return {**_order_dict(order), "message": "Order confirmed!"}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Order error: {str(e)}")


@router.post("/buy-now", status_code=201)
def buy_now(
    data:         PlaceOrder,
    db:           Session     = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    try:
        order = _create_order(data, db, current_user, clear_cart=False)
        return {**_order_dict(order), "message": "Order placed!"}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Order error: {str(e)}")


@router.get("/")
def my_orders(
    db:           Session     = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    orders = (
        db.query(models.Order)
        .filter(models.Order.user_id == current_user.id)
        .order_by(models.Order.created_at.desc())
        .all()
    )
    return [_order_dict(o) for o in orders]


@router.get("/{order_id}")
def get_order(
    order_id:     int,
    db:           Session     = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    order = db.query(models.Order).filter(
        models.Order.id      == order_id,
        models.Order.user_id == current_user.id,
    ).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return _order_dict(order)