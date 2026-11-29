import os
import sqlite3
import uuid
from pathlib import Path
from urllib.parse import quote

from flask import (
    Flask, request, redirect, url_for, session, flash,
    render_template_string, abort
)
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "replace-this-with-a-long-random-secret")
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024  # 12 MB per request
app.config["UPLOAD_FOLDER"] = os.environ.get("UPLOAD_FOLDER", "static/uploads")

DB_PATH = os.environ.get("SHOP_DB", "nawadurga_shop.db")
SHOP_NAME = "Nawadurga Electronics"
SHOP_LOCATION = "Urlabari, Morang, Koshi Province, Nepal"
SHOP_PHONE = os.environ.get("SHOP_PHONE", "9779852055879")  # Verify WhatsApp number
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
CATEGORIES = [
    "Televisions", "Refrigerators", "Washing Machines", "Air Conditioners",
    "Microwave Ovens", "Kitchen Appliances", "Other Electronics"
]
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif"}

Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def has_column(conn, table, column):
    return column in [row["name"] for row in conn.execute(f"PRAGMA table_info({table})")]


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
            CREATE TABLE IF NOT EXISTS product_images (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE CASCADE
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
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
        # Keep compatibility with the earlier version's products table.
        if not has_column(conn, "products", "available"):
            conn.execute("ALTER TABLE products ADD COLUMN available INTEGER NOT NULL DEFAULT 1")
        # Import old single-image URLs into the new image gallery once.
        old_rows = conn.execute("""
            SELECT id, image_url FROM products
            WHERE image_url IS NOT NULL AND image_url != ''
        """).fetchall()
        for row in old_rows:
            exists = conn.execute(
                "SELECT 1 FROM product_images WHERE product_id=? AND filename=?",
                (row["id"], row["image_url"])
            ).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO product_images(product_id, filename) VALUES(?,?)",
                    (row["id"], row["image_url"])
                )


def setting(key, default=""):
    with db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def save_uploads(files):
    saved = []
    for file in files:
        if not file or not file.filename:
            continue
        original = secure_filename(file.filename)
        ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
        if ext not in ALLOWED_EXTENSIONS:
            continue
        filename = f"{uuid.uuid4().hex}.{ext}"
        file.save(Path(app.config["UPLOAD_FOLDER"]) / filename)
        saved.append(filename)
    return saved


def image_url(filename):
    if filename.startswith(("http://", "https://", "/")):
        return filename
    return url_for("static", filename=f"uploads/{filename}")


def admin_required():
    return session.get("admin") is True


