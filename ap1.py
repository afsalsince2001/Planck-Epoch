import os
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, session, flash, render_template_string
from flask_sqlalchemy import SQLAlchemy
from werkzeug.exceptions import HTTPException
from werkzeug.security import generate_password_hash, check_password_hash

BASE_DIR = Path(__file__).parent
TEMPLATES_DIR = BASE_DIR / "templates"

# ---------------- App setup ----------------
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "secret-key-dev")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///store.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    approved = db.Column(db.Boolean, default=True)
    banned = db.Column(db.Boolean, default=False)

    orders = db.relationship("Order", backref="user", lazy=True)
    cart_items = db.relationship("CartItem", backref="user", lazy=True)

    def to_dict(self):
        return {"id": self.id, "username": self.username, "role": self.role, "approved": self.approved, "banned": self.banned}


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)
    stock = db.Column(db.Integer, nullable=False)
    merchant = db.Column(db.String(50), nullable=True)  # username

    def to_dict(self):
        return {"id": self.id, "name": self.name, "price": self.price, "stock": self.stock, "merchant": self.merchant}


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    items = db.relationship("OrderItem", backref="order", lazy=True)


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)

    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)

    product = db.relationship("Product")


class CartItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, default=1)

    product = db.relationship("Product")

# ---------------- Utility / helpers ---------------- #

def ensure_templates():
    TEMPLATES_DIR.mkdir(exist_ok=True)

    base_html = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{% block title %}Store{% endblock %}</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
  </head>
  <body>
    <nav class="navbar navbar-expand-lg navbar-light bg-light mb-4">
      <div class="container-fluid">
        <a class="navbar-brand" href="{{ url_for('index') }}">MiniStore</a>
        <div class="collapse navbar-collapse">
          <ul class="navbar-nav me-auto mb-2 mb-lg-0">
            {% if user %}
              {% if user.role == 'user' %}
                <li class="nav-item"><a class="nav-link" href="{{ url_for('view_products') }}">Products</a></li>
                <li class="nav-item"><a class="nav-link" href="{{ url_for('view_cart') }}">Cart</a></li>
                <li class="nav-item"><a class="nav-link" href="{{ url_for('order_history') }}">Orders</a></li>
              {% elif user.role == 'merchant' %}
                <li class="nav-item"><a class="nav-link" href="{{ url_for('merchant_products') }}">My Products</a></li>
                <li class="nav-item"><a class="nav-link" href="{{ url_for('merchant_orders') }}">My Orders</a></li>
              {% elif user.role == 'admin' %}
                <li class="nav-item"><a class="nav-link" href="{{ url_for('admin_approve') }}">Approve</a></li>
                <li class="nav-item"><a class="nav-link" href="{{ url_for('admin_manage') }}">Manage</a></li>
                <li class="nav-item"><a class="nav-link" href="{{ url_for('admin_products') }}">Products</a></li>
                <li class="nav-item"><a class="nav-link" href="{{ url_for('admin_orders') }}">Orders</a></li>
              {% endif %}
            {% endif %}
          </ul>
          <ul class="navbar-nav">
            {% if user %}
              <li class="nav-item px-2">Hello, <strong>{{ user.username }}</strong></li>
              <li class="nav-item"><a class="nav-link" href="{{ url_for('logout') }}">Logout</a></li>
            {% else %}
              <li class="nav-item"><a class="nav-link" href="{{ url_for('login') }}">Login</a></li>
              <li class="nav-item"><a class="nav-link" href="{{ url_for('register') }}">Register</a></li>
            {% endif %}
          </ul>
        </div>
      </div>
    </nav>

    <div class="container">
      {% with messages = get_flashed_messages() %}
        {% if messages %}
          {% for msg in messages %}
            <div class="alert alert-info">{{ msg }}</div>
          {% endfor %}
        {% endif %}
      {% endwith %}

      {% block content %}{% endblock %}
    </div>

  </body>
