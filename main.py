"""
Nawadurga Electronics — starter online shop
Location: Urlabari, Morang, Nepal

Run:
  pip install flask
  python naw adurga_electronics.py
Then open http://127.0.0.1:5000

Before publishing:
  1. Set SHOP_PHONE to the shop's verified WhatsApp number (country code, digits only).
  2. Change ADMIN_PASSWORD.
  3. Add real product photos, prices, stock and warranty details.
  4. Deploy on a Python hosting provider with HTTPS.
"""

from flask import Flask, request, redirect, url_for, session, flash, render_template_string
import sqlite3
import os
from urllib.parse import quote

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-deployment")
DB_PATH = os.environ.get("SHOP_DB", "nawadurga_shop.db")
SHOP_NAME = "Nawadurga Electronics"
SHOP_LOCATION = "Urlabari, Morang, Koshi Province, Nepal"
# Public directory listing shows 9852055879; verify that this number supports WhatsApp
# before using it for customer orders.
SHOP_PHONE = os.environ.get("SHOP_PHONE", "9779852055879")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "change-me-now")

CATEGORIES = [
    "Televisions", "Refrigerators", "Washing Machines", "Air Conditioners",
    "Microwave Ovens", "Kitchen Appliances", "Other Electronics"
]

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                price REAL NOT NULL DEFAULT 0,
                description TEXT DEFAULT '',
                image_url TEXT DEFAULT '',
                available INTEGER NOT NULL DEFAULT 1
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS enquiries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer TEXT NOT NULL,
                phone TEXT NOT NULL,
                address TEXT DEFAULT '',
                message TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

BASE = """
<!doctype html><html lang="en"><head><meta name="google-site-verification" content="cjzismSNN0wPJ9734_aJDuhlDM-kuRdinIkVCpizteQ" /><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }} | Nawadurga Electronics</title>
<style>
:root{--navy:#10233f;--blue:#155eef;--gold:#ffbf47;--bg:#f4f7fb}
*{box-sizing:border-box}body{margin:0;font-family:Arial,sans-serif;background:var(--bg);color:#172033}
header{background:var(--navy);color:white;padding:18px max(5%,calc((100% - 1150px)/2));display:flex;gap:16px;align-items:center;justify-content:space-between;flex-wrap:wrap}
.brand{font-size:23px;font-weight:800}.tag{color:#d6e3ff;font-size:13px;margin-top:4px}
nav a{color:white;text-decoration:none;margin-left:16px;font-weight:600}
main{max-width:1150px;margin:28px auto;padding:0 18px}
.hero{background:linear-gradient(120deg,#10233f,#155eef);color:white;border-radius:18px;padding:34px;margin-bottom:25px}
.hero h1{font-size:clamp(27px,5vw,43px);margin:0 0 10px}.hero p{max-width:650px;line-height:1.6;color:#e3ebff}
.btn{display:inline-block;background:var(--gold);color:#172033;padding:11px 16px;border-radius:9px;text-decoration:none;font-weight:800;border:0;cursor:pointer}
.btn.blue{background:var(--blue);color:white}.muted{color:#65728a}.filters{display:flex;gap:9px;flex-wrap:wrap;margin:18px 0}
.filters a{background:white;border:1px solid #dce3ee;border-radius:20px;padding:8px 13px;text-decoration:none;color:#24334b}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:17px}
.card{background:white;border:1px solid #e3e9f2;border-radius:14px;overflow:hidden}
.photo{height:165px;background:#eaf0f8;display:flex;align-items:center;justify-content:center;color:#73819a;font-size:48px}
.photo img{width:100%;height:100%;object-fit:cover}.pad{padding:15px}.price{font-size:20px;font-weight:800;color:#155eef;margin:9px 0}
input,textarea,select{width:100%;padding:11px;border:1px solid #ccd5e2;border-radius:8px;margin:6px 0 13px;font:inherit}
label{font-weight:700;font-size:14px}form{max-width:650px;background:white;padding:20px;border-radius:14px}
.notice{padding:12px;background:#fff4d9;border-radius:9px;margin:12px 0}
footer{text-align:center;padding:28px;color:#66738a}
table{width:100%;border-collapse:collapse;background:white}td,th{padding:11px;border-bottom:1px solid #e5eaf1;text-align:left}
@media(max-width:600px){header{align-items:flex-start}nav a{margin:0 12px 0 0}.hero{padding:24px}}
</style></head><body>
<header><div><div class="brand">⚡ Nawadurga Electronics</div><div class="tag">Your trusted home-appliance store · Urlabari</div></div>
<nav><a href="{{ url_for('home') }}">Home</a><a href="{{ url_for('home') }}#products">Products</a><a href="{{ url_for('contact') }}">Contact</a>
{% if admin %}<a href="{{ url_for('admin') }}">Admin</a><a href="{{ url_for('logout') }}">Logout</a>{% else %}<a href="{{ url_for('login') }}">Admin</a>{% endif %}</nav></header>
<main>{% with messages=get_flashed_messages() %}{% for m in messages %}<div class="notice">{{m}}</div>{% endfor %}{% endwith %}{{ content|safe }}</main>
<footer>{{ shop }} · {{ location }}<br>Product availability, prices and delivery should be confirmed with the shop.</footer>
</body></html>
"""

def page(title, template, **context):
    content = render_template_string(template, **context)
    return render_template_string(BASE, title=title, content=content,
        admin=session.get("admin", False), shop=SHOP_NAME, location=SHOP_LOCATION)

