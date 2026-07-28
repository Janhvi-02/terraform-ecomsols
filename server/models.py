"""
DB: ecomsols (PostgreSQL on AWS RDS)

Tables
------
  users          – user metadata (one row per registered user)
  products       – inventory / product catalogue (all products)
  cart_items     – per-user cart (many rows per user)
  orders         – order metadata (one row per order, per user)
  order_items    – line items inside each order
"""
from sqlalchemy import (
    Column, Integer, String, Float, Boolean,
    ForeignKey, DateTime, Text, Numeric
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from server.database import Base


# ── Table 1: users ────────────────────────────────────────────────────────────
class User(Base):
    """
    User metadata table.

    CREATE TABLE users (
        id              SERIAL PRIMARY KEY,
        email           VARCHAR(255) UNIQUE NOT NULL,
        full_name       VARCHAR(255) NOT NULL,
        hashed_password VARCHAR(255) NOT NULL,
        phone           VARCHAR(20),
        address         TEXT,
        is_active       BOOLEAN DEFAULT TRUE,
        is_admin        BOOLEAN DEFAULT FALSE,
        created_at      TIMESTAMPTZ DEFAULT NOW(),
        updated_at      TIMESTAMPTZ
    );
    """
    __tablename__ = "users"

    id              = Column(Integer,      primary_key=True, index=True)
    email           = Column(String(255),  unique=True, index=True, nullable=False)
    full_name       = Column(String(255),  nullable=False)
    hashed_password = Column(String(255),  nullable=False)
    phone           = Column(String(20),   nullable=True)
    address         = Column(Text,         nullable=True)
    is_active       = Column(Boolean,      default=True)
    is_admin        = Column(Boolean,      default=False)
    created_at      = Column(DateTime(timezone=True), server_default=func.now())
    updated_at      = Column(DateTime(timezone=True), onupdate=func.now())

    orders     = relationship("Order",    back_populates="user", cascade="all, delete-orphan")
    cart_items = relationship("CartItem", back_populates="user", cascade="all, delete-orphan")


# ── Table 2: products (inventory) ─────────────────────────────────────────────
class Product(Base):
    """
    Inventory / product catalogue — shared across all users.

    Image files live in S3:
        s3://ecomsols-images/products/{category_slug}/{product_id}.jpg

    image_key stores only the S3 key (not full URL).
    The full CDN/presigned URL is generated at read time.

    CREATE TABLE products (
        id            SERIAL PRIMARY KEY,
        name          VARCHAR(255) NOT NULL,
        description   TEXT,
        price         NUMERIC(10,2) NOT NULL,
        category      VARCHAR(100),
        image_key     VARCHAR(500),        -- S3 key e.g. products/electronics/42.jpg
        stock         INTEGER DEFAULT 0,
        rating        NUMERIC(3,1) DEFAULT 4.0,
        reviews_count INTEGER DEFAULT 0,
        is_active     BOOLEAN DEFAULT TRUE,
        created_at    TIMESTAMPTZ DEFAULT NOW(),
        updated_at    TIMESTAMPTZ
    );
    """
    __tablename__ = "products"

    id            = Column(Integer,       primary_key=True, index=True)
    name          = Column(String(255),   nullable=False)
    description   = Column(Text,          nullable=True)
    price         = Column(Numeric(10, 2), nullable=False)
    category      = Column(String(100),   nullable=True, index=True)
    image_key     = Column(String(500),   nullable=True)   # S3 object key
    stock         = Column(Integer,       default=0)
    rating        = Column(Numeric(3, 1), default=4.0)
    reviews_count = Column(Integer,       default=0)
    is_active     = Column(Boolean,       default=True)
    created_at    = Column(DateTime(timezone=True), server_default=func.now())
    updated_at    = Column(DateTime(timezone=True), onupdate=func.now())

    cart_items  = relationship("CartItem",  back_populates="product")
    order_items = relationship("OrderItem", back_populates="product")


# ── Table 3: cart_items (per-user) ────────────────────────────────────────────
class CartItem(Base):
    """
    Per-user cart. Each row = one product in one user's cart.
    Cart is cleared automatically when an order is placed.

    CREATE TABLE cart_items (
        id         SERIAL PRIMARY KEY,
        user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
        quantity   INTEGER NOT NULL DEFAULT 1,
        added_at   TIMESTAMPTZ DEFAULT NOW(),
        UNIQUE(user_id, product_id)
    );
    """
    __tablename__ = "cart_items"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id",    ondelete="CASCADE"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    quantity   = Column(Integer, default=1, nullable=False)
    added_at   = Column(DateTime(timezone=True), server_default=func.now())

    user    = relationship("User",    back_populates="cart_items")
    product = relationship("Product", back_populates="cart_items")


# ── Table 4: orders (per-user order metadata) ─────────────────────────────────
class Order(Base):
    """
    Order metadata — one row per placed order.

    CREATE TABLE orders (
        id               SERIAL PRIMARY KEY,
        user_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        status           VARCHAR(50) DEFAULT 'confirmed',
        total_amount     NUMERIC(10,2) NOT NULL,
        shipping_address TEXT NOT NULL,
        created_at       TIMESTAMPTZ DEFAULT NOW(),
        updated_at       TIMESTAMPTZ
    );

    status values: confirmed | processing | shipped | delivered | cancelled
    """
    __tablename__ = "orders"

    id               = Column(Integer,        primary_key=True, index=True)
    user_id          = Column(Integer,        ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status           = Column(String(50),     default="confirmed", nullable=False)
    total_amount     = Column(Numeric(10, 2), nullable=False)
    shipping_address = Column(Text,           nullable=False)
    created_at       = Column(DateTime(timezone=True), server_default=func.now())
    updated_at       = Column(DateTime(timezone=True), onupdate=func.now())

    user  = relationship("User",      back_populates="orders")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")


# ── Table 5: order_items (line items) ─────────────────────────────────────────
class OrderItem(Base):
    """
    Line items inside each order. Stores price_at_purchase so price changes
    don't affect historical order totals.

    CREATE TABLE order_items (
        id                SERIAL PRIMARY KEY,
        order_id          INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
        product_id        INTEGER REFERENCES products(id) ON DELETE SET NULL,
        product_name      VARCHAR(255) NOT NULL,   -- snapshot at time of purchase
        quantity          INTEGER NOT NULL,
        price_at_purchase NUMERIC(10,2) NOT NULL
    );
    """
    __tablename__ = "order_items"

    id                = Column(Integer,        primary_key=True, index=True)
    order_id          = Column(Integer,        ForeignKey("orders.id",   ondelete="CASCADE"),  nullable=False)
    product_id        = Column(Integer,        ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    product_name      = Column(String(255),    nullable=False)   # snapshot
    quantity          = Column(Integer,        nullable=False)
    price_at_purchase = Column(Numeric(10, 2), nullable=False)

    order   = relationship("Order",   back_populates="items")
    product = relationship("Product", back_populates="order_items")