</html>
"""

    files = {
        "base.html": base_html,
        "index.html": """{% extends 'base.html' %}\n{% block title %}Home{% endblock %}\n{% block content %}\n<div class=\"text-center\">\n  <h1>Welcome to Gritkart</h1>\n  <p class=\"lead\">Eveything you Need</p>\n</div>\n{% endblock %}""",
        "register.html": """{% extends 'base.html' %}\n{% block title %}Register{% endblock %}\n{% block content %}\n<h2>Register</h2>\n<form method=\"post\">\n  <div class=\"mb-3\">\n    <label class=\"form-label\">Username</label>\n    <input class=\"form-control\" name=\"username\" required>\n  </div>\n  <div class=\"mb-3\">\n    <label class=\"form-label\">Password</label>\n    <input type=\"password\" class=\"form-control\" name=\"password\" required>\n  </div>\n  <div class=\"mb-3\">\n    <label class=\"form-label\">Role</label>\n    <select class=\"form-select\" name=\"role\">\n      <option value=\"user\">User</option>\n      <option value=\"merchant\">Merchant</option>\n    </select>\n  </div>\n  <button class=\"btn btn-primary\" type=\"submit\">Register</button>\n</form>\n{% endblock %}""",
        "login.html": """{% extends 'base.html' %}\n{% block title %}Login{% endblock %}\n{% block content %}\n<h2>Login</h2>\n<form method=\"post\">\n  <div class=\"mb-3\">\n    <label class=\"form-label\">Username</label>\n    <input class=\"form-control\" name=\"username\" required>\n  </div>\n  <div class=\"mb-3\">\n    <label class=\"form-label\">Password</label>\n    <input type=\"password\" class=\"form-control\" name=\"password\" required>\n  </div>\n  <button class=\"btn btn-primary\" type=\"submit\">Login</button>\n</form>\n{% endblock %}""",
        "products.html": """{% extends 'base.html' %}\n{% block title %}Products{% endblock %}\n{% block content %}\n<h2>Products</h2>\n<table class=\"table\">\n  <thead><tr><th>Name</th><th>Price</th><th>Stock</th><th></th></tr></thead>\n  <tbody>\n    {% for p in products %}\n      <tr>\n        <td>{{ p.name }}</td>\n        <td>{{ p.price }}</td>\n        <td>{{ p.stock }}</td>\n        <td>\n          <form action=\"{{ url_for('add_to_cart', product_id=p.id) }}\" method=\"post\">\n            <button class=\"btn btn-sm btn-success\">Add to cart</button>\n          </form>\n        </td>\n      </tr>\n    {% endfor %}\n  </tbody>\n</table>\n{% endblock %}""",
        "cart.html": """{% extends 'base.html' %}\n{% block title %}Cart{% endblock %}\n{% block content %}\n<h2>Your Cart</h2>\n{% if cart_items %}\n<table class=\"table\">\n  <thead><tr><th>Name</th><th>Price</th><th>Qty</th><th>Subtotal</th><th></th></tr></thead>\n  <tbody>\n    {% for pid,item in cart_items.items() %}\n      <tr>\n        <td>{{ item.name }}</td>\n        <td>{{ item.price }}</td>\n        <td>{{ item.qty }}</td>\n        <td>{{ item.subtotal }}</td>\n        <td>\n          <form style=\"display:inline\" action=\"{{ url_for('decrease_quantity', product_id=pid) }}\" method=\"post\">\n            <button class=\"btn btn-sm btn-warning\">-</button>\n          </form>\n          <form style=\"display:inline\" action=\"{{ url_for('remove_from_cart', product_id=pid) }}\" method=\"post\">\n            <button class=\"btn btn-sm btn-danger\">Remove</button>\n          </form>\n        </td>\n      </tr>\n    {% endfor %}\n  </tbody>\n</table>\n<p>Total: <strong>{{ total }}</strong></p>\n<form action=\"{{ url_for('buy') }}\" method=\"post\"><button class=\"btn btn-primary\">Buy</button></form>\n{% else %}\n<p>Your cart is empty.</p>\n{% endif %}\n{% endblock %}""",
        "orders.html": """{% extends 'base.html' %}\n{% block title %}Orders{% endblock %}\n{% block content %}\n<h2>Your Orders</h2>\n{% if user_orders %}\n  <ul class=\"list-group\">\n    {% for o in user_orders %}\n      <li class=\"list-group-item\">\n        <strong>Order #{{ loop.index }}</strong>\n        <ul>\n        {% for pid,qty in o.items() %}\n          <li>{{ products[pid].name if pid in products else 'Deleted product' }} - Qty: {{ qty }}</li>\n        {% endfor %}\n        </ul>\n      </li>\n    {% endfor %}\n  </ul>\n{% else %}\n<p>No orders yet.</p>\n{% endif %}\n{% endblock %}""",
        "merchant_products.html": """{% extends 'base.html' %}\n{% block title %}Merchant Products{% endblock %}\n{% block content %}\n<h2>My Products</h2>\n<form method=\"post\">\n  <input type=\"hidden\" name=\"form_type\" value=\"add\">\n  <div class=\"row\">\n    <div class=\"col\"><input name=\"name\" placeholder=\"Name\" class=\"form-control\"></div>\n    <div class=\"col\"><input name=\"price\" placeholder=\"Price\" class=\"form-control\"></div>\n    <div class=\"col\"><input name=\"stock\" placeholder=\"Stock\" class=\"form-control\"></div>\n    <div class=\"col\"><button class=\"btn btn-primary\">Add</button></div>\n  </div>\n</form>\n<hr>\n<table class=\"table\">\n  <thead><tr><th>Name</th><th>Price</th><th>Stock</th><th></th></tr></thead>\n  <tbody>\n    {% for pid,p in products.items() %}\n      <tr>\n        <td>{{ p.name }}</td>\n        <td>{{ p.price }}</td>\n        <td>{{ p.stock }}</td>\n        <td>\n          <form method=\"post\">\n            <input type=\"hidden\" name=\"form_type\" value=\"restock\">\n            <input type=\"hidden\" name=\"product_id\" value=\"{{ pid }}\">\n            <input name=\"stock\" class=\"form-control d-inline-block w-50\" placeholder=\"Add stock\">\n            <button class=\"btn btn-sm btn-secondary\">Restock</button>\n          </form>\n          <form action=\"{{ url_for('merchant_delete', product_id=pid) }}\" method=\"post\" style=\"display:inline\">\n            <button class=\"btn btn-sm btn-danger\">Delete</button>\n          </form>\n        </td>\n      </tr>\n    {% endfor %}\n  </tbody>\n</table>\n{% endblock %}""",
        "merchant_orders.html": """{% extends 'base.html' %}\n{% block title %}Merchant Orders{% endblock %}\n{% block content %}\n<h2>Orders for your products</h2>\n{% if relevant_orders %}\n  <ul class=\"list-group\">\n    {% for o in relevant_orders %}\n      <li class=\"list-group-item\">\n        <strong>User: {{ o.username }}</strong>\n        <ul>\n        {% for pid,qty in o.items.items() %}\n          <li>{{ products[pid].name if pid in products else 'Deleted' }} - Qty: {{ qty }}</li>\n        {% endfor %}\n        </ul>\n      </li>\n    {% endfor %}\n  </ul>\n{% else %}\n<p>No orders yet.</p>\n{% endif %}\n{% endblock %}""",
        "admin_approve.html": """{% extends 'base.html' %}\n{% block title %}Approve Users{% endblock %}\n{% block content %}\n<h2>Pending Approvals</h2>\n{% if pending_users %}\n  <ul class=\"list-group\">\n    {% for u,info in pending_users.items() %}\n      <li class=\"list-group-item\">{{ u }} ({{ info.role }})\n        <form method=\"post\" style=\"display:inline\">\n          <input type=\"hidden\" name=\"username\" value=\"{{ u }}\">\n          <button name=\"action\" value=\"approve\" class=\"btn btn-sm btn-success\">Approve</button>\n          <button name=\"action\" value=\"delete\" class=\"btn btn-sm btn-danger\">Delete</button>\n        </form>
      </li>
    {% endfor %}
  </ul>
{% else %}
<p>No pending users.</p>
{% endif %}
{% endblock %}""",
        "admin_manage_accounts.html": """{% extends 'base.html' %}\n{% block title %}Manage Accounts{% endblock %}\n{% block content %}\n<h2>All Users</h2>\n<table class=\"table\">\n  <thead><tr><th>Username</th><th>Role</th><th>Approved</th><th>Banned</th><th>Actions</th></tr></thead>\n  <tbody>\n    {% for u,info in users.items() %}\n      <tr>\n        <td>{{ u }}</td>\n        <td>{{ info.role }}</td>\n        <td>{{ info.approved }}</td>\n        <td>{{ info.banned }}</td>\n        <td>\n          <form method=\"post\" style=\"display:inline\">\n            <input type=\"hidden\" name=\"username\" value=\"{{ u }}\">\n            <button name=\"action\" value=\"delete\" class=\"btn btn-sm btn-danger\">Delete</button>\n            {% if not info.banned %}\n              <button name=\"action\" value=\"ban\" class=\"btn btn-sm btn-warning\">Ban</button>\n            {% else %}\n              <button name=\"action\" value=\"unban\" class=\"btn btn-sm btn-success\">Unban</button>\n            {% endif %}\n          </form>\n        </td>\n      </tr>\n    {% endfor %}\n  </tbody>\n</table>\n{% endblock %}""",
        "admin_products.html": """{% extends 'base.html' %}\n{% block title %}All Products{% endblock %}\n{% block content %}\n<h2>Products</h2>\n<table class=\"table\">\n  <thead><tr><th>ID</th><th>Name</th><th>Price</th><th>Stock</th><th>Merchant</th></tr></thead>\n  <tbody>\n    {% for p in products %}\n      <tr>\n        <td>{{ p.id }}</td>\n        <td>{{ p.name }}</td>\n        <td>{{ p.price }}</td>\n        <td>{{ p.stock }}</td>\n        <td>{{ p.merchant or '---' }}</td>\n      </tr>\n    {% endfor %}\n  </tbody>\n</table>\n{% endblock %}""",
        "admin_orders.html": """{% extends 'base.html' %}\n{% block title %}All Orders{% endblock %}\n{% block content %}\n<h2>Orders</h2>\n{% if orders %}\n  <ul class=\"list-group\">\n    {% for o in orders %}\n      <li class=\"list-group-item\">Order #{{ o.id }} by {{ o.user.username }}<ul>{% for it in o.items %}<li>{{ it.product.name if it.product else 'Deleted' }} - {{ it.quantity }}</li>{% endfor %}</ul></li>\n    {% endfor %}\n  </ul>\n{% else %}<p>No orders yet.</p>{% endif %}\n{% endblock %}""",
    }

    for name, content in files.items():
        path = TEMPLATES_DIR / name
        if not path.exists():
            path.write_text(content, encoding="utf-8")