@app.route("/")
def home():
    category = request.args.get("category", "")
    with db() as conn:
        if category:
            products = conn.execute("SELECT * FROM products WHERE available=1 AND category=? ORDER BY id DESC", (category,)).fetchall()
        else:
            products = conn.execute("SELECT * FROM products WHERE available=1 ORDER BY id DESC").fetchall()
    template = """
    <section class="hero"><h1>Make your home smarter.</h1>
    <p>Explore quality televisions, refrigerators, washing machines, air conditioners,
    microwave ovens and more at Nawadurga Electronics, Urlabari.</p>
    <a class="btn" href="#products">Explore products</a></section>
    <h2 id="products">Shop our products</h2>
    <div class="filters"><a href="/">All products</a>{% for c in categories %}<a href="/?category={{c|urlencode}}">{{c}}</a>{% endfor %}</div>
    {% if products %}<div class="grid">{% for p in products %}
    <article class="card"><div class="photo">{% if p.image_url %}<img src="{{p.image_url}}" alt="{{p.name}}">{% else %}📺{% endif %}</div>
    <div class="pad"><small class="muted">{{p.category}}</small><h3>{{p.name}}</h3>
    {% if p.description %}<p class="muted">{{p.description}}</p>{% endif %}
    <div class="price">{% if p.price %}Rs. {{'{:,.0f}'.format(p.price)}}{% else %}Ask for price{% endif %}</div>
    <a class="btn blue" href="{{url_for('contact', product=p.name)}}">Enquire / Order</a></div></article>{% endfor %}</div>
    {% else %}<div class="notice">Our online catalogue is being prepared. Please contact the shop for current products and prices.</div>{% endif %}
    <p class="muted">We do not sell mobile phones, laptops or mobile accessories.</p>
    """
    return page("Home", template, products=products, categories=CATEGORIES)

@app.route("/contact", methods=["GET", "POST"])
def contact():
    product = request.args.get("product", "")
    if request.method == "POST":
        customer = request.form.get("customer", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        message = request.form.get("message", "").strip()
        if not customer or not phone:
            flash("Please enter your name and phone number.")
            return redirect(url_for("contact"))
        with db() as conn:
            conn.execute("INSERT INTO enquiries(customer,phone,address,message) VALUES(?,?,?,?)",
                         (customer, phone, address, message))
        order_text = f"Namaste, I am {customer}. Phone: {phone}. Address: {address}. Enquiry: {message}"
        return redirect("https://wa.me/" + SHOP_PHONE + "?text=" + quote(order_text))
    template = """
    <h1>Contact / Order enquiry</h1><p class="muted">Send your requirements and we will confirm price, stock and delivery.</p>
    <form method="post"><label>Your name *</label><input name="customer" required>
    <label>Phone number *</label><input name="phone" required>
    <label>Delivery address</label><input name="address">
    <label>Product / message</label><textarea name="message" rows="4">{{product}}</textarea>
    <button class="btn blue" type="submit">Send enquiry on WhatsApp</button></form>
    <p>Shop: {{location}}<br>Phone listed publicly: {{phone}} (verify before relying on WhatsApp)</p>
    """
    return page("Contact", template, product=product, location=SHOP_LOCATION, phone="9852055879")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if request.form.get("password") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("admin"))
        flash("Incorrect password.")
    return page("Admin login", """<h1>Shop admin login</h1><form method="post">
    <label>Admin password</label><input type="password" name="password" required>
    <button class="btn blue">Log in</button></form>""")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if not session.get("admin"):
        return redirect(url_for("login"))
    if request.method == "POST":
        name=request.form.get("name","").strip()
        category=request.form.get("category","")
        try: price=float(request.form.get("price") or 0)
        except ValueError: price=0
        description=request.form.get("description","").strip()
        image_url=request.form.get("image_url","").strip()
        if name and category in CATEGORIES:
            with db() as conn:
                conn.execute("INSERT INTO products(name,category,price,description,image_url) VALUES(?,?,?,?,?)",
                             (name,category,price,description,image_url))
            flash("Product added to your online catalogue.")
        else:
            flash("Enter a product name and choose a category.")
        return redirect(url_for("admin"))
    with db() as conn:
        products=conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    template = """
    <h1>Manage products</h1><p class="muted">Only the shop administrator can add or remove catalogue items.</p>
    <form method="post"><h3>Add a product</h3><label>Product name</label><input name="name" required>
    <label>Category</label><select name="category">{% for c in categories %}<option>{{c}}</option>{% endfor %}</select>
    <label>Price in NPR (enter 0 to show “Ask for price”)</label><input name="price" type="number" min="0" step="1" value="0">
    <label>Description / brand / model / warranty</label><textarea name="description" rows="3"></textarea>
    <label>Product image URL (optional)</label><input name="image_url" type="url" placeholder="https://...">
    <button class="btn blue">Add product</button></form>
    <h2>Current catalogue</h2>{% if products %}<table><tr><th>Product</th><th>Category</th><th>Price</th><th>Action</th></tr>
    {% for p in products %}<tr><td>{{p.name}}</td><td>{{p.category}}</td><td>Rs. {{'{:,.0f}'.format(p.price)}}</td>
    <td><form style="padding:0" method="post" action="{{url_for('delete_product', product_id=p.id)}}" onsubmit="return confirm('Delete this product?')"><button class="btn">Delete</button></form></td></tr>{% endfor %}</table>
    {% else %}<p>No products added yet.</p>{% endif %}
    """
    return page("Admin", template, products=products, categories=CATEGORIES)

@app.route("/admin/delete/<int:product_id>", methods=["POST"])
def delete_product(product_id):
    if not session.get("admin"):
        return redirect(url_for("login"))
    with db() as conn:
        conn.execute("DELETE FROM products WHERE id=?", (product_id,))
    flash("Product deleted.")
    return redirect(url_for("admin"))

init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)
