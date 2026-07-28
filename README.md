# ecomsols
# Ecomsols

Full-stack e-commerce app.

```
client/   Flask frontend  (Jinja2 templates + CSS)  → uvicorn port 5000
server/   FastAPI backend (REST API)                 → uvicorn port 8000
Database  AWS RDS PostgreSQL (dbname: ecomsols)
Storage   AWS S3           (bucket: ecomsols-images)
```

---

## Directory Structure

```
Ecomsols_final/
├── .gitignore
├── README.md
│
├── server/                      FastAPI backend
│   ├── __init__.py
│   ├── main.py                  App factory, CORS, router registration
│   ├── database.py              SQLAlchemy engine + get_db()
│   ├── models.py                ORM models for all 5 tables
│   ├── auth.py                  Register / login / JWT helpers
│   ├── products.py              Product listing + detail endpoints
│   ├── cart.py                  Cart CRUD endpoints
│   ├── orders.py                Order placement + history endpoints
│   ├── s3.py                    S3 image URL helpers + upload/delete
│   ├── seed.py                  Seeds 40 products into the database
│   ├── requirements.txt
│   └── .env.example
│
└── client/                      Flask frontend
    ├── app.py                   All Flask routes (proxies FastAPI)
    ├── asgi.py                  uvicorn entry point (WSGI→ASGI bridge)
    ├── requirements.txt
    ├── .env.example
    ├── static/
    │   └── style.css
    └── templates/
        ├── base.html            Shared layout + navbar
        ├── index.html           Homepage (featured products)
        ├── products.html        Product listing + search
        ├── product_detail.html  Single product + add to cart + buy now
        ├── cart.html            Cart + place order
        ├── orders.html          Order history
        ├── login.html
        └── register.html
```

---

## Database Schema (RDS PostgreSQL — dbname: ecomsols)

### Table 1: users
```sql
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
```

### Table 2: products (inventory)
```sql
CREATE TABLE products (
    id            SERIAL PRIMARY KEY,
    name          VARCHAR(255) NOT NULL,
    description   TEXT,
    price         NUMERIC(10,2) NOT NULL,
    category      VARCHAR(100),
    image_key     VARCHAR(500),          -- S3 object key, NOT a URL
    stock         INTEGER DEFAULT 0,
    rating        NUMERIC(3,1) DEFAULT 4.0,
    reviews_count INTEGER DEFAULT 0,
    is_active     BOOLEAN DEFAULT TRUE,
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    updated_at    TIMESTAMPTZ
);

CREATE INDEX idx_products_category ON products(category);
```

### Table 3: cart_items (per-user cart)
```sql
CREATE TABLE cart_items (
    id         SERIAL PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    quantity   INTEGER NOT NULL DEFAULT 1,
    added_at   TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(user_id, product_id)
);
```

### Table 4: orders (per-user order metadata)
```sql
CREATE TABLE orders (
    id               SERIAL PRIMARY KEY,
    user_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status           VARCHAR(50) NOT NULL DEFAULT 'confirmed',
    total_amount     NUMERIC(10,2) NOT NULL,
    shipping_address TEXT NOT NULL,
    created_at       TIMESTAMPTZ DEFAULT NOW(),
    updated_at       TIMESTAMPTZ
);

-- status values: confirmed | processing | shipped | delivered | cancelled
```

### Table 5: order_items (line items)
```sql
CREATE TABLE order_items (
    id                SERIAL PRIMARY KEY,
    order_id          INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id        INTEGER REFERENCES products(id) ON DELETE SET NULL,
    product_name      VARCHAR(255) NOT NULL,   -- snapshot at time of purchase
    quantity          INTEGER NOT NULL,
    price_at_purchase NUMERIC(10,2) NOT NULL
);
```

> Tables are auto-created by SQLAlchemy on first server startup via
> `Base.metadata.create_all(bind=engine)` in `server/main.py`.
> You do not need to run the SQL above manually.

---

## S3 Image Conventions

**Bucket:** `ecomsols-images`
**Region:** `ap-southeast-1`

### Key format
```
products/{category_slug}/{product_id}.jpg
```

### Category slug mapping
| Category         | Slug              |
|-----------------|-------------------|
| Electronics      | `electronics`     |
| Fashion          | `fashion`         |
| Home & Kitchen   | `home-kitchen`    |
| Beauty & Health  | `beauty-health`   |
| Sports & Outdoors| `sports-outdoors` |