def init_db_defaults():
    """Create default admin and some products if DB is empty."""
    if not User.query.filter_by(username="afzal").first():
        admin = User(username="afzal", password=generate_password_hash("afzal123"), role="admin", approved=True)
        db.session.add(admin)

    if Product.query.count() == 0:
        samples = [
            {"name": "Amul Whey Protein", "price": 5000.0, "stock": 15, "merchant": None},
            {"name": "Amul Protein Lassi", "price": 40.0, "stock": 13, "merchant": None},
            {"name": "Amul Protein Bar", "price": 20.0, "stock": 30, "merchant": None},
        ]
        for s in samples:
            db.session.add(Product(**s))

    db.session.commit()


# ---------------- Helper functions (DB-backed) ---------------- #

def current_user():
    if "username" not in session:
        return None
    return User.query.filter_by(username=session["username"]).first()


def is_logged_in():
    return "username" in session


def is_admin():
    u = current_user()
    return u and u.role == "admin" and u.approved and not u.banned


def is_merchant():
    u = current_user()
    return u and u.role == "merchant" and u.approved and not u.banned


def is_user():
    u = current_user()
    return u and u.role == "user" and u.approved and not u.banned


# ---------------- Routes ---------------- #
@app.route("/")
def index():
    return render_template("index.html", user=current_user())


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        role = request.form.get("role", "user")

        if User.query.filter_by(username=username).first():
            flash("Username already exists.")
        elif role not in ["user", "merchant"]:
            flash("Invalid role selected.")
        else:
            approved = False if role == "merchant" else True
            user = User(username=username, password=generate_password_hash(password), role=role, approved=approved)
            db.session.add(user)
            db.session.commit()
            flash("Registration successful! You can now login." if approved else "Registration submitted. Awaiting admin approval.")
            return redirect(url_for("login"))

    return render_template("register.html", user=current_user())


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].strip()
        user = User.query.filter_by(username=username).first()

        if not user or not check_password_hash(user.password, password):
            flash("Invalid credentials.")
        elif user.banned:
            flash("Your account has been banned. Contact admin.")
        elif not user.approved:
            flash("Your account is awaiting admin approval.")
        else:
            session["username"] = username
            flash("Login successful.")
            return redirect(url_for("index"))

    return render_template("login.html", user=current_user())


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.")
    return redirect(url_for("index"))


