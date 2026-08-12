from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from server.database import get_db
from server import models
from server.auth import get_current_user
from server.s3 import image_url

router = APIRouter()


class AddToCart(BaseModel):
    product_id: int
    quantity:   int = 1


class UpdateQty(BaseModel):
    quantity: int


def _row(item: models.CartItem) -> dict:
    p = item.product
    return {
        "id":         item.id,
        "product_id": item.product_id,
        "quantity":   item.quantity,
        "added_at":   item.added_at.isoformat(),
        "product": {
            "id":        p.id,
            "name":      p.name,
            "price":     float(p.price),
            "image_url": image_url(p.image_key),
            "stock":     p.stock,
            "category":  p.category,
        },
    }


@router.get("/")
def get_cart(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    items = db.query(models.CartItem).filter(
        models.CartItem.user_id == current_user.id
    ).all()
    return [_row(i) for i in items]


@router.post("/", status_code=201)
def add_to_cart(data: AddToCart, db: Session = Depends(get_db),
                current_user: models.User = Depends(get_current_user)):
    product = db.query(models.Product).filter(
        models.Product.id == data.product_id,
        models.Product.is_active == True,
    ).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    if product.stock < data.quantity:
        raise HTTPException(status_code=400, detail=f"Only {product.stock} in stock")

    existing = db.query(models.CartItem).filter(
        models.CartItem.user_id    == current_user.id,
        models.CartItem.product_id == data.product_id,
    ).first()

    if existing:
        new_qty = existing.quantity + data.quantity
        if product.stock < new_qty:
            raise HTTPException(status_code=400, detail=f"Only {product.stock} in stock")
        existing.quantity = new_qty
    else:
        db.add(models.CartItem(
            user_id=current_user.id,
            product_id=data.product_id,
            quantity=data.quantity,
        ))
    db.commit()
    return {"message": "Added to cart"}


@router.put("/{item_id}")
def update_qty(item_id: int, data: UpdateQty, db: Session = Depends(get_db),
               current_user: models.User = Depends(get_current_user)):
    item = db.query(models.CartItem).filter(
        models.CartItem.id      == item_id,
        models.CartItem.user_id == current_user.id,
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    if data.quantity <= 0:
        db.delete(item)
    else:
        item.quantity = data.quantity
    db.commit()
    return {"message": "Updated"}


@router.delete("/{item_id}", status_code=204)
def remove_item(item_id: int, db: Session = Depends(get_db),
                current_user: models.User = Depends(get_current_user)):
    item = db.query(models.CartItem).filter(
        models.CartItem.id      == item_id,
        models.CartItem.user_id == current_user.id,
    ).first()
    if not item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    db.delete(item)
    db.commit()


@router.delete("/", status_code=204)
def clear_cart(db: Session = Depends(get_db),
               current_user: models.User = Depends(get_current_user)):
    db.query(models.CartItem).filter(
        models.CartItem.user_id == current_user.id
    ).delete()
    db.commit()
