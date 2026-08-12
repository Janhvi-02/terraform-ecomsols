from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Optional

import boto3
from botocore.exceptions import ClientError
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")

AWS_REGION = os.getenv("AWS_REGION", "ap-southeast-1").strip()
AWS_S3_BUCKET = (os.getenv("AWS_S3_BUCKET") or "").strip()
CDN_URL = (os.getenv("CDN_URL") or "").strip()

AWS_ACCESS_KEY_ID = (os.getenv("AWS_ACCESS_KEY_ID") or "").strip()
AWS_SECRET_ACCESS_KEY = (os.getenv("AWS_SECRET_ACCESS_KEY") or "").strip()

if not AWS_S3_BUCKET:
    raise RuntimeError("AWS_S3_BUCKET is not set (add to `server/.env`).")


_CATEGORY_SLUGS = {
    "Electronics": "electronics",
    "Fashion": "fashion",
    "Home & Kitchen": "home-kitchen",
    "Beauty & Health": "beauty-health",
    "Sports & Outdoors": "sports-outdoors",
}


def category_slug(category: Optional[str]) -> str:
    """
    Normalize category into the slug used in the S3 key:
    products/{category_slug}/{product_id}.jpg
    """
    if not category:
        return "uncategorized"

    category = category.strip()
    if category in _CATEGORY_SLUGS:
        return _CATEGORY_SLUGS[category]

    # Fallback: generic slugging for any category text.
    slug = category.lower()
    slug = slug.replace("&", "and")
    slug = re.sub(r"[^a-z0-9]+", "-", slug).strip("-")
    return slug or "uncategorized"


def build_product_image_key(*, product_id: int, category: Optional[str]) -> str:
    return f"products/{category_slug(category)}/{product_id}.jpg"


def image_url(image_key: Optional[str]) -> Optional[str]:
    """
    Resolve a DB-stored S3 key into a full URL.
    - If CDN_URL is set: return {CDN_URL}/{image_key}
    - Else: return public S3 URL for the configured bucket/region
    """
    if not image_key:
        return None

    image_key = image_key.lstrip("/")
    if CDN_URL:
        return f"{CDN_URL.rstrip('/')}/{image_key}"

    return f"https://{AWS_S3_BUCKET}.s3.{AWS_REGION}.amazonaws.com/{image_key}"


def _s3_client():
    if AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY:
        return boto3.client(
            "s3",
            region_name=AWS_REGION,
            aws_access_key_id=AWS_ACCESS_KEY_ID,
            aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
        )

    # Fallback to whatever credentials are available in environment/instance profile.
    return boto3.client("s3", region_name=AWS_REGION)


def upload_product_image(
    *,
    product_id: int,
    category: Optional[str],
    file_bytes: bytes,
    content_type: Optional[str] = None,
) -> str:
    """
    Upload a product image to:
      products/{category_slug}/{product_id}.jpg
    Returns the stored S3 key (to be saved as `products.image_key`).
    """
    key = build_product_image_key(product_id=product_id, category=category)

    # We store as .jpg per convention, even if the uploaded name/type isn't perfect.
    # S3 will serve whatever bytes we upload; `image_url()` decides the URL only.
    ctype = content_type or "image/jpeg"
    if ctype not in {"image/jpeg", "image/jpg"}:
        ctype = "image/jpeg"

    client = _s3_client()

    try:
        client.put_object(
            Bucket=AWS_S3_BUCKET,
            Key=key,
            Body=file_bytes,
            ContentType=ctype,
        )
    except ClientError as e:
        raise RuntimeError(f"S3 upload failed: {e}") from e

    return key