# ---------------- User Routes ---------------- #
@app.route("/products")
def view_products():
    if not is_user():
        flash("Access denied.")
        return redirect(url_for("index"))

    items = Product.query.filter(Product.stock > 0).all()
    return render_template("products.html", products=items, user=current_user())


@app.route("/add_to_cart/<int:product_id>", methods=["POST"])
def add_to_cart(product_id):
    if not is_user():
        flash("Access denied.")
        return redirect(url_for("login"))

    user = current_user()
    product = Product.query.get_or_404(product_id)
    if product.stock <= 0:
        flash("Product out of stock.")
        return redirect(url_for("view_products"))

    existing = CartItem.query.filter_by(user_id=user.id, product_id=product_id).first()
    if existing:
        existing.quantity += 1
    else:
        db.session.add(CartItem(user_id=user.id, product_id=product_id, quantity=1))
    db.session.commit()

    flash("Product added to cart.")
    return redirect(url_for("view_cart"))

@app.route("/increase_quantity/<int:product_id>", methods=["POST"])
def increase_quantity(product_id):
    if not is_user():
        flash("Access denied.")
        return redirect(url_for("login"))

    user = current_user()
    item = CartItem.query.filter_by(user_id=user.id, product_id=product_id).first()

    if item:
        item.quantity += 1
        db.session.commit()
        flash("Quantity increased.")
    else:
        # Optional: If item doesn't exist, add it
        new_item = CartItem(user_id=user.id, product_id=product_id, quantity=1)
        db.session.add(new_item)
        db.session.commit()

    return redirect(url_for("view_cart"))