BASE = r"""
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Shop televisions, refrigerators, washing machines, air conditioners and home appliances at Nawadurga Electronics, Urlabari.">
<title>{{ title }} | Nawadurga Electronics</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@600;700;800&display=swap" rel="stylesheet">
<style>
:root{--ink:#101b32;--navy:#101d38;--blue:#315efb;--cyan:#61d5ef;--gold:#ffc85a;--paper:#f5f7fc;--muted:#71809b}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:'DM Sans',Arial,sans-serif}
a{color:inherit;text-decoration:none}.topline{background:#0a1429;color:#d9e5ff;text-align:center;padding:8px 12px;font-size:12px;letter-spacing:.3px}
header{position:sticky;top:0;z-index:10;background:rgba(15,28,54,.97);backdrop-filter:blur(12px);color:white;padding:16px max(4%,calc((100% - 1200px)/2));display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap}
.brand{font:800 22px Manrope,sans-serif;letter-spacing:-.7px}.brand span{color:var(--gold)}.tag{font-size:11px;color:#bdc9e1;margin-top:3px}
nav{display:flex;gap:20px;align-items:center;flex-wrap:wrap}nav a{font-size:13px;font-weight:700;color:#e8efff}nav a:hover{color:var(--gold)}
main{max-width:1200px;margin:30px auto;padding:0 20px}.hero{position:relative;overflow:hidden;border-radius:28px;padding:clamp(30px,6vw,72px);color:white;background:radial-gradient(circle at 85% 20%,#477dff 0,transparent 30%),linear-gradient(125deg,#101d38 5%,#193c80 65%,#176eaa);box-shadow:0 25px 60px #1d3b7226}
.hero:after{content:'⚡';position:absolute;right:7%;top:8%;font-size:clamp(100px,20vw,220px);opacity:.09;transform:rotate(-12deg)}
.eyebrow{color:var(--gold);font-size:12px;font-weight:800;letter-spacing:2px;text-transform:uppercase}.hero h1{font:800 clamp(34px,6vw,65px)/1.05 Manrope,sans-serif;max-width:690px;letter-spacing:-2px;margin:15px 0}.hero p{color:#dbe7ff;line-height:1.8;max-width:600px}.btn{display:inline-flex;align-items:center;justify-content:center;background:var(--gold);color:#17223a;padding:13px 19px;border-radius:12px;font-weight:800;border:0;cursor:pointer;font:700 14px 'DM Sans';gap:8px}.btn.blue{background:var(--blue);color:white}.btn.dark{background:#142342;color:white}.btn:hover{filter:brightness(1.05);transform:translateY(-1px)}
.section-head{display:flex;justify-content:space-between;align-items:end;gap:12px;margin:38px 0 18px;flex-wrap:wrap}.section-head h2{font:800 27px Manrope;margin:0}.section-head p{margin:5px 0 0;color:var(--muted);font-size:13px}
.filters{display:flex;gap:9px;flex-wrap:wrap;margin:18px 0 22px}.filters a{padding:9px 14px;border:1px solid #dfe5f0;background:white;border-radius:30px;font-size:12px;font-weight:700;color:#34415b}.filters a.active,.filters a:hover{background:#152849;color:white;border-color:#152849}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:18px}.card{background:white;border:1px solid #e8edf5;border-radius:19px;overflow:hidden;transition:.2s;box-shadow:0 5px 20px #15284908}.card:hover{transform:translateY(-5px);box-shadow:0 15px 35px #15284914}
.card-photo{height:205px;background:linear-gradient(145deg,#edf2fa,#e4ebf6);display:flex;align-items:center;justify-content:center;overflow:hidden}.card-photo img{width:100%;height:100%;object-fit:contain;mix-blend-mode:multiply}.placeholder{font-size:65px}.pad{padding:17px}.muted{color:var(--muted)}.category{font-size:10px;text-transform:uppercase;letter-spacing:1px;font-weight:800;color:#657ba8}.pad h3{font:800 16px Manrope;margin:8px 0}.desc{font-size:12px;line-height:1.55;color:var(--muted);min-height:34px}.price{font-size:20px;font-weight:800;color:#234fe2;margin:12px 0}
.notice{padding:13px 16px;background:#fff3d7;border:1px solid #ffe2a0;border-radius:12px;margin:14px 0;color:#634b18}
.product-layout{display:grid;grid-template-columns:1.05fr .95fr;gap:35px;background:white;border:1px solid #e8edf5;border-radius:24px;padding:24px}
.gallery-main{height:420px;border-radius:18px;background:#eef2f8;display:flex;align-items:center;justify-content:center;overflow:hidden;cursor:zoom-in}.gallery-main img{width:100%;height:100%;object-fit:contain}.thumbs{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}.thumbs img{width:76px;height:70px;object-fit:contain;background:#eef2f8;border:2px solid transparent;border-radius:10px;cursor:pointer}.thumbs img.selected{border-color:var(--blue)}
.detail h1{font:800 32px Manrope;letter-spacing:-1px}.detail p{line-height:1.7;color:#64728b}.lightbox{display:none;position:fixed;inset:0;background:#071020ed;z-index:50;align-items:center;justify-content:center;padding:25px}.lightbox.open{display:flex}.lightbox img{max-width:95vw;max-height:90vh;object-fit:contain}.lightbox button{position:absolute;top:20px;right:25px;background:white;border:0;border-radius:50%;width:42px;height:42px;font-size:24px;cursor:pointer}
form.panel{max-width:760px;background:white;padding:24px;border:1px solid #e5eaf2;border-radius:18px}label{display:block;font-size:13px;font-weight:800;margin:10px 0 5px}input,textarea,select{width:100%;padding:12px 13px;border:1px solid #d8e0ec;border-radius:10px;margin:4px 0 12px;font:inherit;background:white}textarea{resize:vertical}input[type=file]{padding:9px;background:#f7f9fc}input[type=checkbox]{width:auto}
.admin-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}.table-wrap{overflow:auto;background:white;border-radius:15px;border:1px solid #e6ebf3}table{width:100%;border-collapse:collapse;min-width:600px}td,th{padding:13px;border-bottom:1px solid #edf0f5;text-align:left;font-size:13px}th{background:#f6f8fc;color:#52617a}
footer{margin-top:55px;background:#0d1931;color:#dce6fa;padding:35px 20px;text-align:center;line-height:1.8;font-size:13px}.wa{position:fixed;right:20px;bottom:20px;background:#18b968;color:white;padding:14px 18px;border-radius:40px;font-weight:800;box-shadow:0 10px 25px #0003;z-index:20}
@media(max-width:760px){header{position:relative}nav{gap:13px}.product-layout{grid-template-columns:1fr;padding:14px}.gallery-main{height:300px}.admin-grid{grid-template-columns:1fr}.hero{border-radius:20px}.grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.card-photo{height:145px}.pad{padding:12px}.pad h3{font-size:14px}.price{font-size:17px}}
@media(max-width:420px){.grid{grid-template-columns:1fr 1fr}.brand{font-size:19px}}
</style>
</head><body>
<div class="topline">QUALITY HOME APPLIANCES · FRIENDLY SERVICE · URLABARI, NEPAL</div>
<header><a href="{{ url_for('home') }}"><div class="brand">⚡ NAWADURGA <span>ELECTRONICS</span></div><div class="tag">Your home. Smarter living.</div></a>
<nav><a href="{{ url_for('home') }}">Home</a><a href="{{ url_for('home') }}#products">Products</a><a href="{{ url_for('contact') }}">Contact</a>
{% if admin %}<a href="{{ url_for('admin') }}">Dashboard</a><a href="{{ url_for('logout') }}">Logout</a>{% else %}<a href="{{ url_for('login') }}">Admin</a>{% endif %}</nav></header>
<main>
{% with messages=get_flashed_messages() %}{% for m in messages %}<div class="notice">{{m}}</div>{% endfor %}{% endwith %}
{{ content|safe }}
</main>
<footer><b>⚡ Nawadurga Electronics</b><br>{{ location }}<br>Call / WhatsApp: {{ display_phone }}<br><span style="color:#9aabc8">Please confirm current price, stock and delivery with our shop.</span></footer>
<a class="wa" href="https://wa.me/{{ phone }}" target="_blank" rel="noopener">☏ WhatsApp Us</a>
</body></html>
"""