### Examples
```
products/electronics/1.jpg
products/electronics/2.jpg
products/fashion/9.jpg
products/home-kitchen/17.jpg
products/beauty-health/25.jpg
products/sports-outdoors/33.jpg
```

### Rules
- Format: **JPEG** (`.jpg`) only
- Dimensions: minimum **800 × 800 px**, square or 4:3 recommended
- Max size: **2 MB** per image
- One image per product (keyed by product ID)
- To update: re-upload to the same key (S3 overwrites)
- `image_key` in the DB stores the key only (e.g. `products/electronics/1.jpg`)
- The full URL is resolved at read time in `server/s3.py → image_url()`

### URL resolution (server/s3.py)
```
If CDN_URL is set   → https://cdn.ecomsols.com/products/electronics/1.jpg
Otherwise           → https://ecomsols-images.s3.ap-southeast-1.amazonaws.com/products/electronics/1.jpg
```

### Upload a product image (Python)
```python
from server.s3 import upload_product_image
key = upload_product_image(product_id=1, category="Electronics", file_bytes=open("img.jpg","rb").read())
# key = "products/electronics/1.jpg"  — store this in products.image_key
```

---

## Setup & Running

### 1. Create the RDS database
```sql
-- Connect to your RDS instance as master user, then:
CREATE DATABASE ecomsols;
CREATE USER ecomsols_user WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE ecomsols TO ecomsols_user;
```

### 2. Configure environment

**server/.env**
```env
DATABASE_URL=postgresql://ecomsols_user:YOUR_PASSWORD@YOUR_RDS_HOST:5432/ecomsols
SECRET_KEY=run-python-c-import-secrets-print-secrets.token_hex-32
ACCESS_TOKEN_EXPIRE_MINUTES=1440
AWS_REGION=ap-southeast-1
AWS_S3_BUCKET=ecomsols-images
AWS_ACCESS_KEY_ID=YOUR_KEY_ID
AWS_SECRET_ACCESS_KEY=YOUR_SECRET_KEY
CDN_URL=
```

**client/.env**
```env
FLASK_SECRET_KEY=run-python-c-import-secrets-print-secrets.token_hex-32
API_BASE_URL=http://localhost:8000/api
PORT=5000
```

### 3. Install dependencies

```powershell
# Backend venv
cd server
python -m venv venv_server
.\venv_server\Scripts\pip install -r requirements.txt

# Frontend venv
cd ..\client
python -m venv venv_client
.\venv_client\Scripts\pip install -r requirements.txt
```

### 4. Seed the database (first run only)

```powershell
cd server
.\venv_server\Scripts\python.exe -m server.seed
```

### 5. Run

**Terminal 1 — Backend (FastAPI on :8000)**
```powershell
cd server
.\venv_server\Scripts\python.exe -m uvicorn server.main:app --host 0.0.0.0 --port 8000 --reload
```

**Terminal 2 — Frontend (Flask on :5000)**
```powershell
cd client
.\venv_client\Scripts\python.exe -m uvicorn asgi:application --host 0.0.0.0 --port 5000 --reload
```

Open **http://localhost:5000**

FastAPI docs: **http://localhost:8000/docs**

---

## API Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/auth/register` | — | Register, returns JWT |
| POST | `/api/auth/login` | — | Login, returns JWT |
| GET  | `/api/auth/me` | ✓ | Current user |
| GET  | `/api/products/` | — | List + search + filter |
| GET  | `/api/products/{id}` | — | Single product |
| GET  | `/api/cart/` | ✓ | Get cart |
| POST | `/api/cart/` | ✓ | Add item |
| PUT  | `/api/cart/{id}` | ✓ | Update quantity |
| DELETE | `/api/cart/{id}` | ✓ | Remove item |
| DELETE | `/api/cart/` | ✓ | Clear cart |
| POST | `/api/orders/` | ✓ | Place order (clears cart) |
| POST | `/api/orders/buy-now` | ✓ | Buy now (no cart) |
| GET  | `/api/orders/` | ✓ | My orders |
| GET  | `/api/orders/{id}` | ✓ | Single order |
| GET  | `/api/health` | — | Health check |