@app.route("/decrease_quantity/<int:product_id>", methods=["POST"])
def decrease_quantity(product_id):
    if not is_user():
        flash("Access denied.")
        return redirect(url_for("login"))

    user = current_user()
    item = CartItem.query.filter_by(user_id=user.id, product_id=product_id).first()
    if item:
        if item.quantity > 1:
            item.quantity -= 1
        else:
            db.session.delete(item)
        db.session.commit()
        flash("Quantity updated.")
    return redirect(url_for("view_cart"))


@app.route("/remove_from_cart/<int:product_id>", methods=["POST"])
def remove_from_cart(product_id):
    if not is_user():
        flash("Access denied.")
        return redirect(url_for("login"))

    user = current_user()
    item = CartItem.query.filter_by(user_id=user.id, product_id=product_id).first()
    if item:
        db.session.delete(item)
        db.session.commit()
        flash("Item removed from cart.")
    return redirect(url_for("view_cart"))


@app.route("/cart")
def view_cart():
    if not is_user():
        flash("Access denied.")
        return redirect(url_for("login"))

    user = current_user()
    items = CartItem.query.filter_by(user_id=user.id).all()
    cart_items = {}
    total = 0
    for it in items:
        product = it.product
        subtotal = product.price * it.quantity
        cart_items[str(product.id)] = {"name": product.name, "price": product.price, "qty": it.quantity, "subtotal": subtotal}
        total += subtotal

    return render_template("cart.html", cart_items=cart_items, total=total, user=current_user())


@app.route("/buy", methods=["POST"])
def buy():
    if not is_user():
        flash("Access denied.")
        return redirect(url_for("index"))

    user = current_user()
    cart_items = CartItem.query.filter_by(user_id=user.id).all()
    if not cart_items:
        flash("Cart is empty.")
        return redirect(url_for("view_cart"))

    # Check stock
    for it in cart_items:
        product = it.product
        if product.stock < it.quantity:
            flash(f"Not enough stock for {product.name}.")
            return redirect(url_for("view_cart"))

    # Create order
    order = Order(user_id=user.id)
    db.session.add(order)
    db.session.commit()  # get order.id

    for it in cart_items:
        product = it.product
        product.stock -= it.quantity
        oi = OrderItem(order_id=order.id, product_id=product.id, quantity=it.quantity)
        db.session.add(oi)
        db.session.delete(it)

    db.session.commit()
    flash("Purchase successful.")
    return redirect(url_for("order_history"))


@app.route("/orders")
def order_history():
    if not is_user():
        flash("Access denied.")
        return redirect(url_for("login"))

    user = current_user()
    orders = Order.query.filter_by(user_id=user.id).all()

    # For compatibility with old templates expecting list of dicts, create a lightweight structure
    user_orders = []
    for o in orders:
        items = {str(it.product_id): it.quantity for it in o.items}
        user_orders.append(items)

    products_map = {str(p.id): p for p in Product.query.all()}

    return render_template("orders.html", user_orders=user_orders, products=products_map, user=user)


