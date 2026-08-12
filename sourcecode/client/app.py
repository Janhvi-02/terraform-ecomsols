import os
from pathlib import Path
import requests
from flask import (Flask, render_template, request, session, redirect, url_for, flash)
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env")

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-in-production")

API = "http://localhost:8000/api"


# ── Helpers ───────────────────────────────────────────────────────────────────
def api(method: str, path: str, **kwargs):
    headers = kwargs.pop("headers", {})
    if session.get("token"):
        headers["Authorization"] = f"Bearer {session['token']}"
    try:
        r = requests.request(method, f"{API}{path}",
                             headers=headers, timeout=10, **kwargs)
        return r
    except requests.exceptions.ConnectionError:
        return None


def safe_json(r):
    if r is None:
        return {}
    try:
        return r.json()
    except Exception:
        return {}


def sanitize_orders(orders):
    """Force all numeric fields to float so Jinja2 format filter works."""
    result = []
    for o in orders:
        o["total_amount"] = float(o.get("total_amount", 0))
        items = []
        for item in o.get("items", []):
            item["price_at_purchase"] = float(item.get("price_at_purchase", 0))
            item["quantity"]          = int(item.get("quantity", 0))
            items.append(item)
        o["items"] = items
        result.append(o)
    return result


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("token"):
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