def page(title, template, **context):
    content = render_template_string(template, **context)
    return render_template_string(
        BASE, title=title, content=content, admin=admin_required(),
        location=SHOP_LOCATION, phone=SHOP_PHONE,
        display_phone=SHOP_PHONE.replace("977", "+977 ", 1)
    )


@app.route("/")
def home():
    category = request.args.get("category", "")
    with db() as conn:
        if category in CATEGORIES:
            products = conn.execute(
                "SELECT * FROM products WHERE available=1 AND category=? ORDER BY id DESC",
                (category,)
            ).fetchall()
        else:
            products = conn.execute(
                "SELECT * FROM products WHERE available=1 ORDER BY id DESC"
            ).fetchall()
        pics = {}
        for p in products:
            pics[p["id"]] = conn.execute(
                "SELECT filename FROM product_images WHERE product_id=? ORDER BY id",
                (p["id"],)
            ).fetchall()
    template = r"""
    <section class="hero"><div class="eyebrow">Welcome to Nawadurga Electronics</div>
    <h1>Upgrade your home.<br>Upgrade your living.</h1>
    <p>Discover dependable home appliances, thoughtful service and great value in Urlabari.
    Explore our collection of televisions, refrigerators, washing machines, air conditioners and more.</p>
    <a class="btn" href="#products">Explore the collection&nbsp; →</a></section>
    <div class="section-head" id="products"><div><h2>Explore our products</h2><p>Find the right appliance for your home.</p></div></div>
    <div class="filters"><a class="{{'active' if not selected else ''}}" href="/">All products</a>
    {% for c in categories %}<a class="{{'active' if selected==c else ''}}" href="/?category={{c|urlencode}}">{{c}}</a>{% endfor %}</div>
    {% if products %}<div class="grid">{% for p in products %}<a class="card" href="{{url_for('product_detail',product_id=p.id)}}">
    <div class="card-photo">{% if pics[p.id] %}<img src="{{img(pics[p.id][0].filename)}}" alt="{{p.name}}">{% else %}<div class="placeholder">⚡</div>{% endif %}</div>
    <div class="pad"><div class="category">{{p.category}}</div><h3>{{p.name}}</h3>
    <div class="desc">{{p.description[:90]}}</div><div class="price">{% if p.price %}Rs. {{'{:,.0f}'.format(p.price)}}{% else %}Ask for price{% endif %}</div>
    <span class="btn blue">View product →</span></div></a>{% endfor %}</div>
    {% else %}<div class="notice">Our online catalogue is being prepared. Please contact us on WhatsApp for available products.</div>{% endif %}
    """
    return page("Home", template, products=products, pics=pics, categories=CATEGORIES,
                selected=category, img=image_url)


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    with db() as conn:
        p = conn.execute("SELECT * FROM products WHERE id=? AND available=1", (product_id,)).fetchone()
        if not p:
            abort(404)
        pics = conn.execute("SELECT filename FROM product_images WHERE product_id=? ORDER BY id",
                            (product_id,)).fetchall()
    photos = [image_url(row["filename"]) for row in pics]
    first = photos[0] if photos else ""
    msg = f"Namaste! I am enquiring about {p['name']} at Nawadurga Electronics, Urlabari. Please share the latest price and availability."
    wa_link = "https://wa.me/" + SHOP_PHONE + "?text=" + quote(msg)
    template = r"""
    <p class="muted"><a href="/">Home</a> / {{p.category}} / {{p.name}}</p>
    <section class="product-layout"><div><div class="gallery-main" onclick="openZoom()">
    {% if first %}<img id="mainPhoto" src="{{first}}" alt="{{p.name}}">{% else %}<span class="placeholder">⚡</span>{% endif %}</div>
    {% if photos|length>1 %}<div class="thumbs">{% for photo in photos %}<img src="{{photo}}" class="{{'selected' if loop.first else ''}}" onclick="changePhoto(this)" alt="Product photo {{loop.index}}">{% endfor %}</div>{% endif %}
    <p class="muted" style="font-size:12px">Tap the main photo to zoom. Select thumbnails to view other photos.</p></div>
    <div class="detail"><div class="category">{{p.category}}</div><h1>{{p.name}}</h1>
    <div class="price">{% if p.price %}Rs. {{'{:,.0f}'.format(p.price)}}{% else %}Ask for price{% endif %}</div>
    <p>{{p.description or 'Contact our shop for product details, warranty and availability.'}}</p>
    <a class="btn blue" href="{{wa_link}}" target="_blank" rel="noopener">Enquire on WhatsApp →</a>
    <p class="muted">Nawadurga Electronics · Urlabari, Morang</p></div></section>
    <div class="lightbox" id="lightbox" onclick="closeZoom()"><button aria-label="Close">×</button><img id="zoomPhoto" src="{{first}}" alt="Zoomed product"></div>
    <script>
    function changePhoto(el){document.getElementById('mainPhoto').src=el.src;document.getElementById('zoomPhoto').src=el.src;document.querySelectorAll('.thumbs img').forEach(x=>x.classList.remove('selected'));el.classList.add('selected')}
    function openZoom(){let l=document.getElementById('lightbox');l.classList.add('open')}
    function closeZoom(){document.getElementById('lightbox').classList.remove('open')}
    document.addEventListener('keydown',e=>{if(e.key==='Escape')closeZoom()});
    </script>
    """
    return page(p["name"], template, p=p, photos=photos, first=first, wa_link=wa_link)


