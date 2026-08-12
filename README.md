# Ecomsols

Full-stack e-commerce application with a FastAPI backend and a Flask frontend.

## Repository Layout

```
.
├── iac/                   Terraform infrastructure code
│   ├── ENV/
│   └── Modules/
└── sourcecode/            Application source code
    ├── requirements.txt   Python dependencies for both backend and frontend
    ├── client/            Flask frontend
    │   ├── app.py
    │   ├── asgi.py
    │   ├── static/
    │   └── templates/
    └── server/            FastAPI backend
        ├── __init__.py
        ├── main.py
        ├── auth.py
        ├── products.py
        ├── cart.py
        ├── orders.py
        ├── s3.py
        ├── database.py
        └── models.py
```

## What changed from the old README

- The app uses a single shared `sourcecode/requirements.txt` rather than separate `requirements.txt` files under `client/` and `server/`.
- The backend is in `sourcecode/server/`, not `server/` at the repository root.
- There is no `server/seed.py` or `server/.env.example` file in this repository.
- The frontend currently uses a hardcoded backend API URL in `sourcecode/client/app.py`: `http://localhost:8000/api`.

## App overview

- `sourcecode/server/` is a FastAPI backend exposing `/api/*` endpoints.
- `sourcecode/client/` is a Flask frontend served by `uvicorn` via `a2wsgi`.
- `sourcecode/server/database.py` reads `DATABASE_URL` from `sourcecode/server/.env`.
- `sourcecode/server/s3.py` reads AWS/S3 settings from `sourcecode/server/.env`.
- Database tables are created automatically by SQLAlchemy on startup.

## Environment configuration

Create `sourcecode/server/.env` with:

```env
DATABASE_URL=postgresql://ecomsols_user:YOUR_PASSWORD@YOUR_RDS_HOST:5432/ecomsols
SECRET_KEY=replace-with-a-secure-secret
ACCESS_TOKEN_EXPIRE_MINUTES=1440
AWS_REGION=ap-southeast-1
AWS_S3_BUCKET=ecomsols-images
AWS_ACCESS_KEY_ID=YOUR_KEY_ID
AWS_SECRET_ACCESS_KEY=YOUR_SECRET_KEY
CDN_URL=
```

Create `sourcecode/client/.env` with:

```env
FLASK_SECRET_KEY=replace-with-a-secure-secret
```

> Note: `sourcecode/client/app.py` currently uses the constant `API = "http://localhost:8000/api"` and does not read a backend URL from `.env`.

## Install dependencies

```powershell
cd sourcecode
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run the application

### Backend

```powershell
cd sourcecode
.venv\Scripts\python.exe -m uvicorn server.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend

```powershell
cd sourcecode\client
..\.venv\Scripts\python.exe -m uvicorn asgi:application --host 0.0.0.0 --port 5000 --reload
```

Open `http://localhost:5000` in your browser.
FastAPI docs are available at `http://localhost:8000/docs`.

## Database

- The schema is defined in `sourcecode/server/models.py`.
- Tables are auto-created by `Base.metadata.create_all(bind=engine)` in `sourcecode/server/main.py`.
- Main tables:
  - `users`
  - `products`
  - `cart_items`
  - `orders`
  - `order_items`

## API Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST   | `/api/auth/register` | — | Register a new user |
| POST   | `/api/auth/login` | — | Login and receive JWT |
| GET    | `/api/auth/me` | ✓ | Get current user |
| GET    | `/api/products/` | — | List products |
| GET    | `/api/products/{id}` | — | Get product details |
| POST   | `/api/products/` | ✓ | Create product (admin only, multipart/form-data) |
| GET    | `/api/cart/` | ✓ | Get current cart |
| POST   | `/api/cart/` | ✓ | Add item to cart |
| PUT    | `/api/cart/{id}` | ✓ | Update cart item quantity |
| DELETE | `/api/cart/{id}` | ✓ | Remove a cart item |
| DELETE | `/api/cart/` | ✓ | Clear cart |
| POST   | `/api/orders/` | ✓ | Place order and clear cart |
| POST   | `/api/orders/buy-now` | ✓ | Place order without clearing cart |
| GET    | `/api/orders/` | ✓ | List user orders |
| GET    | `/api/orders/{id}` | ✓ | Get single order |
| GET    | `/api/health` | — | Health check |

## S3 image handling

- Product images are stored using keys like `products/{category_slug}/{product_id}.jpg`.
- URL resolution is handled in `sourcecode/server/s3.py`.
- If `CDN_URL` is set, the app returns `{CDN_URL}/{image_key}`.
- Otherwise it returns the public S3 URL for the configured bucket and region.

## Notes

- There is no seed script included in this repository.
- Product creation can be performed via the admin product creation endpoint or by inserting products directly into the database.
- The hardcoded admin login shortcut in `sourcecode/server/auth.py` is `admin@ecomsols.com` / `admin@123456`, but the user row must exist in the database and have `is_admin=True`.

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