# ---------------- Merchant Routes ---------------- #
@app.route("/merchant/products", methods=["GET", "POST"])
def merchant_products():
    if not is_merchant():
        flash("Access denied.")
        return redirect(url_for("index"))

    username = session["username"]
    merchant_products = {str(p.id): p for p in Product.query.filter_by(merchant=username).all()}

    if request.method == "POST":
        form_type = request.form.get("form_type")

        if form_type == "add":
            name = request.form.get("name", "").strip()
            price = float(request.form.get("price", 0))
            stock = int(request.form.get("stock", 0))
            prod = Product(name=name, price=price, stock=stock, merchant=username)
            db.session.add(prod)
            db.session.commit()
            flash("Product added.")

        elif form_type == "restock":
            pid = request.form.get("product_id")
            p = Product.query.get(pid)
            if p and p.merchant == username:
                p.stock += int(request.form.get("stock", 0))
                db.session.commit()
                flash("Product restocked.")

    return render_template("merchant_products.html", products=merchant_products, user=current_user())


@app.route("/merchant/delete/<int:product_id>", methods=["POST"])
def merchant_delete(product_id):
    if not is_merchant():
        flash("Access denied.")
        return redirect(url_for("index"))

    username = session["username"]
    p = Product.query.get(product_id)
    if p and p.merchant == username:
        db.session.delete(p)
        db.session.commit()
        flash("Product deleted.")
    return redirect(url_for("merchant_products"))


@app.route("/merchant/orders")
def merchant_orders():
    if not is_merchant():
        flash("Access denied.")
        return redirect(url_for("index"))

    username = session["username"]
    merchant_pids = {p.id for p in Product.query.filter_by(merchant=username).all()}
    relevant_orders = []

    for order in Order.query.all():
        matching = {str(it.product_id): it.quantity for it in order.items if it.product_id in merchant_pids}
        if matching:
            relevant_orders.append({"username": order.user.username, "items": matching})

    products_map = {p.id: p for p in Product.query.all()}
    return render_template("merchant_orders.html", relevant_orders=relevant_orders, products=products_map, user=current_user())


# ---------------- Admin Routes ---------------- #
@app.route("/admin/approve", methods=["GET", "POST"])
def admin_approve():
    if not is_admin():
        flash("Access denied.")
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username")
        action = request.form.get("action")
        u = User.query.filter_by(username=username).first()
        if u:
            if action == "approve":
                u.approved = True
                db.session.commit()
                flash(f"{username} approved.")
            elif action == "delete":
                db.session.delete(u)
                db.session.commit()
                flash(f"{username} deleted.")

    pending_users_q = User.query.filter_by(approved=False).all()
    pending_users = {u.username: u.to_dict() for u in pending_users_q}
    return render_template("admin_approve.html", pending_users=pending_users, user=current_user())


@app.route("/admin/manage", methods=["GET", "POST"])
def admin_manage():
    if not is_admin():
        flash("Access denied.")
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username")
        action = request.form.get("action")
        u = User.query.filter_by(username=username).first()
        if u:
            if action == "delete":
                db.session.delete(u)
                db.session.commit()
                flash(f"{username} deleted.")
            elif action == "ban":
                u.banned = True
                db.session.commit()
                flash(f"{username} banned.")
            elif action == "unban":
                u.banned = False
                db.session.commit()
                flash(f"{username} unbanned.")

    users_q = User.query.all()
    users_map = {u.username: u.to_dict() for u in users_q}
    return render_template("admin_manage_accounts.html", users=users_map, user=current_user())


@app.route("/admin/products")
def admin_products():
    if not is_admin():
        flash("Access denied.")
        return redirect(url_for("index"))
    products = Product.query.all()
    return render_template("admin_products.html", products=products, user=current_user())


@app.route("/admin/orders")
def admin_orders():
    if not is_admin():
        flash("Access denied.")
        return redirect(url_for("index"))
    orders = Order.query.all()
    return render_template("admin_orders.html", orders=orders, products=Product.query.all(), user=current_user())


# ---------------- Error Handling ---------------- #
@app.errorhandler(Exception)
def handle_error(e):
    code = 500
    if isinstance(e, HTTPException):
        code = e.code
    # Avoid flashing raw exceptions in production
    flash(f"Error: {str(e)}")
    return redirect(url_for("index")), code


if __name__ == "__main__":
    ensure_templates()
    with app.app_context():
        db.create_all()
        init_db_defaults()
    app.run(debug=True)