@app.route("/contact", methods=["GET", "POST"])
def contact():
    product = request.args.get("product", "")
    if request.method == "POST":
        customer = request.form.get("customer", "").strip()
        customer_phone = request.form.get("phone", "").strip()
        message = request.form.get("message", "").strip()
        if not customer or not customer_phone:
            flash("Please enter your name and phone number.")
            return redirect(url_for("contact"))
        with db() as conn:
            conn.execute("INSERT INTO enquiries(customer,phone,message) VALUES(?,?,?)",
                         (customer, customer_phone, message))
        text = f"Namaste! My name is {customer}. My phone: {customer_phone}. Enquiry: {message}"
        return redirect("https://wa.me/" + SHOP_PHONE + "?text=" + quote(text))
    template = r"""
    <h1>Contact Nawadurga Electronics</h1><p class="muted">Send your question and continue directly to WhatsApp.</p>
    <form class="panel" method="post"><label>Your name *</label><input name="customer" required>
    <label>Your phone number *</label><input name="phone" required>
    <label>What are you looking for?</label><textarea name="message" rows="4">{{product}}</textarea>
    <button class="btn blue">Continue to WhatsApp →</button></form>
    """
    return page("Contact", template, product=product)


@app.route("/login", methods=["GET", "POST"])
def login():
    if not ADMIN_PASSWORD:
        return page("Admin setup", '<div class="notice">Admin password is not configured. Add ADMIN_PASSWORD in your Render environment variables.</div>')
    if request.method == "POST":
        entered = request.form.get("password", "")
        # Supports either a plain environment password or a Werkzeug password hash.
        valid = check_password_hash(ADMIN_PASSWORD, entered) if ADMIN_PASSWORD.startswith(("scrypt:", "pbkdf2:")) else entered == ADMIN_PASSWORD
        if valid:
            session.clear()
            session["admin"] = True
            return redirect(url_for("admin"))
        flash("Incorrect password. Please try again.")
    return page("Admin login", r"""
    <h1>Shop administrator</h1><p class="muted">Sign in to manage your online catalogue.</p>
    <form class="panel" method="post"><label>Admin password</label><input type="password" name="password" required autofocus>
    <button class="btn blue">Secure login →</button></form>""")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if not admin_required():
        return redirect(url_for("login"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "")
        try:
            price = max(0, float(request.form.get("price") or 0))
        except ValueError:
            price = 0
        description = request.form.get("description", "").strip()
        if not name or category not in CATEGORIES:
            flash("Please enter a product name and choose a valid category.")
            return redirect(url_for("admin"))
        files = save_uploads(request.files.getlist("photos"))
        with db() as conn:
            cur = conn.execute(
                "INSERT INTO products(name,category,price,description,image_url) VALUES(?,?,?,?,?)",
                (name, category, price, description, files[0] if files else "")
            )
            pid = cur.lastrowid
            for filename in files:
                conn.execute("INSERT INTO product_images(product_id,filename) VALUES(?,?)",
                             (pid, filename))
        flash("Product added successfully.")
        return redirect(url_for("admin"))
    with db() as conn:
        products = conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
        counts = {p["id"]: conn.execute("SELECT COUNT(*) AS n FROM product_images WHERE product_id=?",
                                        (p["id"],)).fetchone()["n"] for p in products}
    template = r"""
    <div class="section-head"><div><h2>Admin dashboard</h2><p>Manage your shop catalogue.</p></div></div>
    <form class="panel" method="post" enctype="multipart/form-data"><h3>Add a new product</h3>
    <label>Product name *</label><input name="name" placeholder="e.g. Samsung 300L Refrigerator" required>
    <div class="admin-grid"><div><label>Category *</label><select name="category">{% for c in categories %}<option>{{c}}</option>{% endfor %}</select></div>
    <div><label>Price in NPR</label><input name="price" type="number" min="0" step="1" placeholder="0"></div></div>
    <label>Description, brand, model, warranty</label><textarea name="description" rows="4" placeholder="Add product details..."></textarea>
    <label>Upload product photos (select multiple)</label><input type="file" name="photos" accept="image/*" multiple>
    <p class="muted" style="font-size:12px">Accepted: JPG, PNG, WEBP, GIF. Maximum total request size: 12 MB.</p>
    <button class="btn blue">＋ Add product</button></form>
    <div class="section-head"><div><h2>Existing products</h2><p>Edit details or remove items from your catalogue.</p></div></div>
    {% if products %}<div class="table-wrap"><table><tr><th>Product</th><th>Category</th><th>Price</th><th>Photos</th><th>Manage</th></tr>
    {% for p in products %}<tr><td><b>{{p.name}}</b></td><td>{{p.category}}</td><td>Rs. {{'{:,.0f}'.format(p.price)}}</td><td>{{counts[p.id]}}</td>
    <td><a class="btn blue" href="{{url_for('edit_product',product_id=p.id)}}">Edit</a></td></tr>{% endfor %}</table></div>
    {% else %}<div class="notice">No products yet. Add your first product above.</div>{% endif %}
    """
    return page("Admin dashboard", template, products=products, counts=counts, categories=CATEGORIES)


@app.route("/admin/edit/<int:product_id>", methods=["GET", "POST"])
def edit_product(product_id):
    if not admin_required():
        return redirect(url_for("login"))
    with db() as conn:
        p = conn.execute("SELECT * FROM products WHERE id=?", (product_id,)).fetchone()
        if not p:
            abort(404)
        photos = conn.execute("SELECT * FROM product_images WHERE product_id=? ORDER BY id",
                              (product_id,)).fetchall()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "")
        try:
            price = max(0, float(request.form.get("price") or 0))
        except ValueError:
            price = 0
        description = request.form.get("description", "").strip()
        if not name or category not in CATEGORIES:
            flash("Please enter a product name and choose a valid category.")
            return redirect(url_for("edit_product", product_id=product_id))
        new_files = save_uploads(request.files.getlist("photos"))
        remove_ids = request.form.getlist("remove_photos")
        with db() as conn:
            conn.execute("UPDATE products SET name=?,category=?,price=?,description=? WHERE id=?",
                         (name, category, price, description, product_id))
            for image_id in remove_ids:
                row = conn.execute("SELECT filename FROM product_images WHERE id=? AND product_id=?",
                                   (image_id, product_id)).fetchone()
                if row:
                    conn.execute("DELETE FROM product_images WHERE id=?", (image_id,))
                    if not row["filename"].startswith(("http://", "https://", "/")):
                        try:
                            (Path(app.config["UPLOAD_FOLDER"]) / row["filename"]).unlink(missing_ok=True)
                        except OSError:
                            pass
            for filename in new_files:
                conn.execute("INSERT INTO product_images(product_id,filename) VALUES(?,?)",
                             (product_id, filename))
            first = conn.execute("SELECT filename FROM product_images WHERE product_id=? ORDER BY id LIMIT 1",
                                 (product_id,)).fetchone()
            conn.execute("UPDATE products SET image_url=? WHERE id=?",
                         (first["filename"] if first else "", product_id))
        flash("Product updated successfully.")
        return redirect(url_for("admin"))
    template = r"""
    <h1>Edit product</h1><form class="panel" method="post" enctype="multipart/form-data">
    <label>Product name</label><input name="name" value="{{p.name}}" required>
    <div class="admin-grid"><div><label>Category</label><select name="category">{% for c in categories %}<option {{'selected' if c==p.category else ''}}>{{c}}</option>{% endfor %}</select></div>
    <div><label>Price in NPR</label><input name="price" type="number" min="0" step="1" value="{{p.price}}"></div></div>
    <label>Description / brand / model / warranty</label><textarea name="description" rows="4">{{p.description}}</textarea>
    {% if photos %}<label>Current photos (tick any you want to remove)</label><div class="thumbs">{% for photo in photos %}
    <label style="font-weight:500"><img src="{{img(photo.filename)}}" style="width:110px;height:90px;object-fit:contain;display:block;background:#eef2f8;border-radius:8px">
    <input type="checkbox" name="remove_photos" value="{{photo.id}}"> Remove</label>{% endfor %}</div>{% endif %}
    <label>Add more photos</label><input type="file" name="photos" accept="image/*" multiple>
    <button class="btn blue">Save changes</button> <a class="btn dark" href="{{url_for('admin')}}">Cancel</a></form>
    <form method="post" action="{{url_for('delete_product',product_id=p.id)}}" onsubmit="return confirm('Permanently delete this product?')" style="margin-top:14px">
    <button class="btn" style="background:#ffe1e1;color:#8d2020">Delete product</button></form>
    """
    return page("Edit product", template, p=p, photos=photos, categories=CATEGORIES, img=image_url)


@app.route("/admin/delete/<int:product_id>", methods=["POST"])
def delete_product(product_id):
    if not admin_required():
        return redirect(url_for("login"))
    with db() as conn:
        conn.execute("DELETE FROM products WHERE id=?", (product_id,))
    flash("Product deleted.")
    return redirect(url_for("admin"))


@app.errorhandler(413)
def too_large(_error):
    return "The uploaded images are too large. Please upload fewer or smaller photos (12 MB total per upload).", 413


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