# ── Auth ──────────────────────────────────────────────────────────────────────
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        r = api("POST", "/auth/register", json={
            "email":     request.form["email"],
            "full_name": request.form["full_name"],
            "password":  request.form["password"],
            "phone":     request.form.get("phone", ""),
            "address":   request.form.get("address", ""),
        })
        if r is None:
            flash("Cannot reach the backend server.", "error")
        elif r.status_code == 201:
            d = safe_json(r)
            session["token"]     = d["access_token"]
            session["user_name"] = d["user"]["full_name"]
            session["user_id"]   = d["user"]["id"]
            session["is_admin"]  = d["user"]["is_admin"]
            flash(f"Welcome, {d['user']['full_name']}!", "success")
            return redirect(url_for("index"))
        else:
            d = safe_json(r)
            flash(d.get("detail", f"Registration failed (HTTP {r.status_code})."), "error")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        r = api("POST", "/auth/login", data={
            "username": request.form["email"],
            "password": request.form["password"],
        })
        if r is None:
            flash("Cannot reach the backend server.", "error")
        elif r.status_code == 200:
            d = safe_json(r)
            session["token"]     = d["access_token"]
            session["user_name"] = d["user"]["full_name"]
            session["user_id"]   = d["user"]["id"]
            session["is_admin"]  = d["user"]["is_admin"]
            flash(f"Welcome back, {d['user']['full_name']}!", "success")
            return redirect(url_for("index"))
        else:
            d = safe_json(r)
            flash(d.get("detail", "Invalid email or password."), "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "success")
    return redirect(url_for("index"))


# ── Shop ──────────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    r = api("GET", "/products/", params={"limit": 8})
    products = safe_json(r) if r and r.ok else []
    if not isinstance(products, list):
        products = []
    return render_template("index.html", products=products)


@app.route("/products")
def products():
    params = {k: v for k, v in request.args.items() if v}
    r = api("GET", "/products/", params=params)
    items = safe_json(r) if r and r.ok else []
    if not isinstance(items, list):
        items = []
    return render_template("products.html", products=items,
                           search=request.args.get("search", ""),
                           category=request.args.get("category", ""))


@app.route("/products/<int:pid>")
def product_detail(pid):
    r = api("GET", f"/products/{pid}")
    if not r or r.status_code == 404:
        flash("Product not found.", "error")
        return redirect(url_for("products"))
    return render_template("product_detail.html", product=safe_json(r))


# ── Admin (Products) ────────────────────────────────────────────────────────
@app.route("/admin/add-product", methods=["GET", "POST"])
@login_required
def admin_add_product():
    if not session.get("is_admin"):
        flash("Admin access required.", "error")
        return redirect(url_for("index"))

    categories = ['Electronics','Fashion','Home & Kitchen','Beauty & Health','Sports & Outdoors']

    if request.method == "POST":
        name        = request.form.get("name", "").strip()
        price_raw   = request.form.get("price", "").strip()
        stock_raw   = request.form.get("stock", "").strip()
        category    = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()

        try:
            price = float(price_raw)
        except Exception:
            flash("Please enter a valid price.", "error")
            return render_template("admin_add_product.html", categories=categories)

        try:
            stock = int(stock_raw)
        except Exception:
            flash("Please enter a valid stock value.", "error")
            return render_template("admin_add_product.html", categories=categories)

        if stock < 1:
            flash("Stock must be at least 1.", "error")
            return render_template("admin_add_product.html", categories=categories)

        if not name:
            flash("Please enter a product name.", "error")
            return render_template("admin_add_product.html", categories=categories)

        image_file = request.files.get("image")
        if not image_file or not image_file.filename:
            flash("Please upload a product image.", "error")
            return render_template("admin_add_product.html", categories=categories)

        image_bytes = image_file.read()
        content_type = image_file.mimetype or "image/jpeg"

        # FastAPI expects multipart/form-data: form fields + file.
        data = {
            "name": name,
            "price": price,
            "stock": stock,
            "category": category,
            "description": description,
        }
        files = {
            "image": (image_file.filename, image_bytes, content_type),
        }

        r = api("POST", "/products/", data=data, files=files)
        if r and r.ok:
            flash("Product added successfully.", "success")
            return redirect(url_for("products"))

        d = safe_json(r)
        detail = d.get("detail") if isinstance(d, dict) else None
        if not detail and r is not None:
            # If backend didn't return JSON, show a snippet of the raw response.
            detail = (getattr(r, "text", "") or "").strip()[:300]
        flash(detail or "Could not add product.", "error")
        return render_template("admin_add_product.html", categories=categories)

    return render_template("admin_add_product.html", categories=categories)


# ── Cart ──────────────────────────────────────────────────────────────────────
@app.route("/cart")
@login_required
def cart():
    r = api("GET", "/cart/")
    items = safe_json(r) if r and r.ok else []
    if not isinstance(items, list):
        items = []
    total = sum(float(i["product"]["price"]) * int(i["quantity"]) for i in items)
    return render_template("cart.html", items=items, total=total)


@app.route("/cart/add/<int:pid>", methods=["POST"])
@login_required
def cart_add(pid):
    qty = int(request.form.get("quantity", 1))
    r   = api("POST", "/cart/", json={"product_id": pid, "quantity": qty})
    if r and r.ok:
        flash("Added to cart.", "success")
    else:
        d = safe_json(r)
        flash(d.get("detail", "Could not add to cart."), "error")
    return redirect(request.referrer or url_for("products"))


@app.route("/cart/update/<int:item_id>", methods=["POST"])
@login_required
def cart_update(item_id):
    qty = int(request.form.get("quantity", 1))
    if qty <= 0:
        api("DELETE", f"/cart/{item_id}")
    else:
        api("PUT", f"/cart/{item_id}", json={"quantity": qty})
    return redirect(url_for("cart"))


@app.route("/cart/remove/<int:item_id>", methods=["POST"])
@login_required
def cart_remove(item_id):
    api("DELETE", f"/cart/{item_id}")
    flash("Item removed.", "success")
    return redirect(url_for("cart"))


# ── Orders ────────────────────────────────────────────────────────────────────
@app.route("/orders")
@login_required
def orders():
    r = api("GET", "/orders/")
    order_list = safe_json(r) if r and r.ok else []
    if not isinstance(order_list, list):
        order_list = []
    
    # Force all numbers to float/int directly here
    for o in order_list:
        o["total_amount"] = float(o.get("total_amount") or 0)
        for item in o.get("items", []):
            item["price_at_purchase"] = float(item.get("price_at_purchase") or 0)
            item["quantity"] = int(item.get("quantity") or 0)
    
    return render_template("orders.html", orders=order_list)


@app.route("/orders/place", methods=["POST"])
@login_required
def place_order():
    address = request.form.get("shipping_address", "").strip()
    if not address:
        flash("Please enter a shipping address.", "error")
        return redirect(url_for("cart"))
    r = api("GET", "/cart/")
    cart_items = safe_json(r) if r and r.ok else []
    if not isinstance(cart_items, list) or not cart_items:
        flash("Your cart is empty.", "error")
        return redirect(url_for("cart"))
    items = [{"product_id": i["product_id"], "quantity": i["quantity"]}
             for i in cart_items]
    r2 = api("POST", "/orders/", json={"items": items, "shipping_address": address})
    if r2 and r2.ok:
        d = safe_json(r2)
        flash(f"Order #{d.get('order_id', '')} confirmed!", "success")
        return redirect(url_for("orders"))
    d = safe_json(r2)
    flash(d.get("detail", "Order failed."), "error")
    return redirect(url_for("cart"))


@app.route("/orders/buy-now/<int:pid>", methods=["POST"])
@login_required
def buy_now(pid):
    address = request.form.get("shipping_address", "").strip()
    qty     = int(request.form.get("quantity", 1))
    if not address:
        flash("Please enter a shipping address.", "error")
        return redirect(url_for("product_detail", pid=pid))
    r = api("POST", "/orders/buy-now", json={
        "items": [{"product_id": pid, "quantity": qty}],
        "shipping_address": address,
    })
    if r and r.ok:
        d = safe_json(r)
        flash(f"Order #{d.get('order_id', '')} placed!", "success")
        return redirect(url_for("orders"))
    d = safe_json(r)
    flash(d.get("detail", "Order failed."), "error")
    return redirect(url_for("product_detail", pid=pid))


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(debug=True, port=port)
