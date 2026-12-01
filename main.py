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
                available INTEGER NOT NULL DEFAULT 1,
                brand TEXT DEFAULT '',
                original_price REAL NOT NULL DEFAULT 0,
                new_arrival INTEGER NOT NULL DEFAULT 0,
                best_selling INTEGER NOT NULL DEFAULT 0,
                views INTEGER NOT NULL DEFAULT 0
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
        for column, definition in [
            ("brand", "TEXT DEFAULT ''"),
            ("original_price", "REAL NOT NULL DEFAULT 0"),
            ("new_arrival", "INTEGER NOT NULL DEFAULT 0"),
            ("best_selling", "INTEGER NOT NULL DEFAULT 0"),
            ("views", "INTEGER NOT NULL DEFAULT 0"),
        ]:
            if not has_column(conn, "products", column):
                conn.execute(f"ALTER TABLE products ADD COLUMN {column} {definition}")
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
<meta name="google-site-verification" content="cjzismSNN0wPJ9734_aJDuhlDM-kuRdinIkVCpizteQ" />

<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="Shop televisions, refrigerators, washing machines, air conditioners and home appliances at Nawadurga Electronics, Urlabari.">
<meta name="theme-color" content="#30291e"><meta property="og:title" content="{{ title }} | Nawadurga Electronics"><meta property="og:description" content="Premium home appliances in Urlabari, Morang.">
<title>{{ title }} | Nawadurga Electronics</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@600;700;800&display=swap" rel="stylesheet">
<style>
:root{--ink:#29251e;--navy:#30291e;--blue:#9a7734;--cyan:#eadfca;--gold:#c49a45;--paper:#fffdf8;--muted:#716b60}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:'DM Sans',Arial,sans-serif}
a{color:inherit;text-decoration:none}.topline{background:#0a1429;color:#d9e5ff;text-align:center;padding:8px 12px;font-size:12px;letter-spacing:.3px}
header{position:sticky;top:0;z-index:10;background:rgba(48,41,30,.98);backdrop-filter:blur(12px);color:white;padding:16px max(4%,calc((100% - 1200px)/2));display:flex;align-items:center;justify-content:space-between;gap:20px;flex-wrap:wrap}
.brand{font:800 22px Manrope,sans-serif;letter-spacing:-.7px}.brand span{color:var(--gold)}.tag{font-size:11px;color:#bdc9e1;margin-top:3px}
nav{display:flex;gap:20px;align-items:center;flex-wrap:wrap}nav a{font-size:13px;font-weight:700;color:#e8efff}nav a:hover{color:var(--gold)}
main{max-width:1200px;margin:30px auto;padding:0 20px}.hero{position:relative;overflow:hidden;border-radius:28px;padding:clamp(30px,6vw,72px);color:white;background:radial-gradient(circle at 85% 20%,#d9c18d 0,transparent 30%),linear-gradient(125deg,#332b20 5%,#66502c 65%,#b18a45);box-shadow:0 25px 60px #1d3b7226}
.hero:after{content:'⚡';position:absolute;right:7%;top:8%;font-size:clamp(100px,20vw,220px);opacity:.09;transform:rotate(-12deg)}
.eyebrow{color:var(--gold);font-size:12px;font-weight:800;letter-spacing:2px;text-transform:uppercase}.hero h1{font:800 clamp(34px,6vw,65px)/1.05 Manrope,sans-serif;max-width:690px;letter-spacing:-2px;margin:15px 0}.hero p{color:#dbe7ff;line-height:1.8;max-width:600px}.btn{display:inline-flex;align-items:center;justify-content:center;background:var(--gold);color:#17223a;padding:13px 19px;border-radius:12px;font-weight:800;border:0;cursor:pointer;font:700 14px 'DM Sans';gap:8px}.btn.blue{background:#9b7837;color:white}.btn.dark{background:#142342;color:white}.btn:hover{filter:brightness(1.05);transform:translateY(-1px)}
.section-head{display:flex;justify-content:space-between;align-items:end;gap:12px;margin:38px 0 18px;flex-wrap:wrap}.section-head h2{font:800 27px Manrope;margin:0}.section-head p{margin:5px 0 0;color:var(--muted);font-size:13px}
.filters{display:flex;gap:9px;flex-wrap:wrap;margin:18px 0 22px}.filters a{padding:9px 14px;border:1px solid #dfe5f0;background:white;border-radius:30px;font-size:12px;font-weight:700;color:#34415b}.filters a.active,.filters a:hover{background:#152849;color:white;border-color:#152849}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:18px}.card{background:white;border:1px solid #e8edf5;border-radius:19px;overflow:hidden;transition:.2s;box-shadow:0 5px 20px #15284908}.card:hover{transform:translateY(-5px);box-shadow:0 15px 35px #15284914}
.card-photo{height:205px;background:linear-gradient(145deg,#edf2fa,#e4ebf6);display:flex;align-items:center;justify-content:center;overflow:hidden}.card-photo img{width:100%;height:100%;object-fit:contain;mix-blend-mode:multiply}.placeholder{font-size:65px}.pad{padding:17px}.muted{color:var(--muted)}.category{font-size:10px;text-transform:uppercase;letter-spacing:1px;font-weight:800;color:#657ba8}.pad h3{font:800 16px Manrope;margin:8px 0}.desc{font-size:12px;line-height:1.55;color:var(--muted);min-height:34px}.price{font-size:20px;font-weight:800;color:#8a682b;margin:12px 0}.old-price{text-decoration:line-through;color:#918a7e;font-size:13px;margin-left:7px}.pill{display:inline-block;border-radius:30px;padding:5px 9px;font-size:10px;font-weight:900;background:#f4e8ca;color:#70511c;margin:3px 4px 3px 0}.pill.sale{background:#ffe4df;color:#9c3024}.filter-panel{background:#fff;padding:16px;border:1px solid #e8dfcf;border-radius:16px;margin:15px 0}.filter-panel input,.filter-panel select{min-width:120px}.comparebar{position:sticky;bottom:12px;background:#30291e;color:white;padding:12px 16px;border-radius:14px;z-index:8;display:flex;justify-content:space-between;align-items:center;gap:12px}.card-photo{position:relative}.badges{position:absolute;top:10px;left:10px;z-index:2}.mobile-menu{display:none}
.notice{padding:13px 16px;background:#fff3d7;border:1px solid #ffe2a0;border-radius:12px;margin:14px 0;color:#634b18}
.product-layout{display:grid;grid-template-columns:1.05fr .95fr;gap:35px;background:white;border:1px solid #e8edf5;border-radius:24px;padding:24px}
.gallery-main{height:420px;border-radius:18px;background:#eef2f8;display:flex;align-items:center;justify-content:center;overflow:hidden;cursor:zoom-in}.gallery-main img{width:100%;height:100%;object-fit:contain}.thumbs{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}.thumbs img{width:76px;height:70px;object-fit:contain;background:#eef2f8;border:2px solid transparent;border-radius:10px;cursor:pointer}.thumbs img.selected{border-color:var(--blue)}
.detail h1{font:800 32px Manrope;letter-spacing:-1px}.detail p{line-height:1.7;color:#64728b}.lightbox{display:none;position:fixed;inset:0;background:#071020ed;z-index:50;align-items:center;justify-content:center;padding:25px}.lightbox.open{display:flex}.lightbox img{max-width:95vw;max-height:90vh;object-fit:contain}.lightbox button{position:absolute;top:20px;right:25px;background:white;border:0;border-radius:50%;width:42px;height:42px;font-size:24px;cursor:pointer}
form.panel{max-width:760px;background:white;padding:24px;border:1px solid #e5eaf2;border-radius:18px}label{display:block;font-size:13px;font-weight:800;margin:10px 0 5px}input,textarea,select{width:100%;padding:12px 13px;border:1px solid #d8e0ec;border-radius:10px;margin:4px 0 12px;font:inherit;background:white}textarea{resize:vertical}input[type=file]{padding:9px;background:#f7f9fc}input[type=checkbox]{width:auto}
.admin-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}.table-wrap{overflow:auto;background:white;border-radius:15px;border:1px solid #e6ebf3}table{width:100%;border-collapse:collapse;min-width:600px}td,th{padding:13px;border-bottom:1px solid #edf0f5;text-align:left;font-size:13px}th{background:#f6f8fc;color:#52617a}
footer{margin-top:55px;background:#0d1931;color:#dce6fa;padding:35px 20px;text-align:center;line-height:1.8;font-size:13px}.wa{position:fixed;right:20px;bottom:20px;background:#18b968;color:white;padding:14px 18px;border-radius:40px;font-weight:800;box-shadow:0 10px 25px #0003;z-index:20}
@media(max-width:760px){header{position:sticky;top:0;padding:12px 15px;gap:10px}.brand{font-size:18px}nav{gap:8px;width:100%;justify-content:space-between;overflow-x:auto;white-space:nowrap}nav a{font-size:14px;padding:8px 4px}main{padding:0 13px;margin:18px auto}.hero{padding:28px 22px}.hero h1{font-size:36px}.section-head h2{font-size:24px}label{font-size:15px}input,select,textarea{font-size:16px;min-height:46px}.btn{min-height:46px;font-size:15px}.product-layout{grid-template-columns:1fr;padding:14px}.product-layout{grid-template-columns:1fr;padding:14px}.gallery-main{height:300px}.admin-grid{grid-template-columns:1fr}.hero{border-radius:20px}.grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.card-photo{height:145px}.pad{padding:12px}.pad h3{font-size:14px}.price{font-size:17px}}
@media(max-width:420px){.grid{grid-template-columns:1fr 1fr}.brand{font-size:19px}}
.skip-link{position:absolute;left:-9999px;top:5px;background:#fff;color:#000;padding:12px;z-index:100}.skip-link:focus{left:8px}
.access-tools{display:flex;justify-content:flex-end;gap:7px;margin:0 0 10px}.access-tools button{border:1px solid #bda36e;background:#fffdf8;color:#30291e;border-radius:9px;padding:8px 12px;font-weight:800;cursor:pointer;min-height:40px}
.fav-btn{position:absolute;right:10px;top:10px;border:0;border-radius:50%;width:40px;height:40px;background:#fffdf2;color:#8a682b;font-size:25px;cursor:pointer;box-shadow:0 2px 8px #0002;z-index:3}.high-contrast{filter:contrast(1.18)}
#backTop{display:none;position:fixed;left:18px;bottom:20px;z-index:25;border:0;border-radius:50%;width:44px;height:44px;background:#30291e;color:white;font-size:22px;cursor:pointer}
#nawa-toast{position:fixed;left:50%;bottom:78px;transform:translateX(-50%);background:#30291e;color:#fff;padding:12px 18px;border-radius:12px;opacity:0;pointer-events:none;z-index:100;transition:opacity .2s}#nawa-toast.show{opacity:1}
@media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;transition:none!important;animation:none!important}}
</style>
</head><body>
<a class="skip-link" href="#maincontent">Skip to main content</a>
<div class="topline">QUALITY HOME APPLIANCES · FRIENDLY SERVICE · URLABARI, NEPAL</div>
<header><a href="{{ url_for('home') }}"><div class="brand">⚡ NAWADURGA <span>ELECTRONICS</span></div><div class="tag">Your home. Smarter living.</div></a>
<nav><a href="{{ url_for('home') }}">Home</a><a href="{{ url_for('home') }}#products">Products</a><a href="{{ url_for('contact') }}">Contact</a>
{% if admin %}<a href="{{ url_for('admin') }}">Dashboard</a><a href="{{ url_for('logout') }}">Logout</a>{% else %}<a href="{{ url_for('login') }}">Admin</a>{% endif %}</nav></header>
<main id="maincontent" tabindex="-1">
<div class="access-tools" aria-label="Accessibility tools"><button type="button" onclick="changeFont(-1)" aria-label="Decrease text size">A−</button><button type="button" onclick="changeFont(1)" aria-label="Increase text size">A+</button><button type="button" onclick="toggleContrast()" aria-label="Toggle high contrast">◐ Contrast</button></div>
{% with messages=get_flashed_messages() %}{% for m in messages %}<div class="notice">{{m}}</div>{% endfor %}{% endwith %}
{{ content|safe }}
</main>
<footer><b>⚡ Nawadurga Electronics</b><br>{{ location }}<br>Call / WhatsApp: {{ display_phone }}<br><a href="https://www.google.com/maps/search/?api=1&query=Urlabari%2C%20Morang%2C%20Nepal" target="_blank" rel="noopener">Open shop location in Google Maps</a><br><a href="/contact">Contact / Request a price</a> · <a href="/faq">FAQs</a> · <a href="/privacy">Privacy</a><br><span style="color:#c9c0ae">Please confirm current price, stock and delivery with our shop.</span></footer>
<button id="backTop" onclick="window.scrollTo({top:0,behavior:'smooth'})" aria-label="Back to top">↑</button>
<a class="wa" href="https://wa.me/{{ phone }}" target="_blank" rel="noopener">💬 Chat with our shop</a>
<script>
(function(){
 const root=document.documentElement;
 let size=Number(localStorage.getItem('nawa-font-size')||100);root.style.fontSize=size+'%';
 window.changeFont=function(delta){size=Math.max(90,Math.min(125,size+delta*5));root.style.fontSize=size+'%';localStorage.setItem('nawa-font-size',size)};
 window.toggleContrast=function(){document.body.classList.toggle('high-contrast');localStorage.setItem('nawa-contrast',document.body.classList.contains('high-contrast')?'1':'0')};
 if(localStorage.getItem('nawa-contrast')==='1')document.body.classList.add('high-contrast');
 const fav=()=>JSON.parse(localStorage.getItem('nawa-favs')||'[]');
 document.querySelectorAll('.card').forEach(card=>{
   const link=card.querySelector('a[href*="/product/"]');if(!link)return;
   const href=link.getAttribute('href');const b=document.createElement('button');b.className='fav-btn';b.type='button';b.setAttribute('aria-label','Add to favourites');
   const paint=()=>{b.textContent=fav().includes(href)?'♥':'♡';b.setAttribute('aria-pressed',fav().includes(href)?'true':'false')};paint();
   b.addEventListener('click',e=>{e.preventDefault();e.stopPropagation();let a=fav();a=a.includes(href)?a.filter(x=>x!==href):[...a,href];localStorage.setItem('nawa-favs',JSON.stringify(a));paint();toast(a.includes(href)?'Saved to favourites':'Removed from favourites')});
   const photo=card.querySelector('.card-photo');if(photo)photo.appendChild(b);
 });
 document.querySelectorAll('a[href*="/product/"]').forEach(a=>{a.addEventListener('click',()=>{let r=JSON.parse(localStorage.getItem('nawa-recent')||'[]');r=[a.getAttribute('href'),...r.filter(x=>x!==a.getAttribute('href'))].slice(0,8);localStorage.setItem('nawa-recent',JSON.stringify(r))})});
 window.toast=function(t){let n=document.getElementById('nawa-toast');if(!n){n=document.createElement('div');n.id='nawa-toast';document.body.appendChild(n)}n.textContent=t;n.classList.add('show');setTimeout(()=>n.classList.remove('show'),1800)};
 const top=document.getElementById('backTop');window.addEventListener('scroll',()=>{if(top)top.style.display=window.scrollY>400?'block':'none'});
 document.addEventListener('keydown',e=>{if(e.key==='/'&&!['INPUT','TEXTAREA'].includes(document.activeElement.tagName)){let q=document.querySelector('input[name=q]');if(q){e.preventDefault();q.focus()}}});
})();
</script>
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
    brand = request.args.get("brand", "")
    search = request.args.get("q", "").strip()
    sort = request.args.get("sort", "newest")
    min_price = request.args.get("min_price", "").strip()
    max_price = request.args.get("max_price", "").strip()
    where = ["available=1"]
    args = []
    if category in CATEGORIES:
        where.append("category=?"); args.append(category)
    if brand:
        where.append("brand=?"); args.append(brand)
    if search:
        where.append("(name LIKE ? OR brand LIKE ? OR category LIKE ? OR description LIKE ?)")
        term = f"%{search}%"; args.extend([term, term, term, term])
    try:
        if min_price: where.append("price>=?"); args.append(float(min_price))
    except ValueError: min_price = ""
    try:
        if max_price: where.append("price<=?"); args.append(float(max_price))
    except ValueError: max_price = ""
    order = {"price_low":"price ASC", "price_high":"price DESC", "popular":"best_selling DESC, views DESC", "newest":"id DESC"}.get(sort, "id DESC")
    with db() as conn:
        products = conn.execute("SELECT * FROM products WHERE " + " AND ".join(where) + " ORDER BY " + order, args).fetchall()
        new_arrivals = conn.execute("SELECT * FROM products WHERE available=1 AND new_arrival=1 ORDER BY id DESC LIMIT 8").fetchall()
        best_sellers = conn.execute("SELECT * FROM products WHERE available=1 AND best_selling=1 ORDER BY views DESC LIMIT 8").fetchall()
        brands = [r[0] for r in conn.execute("SELECT DISTINCT brand FROM products WHERE available=1 AND brand!='' ORDER BY brand").fetchall()]
        pics = {p["id"]: conn.execute("SELECT filename FROM product_images WHERE product_id=? ORDER BY id", (p["id"],)).fetchall() for p in products}
        featured_pics = {p["id"]: conn.execute("SELECT filename FROM product_images WHERE product_id=? ORDER BY id LIMIT 1", (p["id"],)).fetchone() for p in new_arrivals + best_sellers}
    template = r"""
    <section class="hero"><div class="eyebrow">Welcome to Nawadurga Electronics · Urlabari</div>
    <h1>Beautiful homes.<br>Smarter choices.</h1>
    <p>Explore trusted home appliances, compare prices and find the right product for your home. Visit our Urlabari showroom or ask us on WhatsApp.</p>
    <a class="btn" href="#products">Explore products →</a> <a class="btn dark" href="{{maps_link}}" target="_blank" rel="noopener">📍 Find our shop</a></section>
    {% if new_arrivals %}<div class="section-head"><div><h2>✨ New arrivals</h2><p>Fresh additions to our showroom.</p></div></div><div class="grid">{% for p in new_arrivals %}<a class="card" href="{{url_for('product_detail',product_id=p.id)}}"><div class="card-photo">{% if featured_pics[p.id] %}<img src="{{img(featured_pics[p.id]['filename'])}}" alt="{{p.name}}">{% else %}<span class="placeholder">⚡</span>{% endif %}</div><div class="pad"><span class="pill">NEW ARRIVAL</span><h3>{{p.name}}</h3><div class="price">Rs. {{'{:,.0f}'.format(p.price)}} </div></div></a>{% endfor %}</div>{% endif %}
    {% if best_sellers %}<div class="section-head"><div><h2>🏆 Best sellers</h2><p>Popular picks from our catalogue.</p></div></div><div class="grid">{% for p in best_sellers %}<a class="card" href="{{url_for('product_detail',product_id=p.id)}}"><div class="card-photo">{% if featured_pics[p.id] %}<img src="{{img(featured_pics[p.id]['filename'])}}" alt="{{p.name}}">{% else %}<span class="placeholder">⚡</span>{% endif %}</div><div class="pad"><span class="pill">BEST SELLER</span><h3>{{p.name}}</h3><div class="price">Rs. {{'{:,.0f}'.format(p.price)}} </div></div></a>{% endfor %}</div>{% endif %}
    <div class="section-head" id="products"><div><h2>Shop all products</h2><p>Search, filter by brand and price, or compare products.</p></div><a class="btn" href="{{url_for('contact')}}">Request a price list</a></div>
    <div class="filters"><a class="{{'active' if not selected else ''}}" href="/">All products</a>{% for c in categories %}<a class="{{'active' if selected==c else ''}}" href="/?category={{c|urlencode}}">{{c}}</a>{% endfor %}</div>
    <form class="filter-panel" method="get" action="/"><div class="admin-grid"><div><label for="smartq">Smart search</label><input id="smartq" name="q" value="{{search}}" placeholder="Search brand, model or product…"></div><div><label for="brand">Company / brand</label><select id="brand" name="brand"><option value="">All companies</option>{% for b in brands %}<option {{'selected' if b==selected_brand else ''}}>{{b}}</option>{% endfor %}</select></div><div><label for="minp">Minimum price (NPR)</label><input id="minp" type="number" min="0" name="min_price" value="{{min_price}}" placeholder="From"></div><div><label for="maxp">Maximum price (NPR)</label><input id="maxp" type="number" min="0" name="max_price" value="{{max_price}}" placeholder="To"></div><div><label for="sort">Sort price list</label><select id="sort" name="sort"><option value="newest" {{'selected' if sort=='newest' else ''}}>Newest first</option><option value="price_low" {{'selected' if sort=='price_low' else ''}}>Price: low to high</option><option value="price_high" {{'selected' if sort=='price_high' else ''}}>Price: high to low</option><option value="popular" {{'selected' if sort=='popular' else ''}}>Popular first</option></select></div></div>{% if selected %}<input type="hidden" name="category" value="{{selected}}">{% endif %}<button class="btn blue">Apply filters</button> <a class="btn dark" href="/#products">Clear filters</a></form>
    <form id="compareForm" action="{{url_for('compare')}}" method="get"><div class="grid">{% for p in products %}<article class="card"><a href="{{url_for('product_detail',product_id=p.id)}}"><div class="card-photo"><div class="badges">{% if p.original_price and p.original_price>p.price %}<span class="pill sale">{{(((p.original_price-p.price)/p.original_price)*100)|round|int}}% OFF</span>{% endif %}{% if p.new_arrival %}<span class="pill">NEW</span>{% endif %}{% if p.best_selling %}<span class="pill">POPULAR</span>{% endif %}</div>{% if pics[p.id] %}<img src="{{img(pics[p.id][0].filename)}}" alt="{{p.name}}">{% else %}<span class="placeholder">⚡</span>{% endif %}</div></a><div class="pad"><div class="category">{{p.category}} · {{p.brand or 'Various brands'}}</div><h3><a href="{{url_for('product_detail',product_id=p.id)}}">{{p.name}}</a></h3><div class="desc">{{p.description[:90]}}</div><div class="price">{% if p.price %}Rs. {{'{:,.0f}'.format(p.price)}}{% else %}Ask for price{% endif %}{% if p.original_price and p.original_price>p.price %}<span class="old-price">Rs. {{'{:,.0f}'.format(p.original_price)}}</span>{% endif %}</div><label><input type="checkbox" name="id" value="{{p.id}}" class="compare-check"> Compare this product</label><a class="btn blue" href="{{url_for('product_detail',product_id=p.id)}}">View details →</a></div></article>{% endfor %}</div><div class="comparebar"><span id="compareCount">Select up to 4 products to compare</span><button class="btn" type="submit">Compare selected</button></div></form>
    {% if not products %}<div class="notice">No matching products. Try changing your filters or contact us for today's price list.</div>{% endif %}
    <script>const checks=[...document.querySelectorAll('.compare-check')];const count=document.getElementById('compareCount');checks.forEach(c=>c.addEventListener('change',()=>{let chosen=checks.filter(x=>x.checked);if(chosen.length>4){c.checked=false;chosen=checks.filter(x=>x.checked)}count.textContent=chosen.length?chosen.length+' product(s) selected':'Select up to 4 products to compare'}));</script>
    """
    maps_link = "https://www.google.com/maps/search/?api=1&query=" + quote(SHOP_LOCATION)
    return page("Home", template, products=products, pics=pics, categories=CATEGORIES, selected=category,
                selected_brand=brand, search=search, min_price=min_price, max_price=max_price, sort=sort,
                brands=brands, new_arrivals=new_arrivals, best_sellers=best_sellers,
                featured_pics=featured_pics, img=image_url, maps_link=maps_link)


@app.route("/compare")
def compare():
    ids=[]
    for value in request.args.getlist("id")[:4]:
        try: ids.append(int(value))
        except ValueError: pass
    if len(ids)<2:
        flash("Select at least two products to compare.")
        return redirect(url_for("home"))
    marks=",".join("?" for _ in ids)
    with db() as conn:
        products=conn.execute(f"SELECT * FROM products WHERE id IN ({marks}) AND available=1", ids).fetchall()
        images={p["id"]:conn.execute("SELECT filename FROM product_images WHERE product_id=? ORDER BY id LIMIT 1",(p["id"],)).fetchone() for p in products}
    template=r"""<h1>Product comparison</h1><p class="muted">Compare company, price, category and features side by side.</p><div class="table-wrap"><table><tr><th>Details</th>{% for p in products %}<th>{{p.name}}</th>{% endfor %}</tr><tr><th>Photo</th>{% for p in products %}<td>{% if images[p.id] %}<img src="{{img(images[p.id]['filename'])}}" style="width:120px;height:100px;object-fit:contain" alt="{{p.name}}">{% endif %}</td>{% endfor %}</tr><tr><th>Company</th>{% for p in products %}<td>{{p.brand or '—'}}</td>{% endfor %}</tr><tr><th>Category</th>{% for p in products %}<td>{{p.category}}</td>{% endfor %}</tr><tr><th>Price</th>{% for p in products %}<td><b>Rs. {{'{:,.0f}'.format(p.price)}}</b>{% if p.original_price>p.price %}<br><span class="old-price">Rs. {{'{:,.0f}'.format(p.original_price)}}</span>{% endif %}</td>{% endfor %}</tr><tr><th>Description</th>{% for p in products %}<td>{{p.description}}</td>{% endfor %}</tr></table></div><p><a class="btn dark" href="/">Back to products</a></p>"""
    return page("Compare products",template,products=products,images=images,img=image_url)


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    with db() as conn:
        p = conn.execute("SELECT * FROM products WHERE id=? AND available=1", (product_id,)).fetchone()
        if not p:
            abort(404)
        conn.execute("UPDATE products SET views=views+1 WHERE id=?", (product_id,))
        pics = conn.execute("SELECT filename FROM product_images WHERE product_id=? ORDER BY id",
                            (product_id,)).fetchall()
    photos = [image_url(row["filename"]) for row in pics]
    first = photos[0] if photos else ""
    msg = f"Namaste Nawadurga Electronics! 🙏\nI am interested in this product:\n📦 Product: {p['name']}\n🏷️ Brand: {p['brand'] or 'Please confirm'}\n💰 Listed price: NPR {p['price']:,.0f}\n📍 Shop: Urlabari, Morang\n\nCould you please confirm today’s best price, discount, stock availability, warranty and delivery details? Thank you!"
    wa_link = "https://wa.me/" + SHOP_PHONE + "?text=" + quote(msg)
    template = r"""
    <p class="muted"><a href="/">Home</a> / {{p.category}} / {{p.name}}</p>
    <section class="product-layout"><div><div class="gallery-main" onclick="openZoom()">
    {% if first %}<img id="mainPhoto" src="{{first}}" alt="{{p.name}}">{% else %}<span class="placeholder">⚡</span>{% endif %}</div>
    {% if photos|length>1 %}<div class="thumbs">{% for photo in photos %}<img src="{{photo}}" class="{{'selected' if loop.first else ''}}" onclick="changePhoto(this)" alt="Product photo {{loop.index}}">{% endfor %}</div>{% endif %}
    <p class="muted" style="font-size:12px">Tap the main photo to zoom. Select thumbnails to view other photos.</p></div>
    <div class="detail"><div class="category">{{p.category}}{% if p.brand %} · {{p.brand}}{% endif %}</div><h1>{{p.name}}</h1>
    {% if p.new_arrival %}<span class="pill">NEW ARRIVAL</span>{% endif %}{% if p.best_selling %}<span class="pill">BEST SELLER</span>{% endif %}{% if p.original_price and p.original_price>p.price %}<span class="pill sale">{{(((p.original_price-p.price)/p.original_price)*100)|round|int}}% OFF</span>{% endif %}
    <div class="price">{% if p.price %}Rs. {{'{:,.0f}'.format(p.price)}}{% else %}Ask for price{% endif %}{% if p.original_price and p.original_price>p.price %}<span class="old-price">Rs. {{'{:,.0f}'.format(p.original_price)}}</span>{% endif %}</div>
    <p>{{p.description or 'Contact our shop for product details, warranty and availability.'}}</p>
    <a class="btn blue" href="{{wa_link}}" target="_blank" rel="noopener">💬 Get today’s best price on WhatsApp</a>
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
        brand = request.form.get("brand", "").strip()
        try: original_price = max(0, float(request.form.get("original_price") or 0))
        except ValueError: original_price = 0
        new_arrival = 1 if request.form.get("new_arrival") else 0
        best_selling = 1 if request.form.get("best_selling") else 0
        if not name or category not in CATEGORIES:
            flash("Please enter a product name and choose a valid category.")
            return redirect(url_for("admin"))
        files = save_uploads(request.files.getlist("photos"))
        with db() as conn:
            cur = conn.execute(
                "INSERT INTO products(name,category,price,description,image_url,brand,original_price,new_arrival,best_selling) VALUES(?,?,?,?,?,?,?,?,?)",
                (name, category, price, description, files[0] if files else "", brand, original_price, new_arrival, best_selling)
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
    <div><label>Company / brand</label><input name="brand" placeholder="e.g. Samsung, LG, CG"></div>
    <div><label>Selling price in NPR</label><input name="price" type="number" min="0" step="1" placeholder="0"></div>
    <div><label>Original price (for discount badge)</label><input name="original_price" type="number" min="0" step="1" placeholder="Optional"></div></div>
    <label>Description, model, warranty</label><textarea name="description" rows="4" placeholder="Add product details..."></textarea>
    <label><input type="checkbox" name="new_arrival"> Show in New Arrivals</label><label><input type="checkbox" name="best_selling"> Show in Best Sellers</label>
    <label>Upload product photos (select multiple)</label><input type="file" name="photos" accept="image/*" multiple>
    <p class="muted" style="font-size:12px">Accepted: JPG, PNG, WEBP, GIF. Maximum total request size: 12 MB.</p>
    <button class="btn blue">＋ Add product</button></form>
    <div class="section-head"><div><h2>Existing products</h2><p>Edit details or remove items from your catalogue.</p></div><a class="btn dark" href="{{url_for('export_products')}}">↓ Export CSV</a></div>
    {% if products %}<div class="table-wrap"><table><tr><th>Product</th><th>Category</th><th>Price</th><th>Photos</th><th>Manage</th></tr>
    {% for p in products %}<tr><td><b>{{p.name}}</b></td><td>{{p.category}}</td><td>Rs. {{'{:,.0f}'.format(p.price)}}</td><td>{{counts[p.id]}}</td>
    <td><a class="btn blue" href="{{url_for('edit_product',product_id=p.id)}}">Edit</a></td></tr>{% endfor %}</table></div>
    {% else %}<div class="notice">No products yet. Add your first product above.</div>{% endif %}
    """
    return page("Admin dashboard", template, products=products, counts=counts, categories=CATEGORIES)


@app.route("/admin/export.csv")
def export_products():
    if not admin_required():
        return redirect(url_for("login"))
    import csv
    from io import StringIO
    from flask import Response
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Name", "Category", "Brand", "Selling price NPR", "Original price NPR", "Description", "New arrival", "Best seller", "Available", "Views"])
    with db() as conn:
        rows = conn.execute("SELECT id,name,category,brand,price,original_price,description,new_arrival,best_selling,available,views FROM products ORDER BY id").fetchall()
        for row in rows:
            writer.writerow(list(row))
    return Response("\ufeff" + output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=nawadurga-products.csv"})


@app.route("/faq")
def faq():
    return page("FAQs", r"""<h1>Frequently asked questions</h1><div class="panel">
    <h3>How do I check the latest price?</h3><p>Open a product and use its WhatsApp enquiry button to ask our team for the current price.</p>
    <h3>Can I compare products?</h3><p>Yes. Select products in the catalogue and use Compare selected.</p>
    <h3>Are all products in stock?</h3><p>Online listings are indicative. Please confirm stock and delivery with the shop.</p>
    <h3>Where is the shop?</h3><p>We are in Urlabari, Morang, Nepal. Use the Google Maps link in the footer.</p>
    <h3>How can I request a product?</h3><p>Contact us on WhatsApp or use the contact form.</p></div>""")


@app.route("/privacy")
def privacy():
    return page("Privacy", r"""<h1>Privacy information</h1><div class="panel"><p>This website stores product catalogue information and contact enquiries submitted through its forms. It uses browser local storage only for optional favourites, recently viewed products, text-size and contrast preferences.</p><p>When you choose WhatsApp, your message is opened in WhatsApp. Do not submit passwords or sensitive personal information through the enquiry form.</p><p>For questions about your enquiry, contact Nawadurga Electronics through the WhatsApp link.</p></div>""")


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
        brand = request.form.get("brand", "").strip()
        try: original_price = max(0, float(request.form.get("original_price") or 0))
        except ValueError: original_price = 0
        new_arrival = 1 if request.form.get("new_arrival") else 0
        best_selling = 1 if request.form.get("best_selling") else 0
        if not name or category not in CATEGORIES:
            flash("Please enter a product name and choose a valid category.")
            return redirect(url_for("edit_product", product_id=product_id))
        new_files = save_uploads(request.files.getlist("photos"))
        remove_ids = request.form.getlist("remove_photos")
        with db() as conn:
            conn.execute("UPDATE products SET name=?,category=?,price=?,description=?,brand=?,original_price=?,new_arrival=?,best_selling=? WHERE id=?",
                         (name, category, price, description, brand, original_price, new_arrival, best_selling, product_id))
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
    <div><label>Company / brand</label><input name="brand" value="{{p.brand}}"></div>
    <div><label>Selling price in NPR</label><input name="price" type="number" min="0" step="1" value="{{p.price}}"></div>
    <div><label>Original price</label><input name="original_price" type="number" min="0" step="1" value="{{p.original_price}}"></div></div>
    <label>Description / model / warranty</label><textarea name="description" rows="4">{{p.description}}</textarea>
    <label><input type="checkbox" name="new_arrival" {{'checked' if p.new_arrival else ''}}> Show in New Arrivals</label><label><input type="checkbox" name="best_selling" {{'checked' if p.best_selling else ''}}> Show in Best Sellers</label>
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
