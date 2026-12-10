import os
import sqlite3
from functools import wraps
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "craftconnect.db"
UPLOAD_DIR = BASE_DIR / "static" / "uploads"
IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
MODEL_EXTENSIONS = {"glb", "gltf", "obj", "stl"}

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-development-secret")
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
app.config["UPLOAD_FOLDER"] = str(UPLOAD_DIR)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            description TEXT NOT NULL,
            price REAL NOT NULL,
            category TEXT NOT NULL,
            image TEXT,
            model TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            contact_name TEXT NOT NULL,
            phone TEXT,
            email TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def allowed_file(filename, extensions):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in extensions

def save_upload(file, extensions):
    if not file or not file.filename:
        return None
    if not allowed_file(file.filename, extensions):
        return None
    filename = secure_filename(file.filename)
    # Avoid overwriting an existing upload.
    stem, suffix = os.path.splitext(filename)
    candidate = filename
    counter = 1
    while (UPLOAD_DIR / candidate).exists():
        candidate = f"{stem}_{counter}{suffix}"
        counter += 1
    file.save(UPLOAD_DIR / candidate)
    return candidate

@app.route("/")
def index():
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    sql = "SELECT products.*, users.name AS seller FROM products JOIN users ON users.id=products.user_id WHERE 1=1"
    params = []
    if search:
        sql += " AND (products.name LIKE ? OR products.description LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if category:
        sql += " AND products.category = ?"
        params.append(category)
    sql += " ORDER BY products.created_at DESC"
    with get_db() as db:
        products = db.execute(sql, params).fetchall()
        categories = db.execute("SELECT DISTINCT category FROM products ORDER BY category").fetchall()
    return render_template("index.html", products=products, categories=categories, q=search, selected_category=category)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 6:
            flash("Enter your name and email, and use a password of at least 6 characters.", "danger")
        else:
            try:
                with get_db() as db:
                    db.execute("INSERT INTO users(name,email,password) VALUES(?,?,?)",
                               (name, email, generate_password_hash(password)))
                flash("Registration successful. Please log in.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That email address is already registered.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with get_db() as db:
            user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    with get_db() as db:
        products = db.execute("SELECT * FROM products WHERE user_id=? ORDER BY id DESC",
                              (session["user_id"],)).fetchall()
        contacts = db.execute("SELECT * FROM contacts WHERE user_id=? ORDER BY id DESC",
                              (session["user_id"],)).fetchall()
    return render_template("dashboard.html", products=products, contacts=contacts)

@app.route("/product/new", methods=["GET", "POST"])
@app.route("/product/<int:product_id>/edit", methods=["GET", "POST"])
@login_required
def product_form(product_id=None):
    product = None
    if product_id is not None:
        with get_db() as db:
            product = db.execute("SELECT * FROM products WHERE id=? AND user_id=?",
                                 (product_id, session["user_id"])).fetchone()
        if product is None:
            abort(404)
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "").strip()
        try:
            price = float(request.form.get("price", ""))
        except ValueError:
            price = -1
        if not name or not description or not category or price < 0:
            flash("Please complete all required fields and enter a valid price.", "danger")
        else:
            image = save_upload(request.files.get("image"), IMAGE_EXTENSIONS)
            model = save_upload(request.files.get("model"), MODEL_EXTENSIONS)
            with get_db() as db:
                if product:
                    image = image or product["image"]
                    model = model or product["model"]
                    db.execute("""UPDATE products SET name=?,description=?,price=?,category=?,image=?,model=?
                                  WHERE id=? AND user_id=?""",
                               (name, description, price, category, image, model, product_id, session["user_id"]))
                else:
                    db.execute("""INSERT INTO products(user_id,name,description,price,category,image,model)
                                  VALUES(?,?,?,?,?,?,?)""",
                               (session["user_id"], name, description, price, category, image, model))
            flash("Product saved successfully.", "success")
            return redirect(url_for("dashboard"))
    return render_template("product_form.html", product=product)

@app.route("/product/<int:product_id>")
def product_detail(product_id):
    with get_db() as db:
        product = db.execute("""SELECT products.*, users.name AS seller FROM products
                                JOIN users ON users.id=products.user_id WHERE products.id=?""",
                             (product_id,)).fetchone()
    if product is None:
        abort(404)
    return render_template("product_detail.html", product=product)

@app.route("/product/<int:product_id>/delete", methods=["POST"])
@login_required
def delete_product(product_id):
    with get_db() as db:
        db.execute("DELETE FROM products WHERE id=? AND user_id=?", (product_id, session["user_id"]))
    flash("Product deleted.", "success")
    return redirect(url_for("dashboard"))

@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        message = request.form.get("message", "").strip()
        if name and email and message:
            with get_db() as db:
                db.execute("INSERT INTO messages(name,email,message) VALUES(?,?,?)", (name,email,message))
            flash("Your message has been sent.", "success")
            return redirect(url_for("contact"))
        flash("Please fill in every field.", "danger")
    return render_template("contact.html")

@app.route("/contacts/add", methods=["POST"])
@login_required
def add_contact():
    name = request.form.get("contact_name", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()
    if name:
        with get_db() as db:
            db.execute("INSERT INTO contacts(user_id,contact_name,phone,email) VALUES(?,?,?,?)",
                       (session["user_id"], name, phone, email))
        flash("Contact added.", "success")
    else:
        flash("Contact name is required.", "danger")
    return redirect(url_for("dashboard"))

@app.route("/contacts/<int:contact_id>/delete", methods=["POST"])
@login_required
def delete_contact(contact_id):
    with get_db() as db:
        db.execute("DELETE FROM contacts WHERE id=? AND user_id=?", (contact_id, session["user_id"]))
    flash("Contact removed.", "success")
    return redirect(url_for("dashboard"))

@app.errorhandler(413)
def too_large(_error):
    flash("Upload is too large. Maximum request size is 20 MB.", "danger")
    return redirect(request.referrer or url_for("dashboard"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
