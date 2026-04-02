from flask import Flask, render_template, request, jsonify, session, redirect, url_for, send_from_directory
import requests
import os
import sqlite3
import secrets
from werkzeug.utils import secure_filename
from urllib.parse import urlencode

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "rbxmarket_secret_2024")

# ── Roblox OAuth2 config ─────────────────────────────────────────────────────
ROBLOX_CLIENT_ID     = os.environ.get("ROBLOX_CLIENT_ID", "")
ROBLOX_CLIENT_SECRET = os.environ.get("ROBLOX_CLIENT_SECRET", "")
ROBLOX_REDIRECT_URI  = os.environ.get("ROBLOX_REDIRECT_URI", "http://localhost:5000/auth/callback")

ROBLOX_AUTH_URL  = "https://apis.roblox.com/oauth/v1/authorize"
ROBLOX_TOKEN_URL = "https://apis.roblox.com/oauth/v1/token"
ROBLOX_USERINFO  = "https://apis.roblox.com/oauth/v1/userinfo"

# ── Storage ──────────────────────────────────────────────────────────────────
BASE_DIR   = os.environ.get("PERSISTENT_DIR", os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads", "models")
LOGO_DIR   = os.path.join(BASE_DIR, "uploads", "logos")
DB_PATH    = os.path.join(BASE_DIR, "database.db")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(LOGO_DIR, exist_ok=True)

ALLOWED_MODELS = {"rbxm", "rbxmx"}
ALLOWED_IMAGES = {"png", "jpg", "jpeg", "gif", "webp", "svg"}

# ── DB ───────────────────────────────────────────────────────────────────────
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS models (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, description TEXT,
            price_type TEXT DEFAULT 'free', price INTEGER DEFAULT 0,
            category TEXT DEFAULT 'Other', file TEXT NOT NULL,
            thumbnail TEXT DEFAULT '', author TEXT NOT NULL,
            author_id TEXT NOT NULL, downloads INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP)""")
        db.execute("""CREATE TABLE IF NOT EXISTS site_settings (
            key TEXT PRIMARY KEY, value TEXT)""")
        db.commit()

init_db()

def get_setting(key, default=""):
    with get_db() as db:
        row = db.execute("SELECT value FROM site_settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

def set_setting(key, value):
    with get_db() as db:
        db.execute("INSERT OR REPLACE INTO site_settings (key,value) VALUES (?,?)", (key, value))
        db.commit()

def allowed_model(fn): return "." in fn and fn.rsplit(".",1)[1].lower() in ALLOWED_MODELS
def allowed_image(fn): return "." in fn and fn.rsplit(".",1)[1].lower() in ALLOWED_IMAGES

# ── Routes ───────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    with get_db() as db:
        models = [dict(m) for m in db.execute(
            "SELECT * FROM models ORDER BY created_at DESC").fetchall()]
    return render_template("index.html",
        logged_in = "user_id" in session,
        username  = session.get("username", ""),
        avatar    = session.get("avatar", ""),
        models    = models,
        site_logo = get_setting("site_logo"),
        client_id_set = bool(ROBLOX_CLIENT_ID)
    )

# ── OAuth Login ──────────────────────────────────────────────────────────────
@app.route("/auth/login")
def auth_login():
    state = secrets.token_urlsafe(16)
    session["oauth_state"] = state
    params = {
        "client_id": ROBLOX_CLIENT_ID,
        "redirect_uri": ROBLOX_REDIRECT_URI,
        "response_type": "code",
        "scope": "openid profile",
        "state": state,
    }
    return redirect(f"{ROBLOX_AUTH_URL}?{urlencode(params)}")

@app.route("/auth/callback")
def auth_callback():
    code  = request.args.get("code")
    state = request.args.get("state")

    if not code or state != session.get("oauth_state"):
        return redirect(url_for("index"))

    # Échange du code contre un token
    try:
        resp = requests.post(ROBLOX_TOKEN_URL, data={
            "client_id":     ROBLOX_CLIENT_ID,
            "client_secret": ROBLOX_CLIENT_SECRET,
            "grant_type":    "authorization_code",
            "code":          code,
            "redirect_uri":  ROBLOX_REDIRECT_URI,
        }, timeout=10)
        tokens = resp.json()
        access_token = tokens.get("access_token")
        if not access_token:
            return redirect(url_for("index"))

        # Récupère les infos utilisateur
        user_resp = requests.get(ROBLOX_USERINFO, headers={
            "Authorization": f"Bearer {access_token}"
        }, timeout=10)
        user = user_resp.json()

        session["user_id"]  = user.get("sub")
        session["username"] = user.get("preferred_username") or user.get("name", "")
        session["avatar"]   = user.get("picture", "")

    except Exception as e:
        print("OAuth error:", e)

    return redirect(url_for("index"))

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

# ── Models ───────────────────────────────────────────────────────────────────
@app.route("/upload_model", methods=["POST"])
def upload_model():
    if "user_id" not in session:
        return jsonify({"success": False, "error": "Non connecté"})
    name       = request.form.get("model_name", "").strip()
    desc       = request.form.get("description", "").strip()
    price_type = request.form.get("price_type", "free")
    price      = request.form.get("price", "0")
    category   = request.form.get("category", "Other").strip()
    if not name:
        return jsonify({"success": False, "error": "Nom requis"})
    mf = request.files.get("model_file")
    if not mf or not allowed_model(mf.filename):
        return jsonify({"success": False, "error": "Fichier .rbxm/.rbxmx requis"})
    mfn = secure_filename(f"{session['user_id']}_{mf.filename}")
    mf.save(os.path.join(UPLOAD_DIR, mfn))
    tp = ""
    tf = request.files.get("thumbnail")
    if tf and allowed_image(tf.filename):
        tfn = secure_filename(f"thumb_{session['user_id']}_{tf.filename}")
        tf.save(os.path.join(UPLOAD_DIR, tfn))
        tp = tfn
    rp = 0
    if price_type == "paid":
        try: rp = int(price)
        except: pass
    with get_db() as db:
        cur = db.execute("""INSERT INTO models
            (name,description,price_type,price,category,file,thumbnail,author,author_id)
            VALUES (?,?,?,?,?,?,?,?,?)""",
            (name,desc,price_type,rp,category,mfn,tp,session["username"],session["user_id"]))
        db.commit()
        model = dict(db.execute("SELECT * FROM models WHERE id=?", (cur.lastrowid,)).fetchone())
    return jsonify({"success": True, "model": model})

@app.route("/upload_logo", methods=["POST"])
def upload_logo():
    if "user_id" not in session:
        return jsonify({"success": False, "error": "Non connecté"})
    logo = request.files.get("logo")
    if not logo or not allowed_image(logo.filename):
        return jsonify({"success": False, "error": "Image requise"})
    fn = secure_filename(f"logo_{session['user_id']}_{logo.filename}")
    logo.save(os.path.join(LOGO_DIR, fn))
    set_setting("site_logo", fn)
    return jsonify({"success": True, "logo_path": fn})

@app.route("/uploads/models/<path:filename>")
def serve_model(filename): return send_from_directory(UPLOAD_DIR, filename)

@app.route("/uploads/logos/<path:filename>")
def serve_logo(filename): return send_from_directory(LOGO_DIR, filename)

@app.route("/download/<int:model_id>")
def download_model(model_id):
    with get_db() as db:
        m = db.execute("SELECT * FROM models WHERE id=?", (model_id,)).fetchone()
        if not m: return "Introuvable", 404
        db.execute("UPDATE models SET downloads=downloads+1 WHERE id=?", (model_id,))
        db.commit()
    return send_from_directory(UPLOAD_DIR, m["file"], as_attachment=True)

@app.route("/privacy")
def privacy():
    return render_template("privacy.html")

@app.route("/terms")
def terms():
    return render_template("terms.html")

if __name__ == "__main__":
    print("→ http://localhost:5000")
    app.run(debug=False, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
