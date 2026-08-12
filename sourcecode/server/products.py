from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from server.database import get_db
from server import models
from server.s3 import image_url, upload_product_image
from server.auth import require_admin

router = APIRouter()


# ── Schemas ───────────────────────────────────────────────────────────────────
class ProductOut(BaseModel):
    id:            int
    name:          str
    description:   Optional[str]
    price:         float
    category:      Optional[str]
    image_url:     Optional[str]   # resolved URL, not raw S3 key
    stock:         int
    rating:        float
    reviews_count: int
    is_active:     bool

    class Config:
        from_attributes = True


def _to_out(p: models.Product) -> dict:
    return {
        "id":            p.id,
        "name":          p.name,
        "description":   p.description,
        "price":         float(p.price),
        "category":      p.category,
        "image_url":     image_url(p.image_key),   # key → URL here
        "stock":         p.stock,
        "rating":        float(p.rating),
        "reviews_count": p.reviews_count,
        "is_active":     p.is_active,
    }


# ── Routes ────────────────────────────────────────────────────────────────────
@router.get("/", response_model=List[ProductOut])
def list_products(
    category: Optional[str] = Query(None),
    search:   Optional[str] = Query(None),
    skip:     int = Query(0, ge=0),
    limit:    int = Query(50, ge=1, le=200),
    db:       Session = Depends(get_db),
):
    q = db.query(models.Product).filter(models.Product.is_active == True)
    if category:
        q = q.filter(models.Product.category == category)
    if search:
        q = q.filter(models.Product.name.ilike(f"%{search}%"))
    return [_to_out(p) for p in q.offset(skip).limit(limit).all()]


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    p = db.query(models.Product).filter(
        models.Product.id == product_id,
        models.Product.is_active == True,
    ).first()
    if not p:
        raise HTTPException(status_code=404, detail="Product not found")
    return _to_out(p)


@router.post("/", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
async def create_product(
    name: str = Form(...),
    price: float = Form(...),
    stock: int = Form(...),
    category: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: models.User = Depends(require_admin),
):
    """
    Admin-only product creation.

    - Inserts the product row first to obtain sequential `id`
    - Uploads image to S3 using products/{category_slug}/{product_id}.jpg
    - Updates `image_key` in RDS
    """
    name = name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Product name is required")
    if price <= 0:
        raise HTTPException(status_code=400, detail="Price must be greater than 0")
    if stock < 1:
        raise HTTPException(status_code=400, detail="Stock must be at least 1")

    # Create the DB row first to get sequential product id.
    product = models.Product(
        name=name,
        price=price,
        stock=stock,
        category=category.strip() if category else None,
        description=description.strip() if description else None,
        is_active=True,
    )

    try:
        db.add(product)
        db.flush()  # populate product.id without committing yet

        image_bytes = await image.read()
        if not image_bytes:
            raise HTTPException(status_code=400, detail="Image file is empty")
        if len(image_bytes) > 2 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Image must be <= 2MB")

        key = upload_product_image(
            product_id=product.id,
            category=product.category,
            file_bytes=image_bytes,
            content_type=image.content_type,
        )

        product.image_key = key
        db.commit()
        db.refresh(product)
        return _to_out(product)
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Product creation failed: {str(e)}")
