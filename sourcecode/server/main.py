import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from server.database import engine, Base
from server import auth, products, cart, orders

app = FastAPI(title="Ecomsols API", version="1.0.0")

# ── CORS — Flask frontend on :5000 ────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://10.0.11.206:5000", "http://127.0.0.1:5000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Auto-create all tables on startup ─────────────────────────────────────────
Base.metadata.create_all(bind=engine)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router,     prefix="/api/auth",     tags=["auth"])
app.include_router(products.router, prefix="/api/products", tags=["products"])
app.include_router(cart.router,     prefix="/api/cart",     tags=["cart"])
app.include_router(orders.router,   prefix="/api/orders",   tags=["orders"])


@app.get("/api/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run("server.main:app", host="0.0.0.0", port=8000, reload=True)
