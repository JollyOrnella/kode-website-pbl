from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = "supersecretkey"

# Database
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

# Flask-Login
login_manager = LoginManager()
login_manager.login_view = "login"
login_manager.login_message = "Silakan login untuk mengakses halaman ini."
login_manager.login_message_category = "info"
login_manager.init_app(app)

# MODELS
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # mahasiswa / konselor / admin

class Keluhan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    judul = db.Column(db.String(200), nullable=False)
    kategori = db.Column(db.String(50), nullable=False)
    deskripsi = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), default='Menunggu')  # Menunggu / Diproses / Selesai
    tanggal_dibuat = db.Column(db.DateTime, default=datetime.utcnow)
    tanggal_direspon = db.Column(db.DateTime, nullable=True)
    
    # Foreign Keys
    mahasiswa_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    konselor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    
    # Relationships
    mahasiswa = db.relationship('User', foreign_keys=[mahasiswa_id])
    konselor = db.relationship('User', foreign_keys=[konselor_id])

class ResponKeluhan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    pesan = db.Column(db.Text, nullable=False)
    tanggal_respon = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Foreign Keys
    keluhan_id = db.Column(db.Integer, db.ForeignKey('keluhan.id'), nullable=False)
    konselor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    
    # Relationships
    keluhan = db.relationship('Keluhan', backref='respon')
    konselor = db.relationship('User', foreign_keys=[konselor_id])

# FIX: gunakan db.session.get() agar sesuai dengan SQLAlchemy 2.x
@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except Exception as e:
        print(f"[ERROR] Gagal load user_id {user_id}: {e}")
        return None

# ROUTES DASAR
@app.route("/")
def home():
    try:
        return render_template("home.html")
    except Exception as e:
        print(f"[ERROR] Home template error: {e}")
        return """
        <!DOCTYPE html>
        <html>
        <head>
            <title>Sistem Konseling</title>
            <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
        </head>
        <body>
            <div class="container mt-4">
                <h1>Sistem Konseling Online</h1>
                <div class="alert alert-info">
                    <p>Selamat datang di Sistem Konseling Online</p>
                </div>
                <a href="/login" class="btn btn-primary me-2">Login</a>
                <a href="/register" class="btn btn-secondary">Register</a>
            </div>
        </body>
        </html>
        """

# Testing route
@app.route("/test")
def test():
    return f"""
    <h1>Test Route</h1>
    <p>Current user: {current_user}</p>
    <p>Is authenticated: {current_user.is_authenticated}</p>
    {f"<p>Username: {current_user.username}</p>" if current_user.is_authenticated else ""}
    {f"<p>Role: {current_user.role}</p>" if current_user.is_authenticated else ""}
    <a href="/login">Go to Login</a>
    """

@app.route("/login", methods=["GET", "POST"])
def login():
    print(f"[DEBUG] Login accessed, method: {request.method}")
    print(f"[DEBUG] Current user authenticated: {current_user.is_authenticated}")
    
    # Jika user sudah login, redirect ke dashboard
    if current_user.is_authenticated:
        print(f"[DEBUG] User already authenticated: {current_user.username}, role: {current_user.role}")
        if current_user.role == "mahasiswa":
            return redirect(url_for("dashboard_mahasiswa"))
        elif current_user.role == "konselor":
            return redirect(url_for("dashboard_konselor"))
        elif current_user.role == "admin":
            return redirect(url_for("dashboard_admin"))
    
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        print(f"[DEBUG] Login attempt for username: {username}")
        
        if not username or not password:
            flash("Username dan password harus diisi!", "danger")
            return render_template("login.html")
        
        user = User.query.filter_by(username=username).first()
        print(f"[DEBUG] User found: {user is not None}")
        if user:
            print(f"[DEBUG] User role: {user.role}")

        if user and check_password_hash(user.password, password):
            print("[DEBUG] Password correct, logging in user...")
            login_user(user, remember=True)
            print(f"[DEBUG] Login successful, current_user: {current_user.username}")
            flash("Berhasil login!", "success")
            
            # Redirect berdasarkan role
            if user.role == "mahasiswa":
                print("[DEBUG] Redirecting to dashboard_mahasiswa")
                return redirect(url_for("dashboard_mahasiswa"))
            elif user.role == "konselor":
                print("[DEBUG] Redirecting to dashboard_konselor")
                return redirect(url_for("dashboard_konselor"))
            elif user.role == "admin":
                print("[DEBUG] Redirecting to dashboard_admin")
                return redirect(url_for("dashboard_admin"))
            else:
                print(f"[DEBUG] Unknown role: {user.role}")
                flash("Role tidak dikenali!", "danger")
                logout_user()
                return render_template("login.html")
        else:
            print("[DEBUG] Login failed - wrong credentials")
            flash("Username atau password salah!", "danger")
    
    print("[DEBUG] Rendering login template")
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        role = request.form["role"]

        if User.query.filter_by(username=username).first():
            flash("Username sudah digunakan!", "danger")
        else:
            hashed_pw = generate_password_hash(password, method="pbkdf2:sha256")
            new_user = User(username=username, password=hashed_pw, role=role)
            db.session.add(new_user)
            db.session.commit()
            flash("Akun berhasil dibuat! Silakan login.", "success")
            return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Anda telah logout", "info")
    return redirect(url_for("home"))

# DASHBOARD
@app.route("/dashboard/mahasiswa")
@login_required
def dashboard_mahasiswa():
    print(f"[DEBUG] Accessing dashboard_mahasiswa, user role: {current_user.role}")
    if current_user.role != "mahasiswa":
        flash("Akses ditolak!", "danger")
        return redirect(url_for("home"))
    
    # Ambil statistik keluhan mahasiswa
    total_keluhan = Keluhan.query.filter_by(mahasiswa_id=current_user.id).count()
    keluhan_menunggu = Keluhan.query.filter_by(mahasiswa_id=current_user.id, status='Menunggu').count()
    keluhan_diproses = Keluhan.query.filter_by(mahasiswa_id=current_user.id, status='Diproses').count()
    keluhan_selesai = Keluhan.query.filter_by(mahasiswa_id=current_user.id, status='Selesai').count()
    
    print("[DEBUG] Rendering dashboard_mahasiswa template")
    return render_template("dashboard_mahasiswa.html", 
                         total_keluhan=total_keluhan,
                         keluhan_menunggu=keluhan_menunggu,
                         keluhan_diproses=keluhan_diproses,
                         keluhan_selesai=keluhan_selesai)

@app.route("/dashboard/konselor")
@login_required
def dashboard_konselor():
    print(f"[DEBUG] Accessing dashboard_konselor, user role: {current_user.role}")
    if current_user.role != "konselor":
        flash("Akses ditolak!", "danger")
        return redirect(url_for("home"))
    
    # Ambil keluhan yang perlu ditangani
    keluhan_menunggu = Keluhan.query.filter_by(status='Menunggu').all()
    keluhan_saya = Keluhan.query.filter_by(konselor_id=current_user.id).all()
    
    return render_template("dashboard_konselor.html", 
                         keluhan_menunggu=keluhan_menunggu,
                         keluhan_saya=keluhan_saya)

@app.route("/dashboard/admin")
@login_required
def dashboard_admin():
    print(f"[DEBUG] Accessing dashboard_admin, user role: {current_user.role}")
    if current_user.role != "admin":
        flash("Akses ditolak!", "danger")
        return redirect(url_for("home"))
    
    # Statistik untuk admin
    total_users = User.query.count()
    total_mahasiswa = User.query.filter_by(role='mahasiswa').count()
    total_konselor = User.query.filter_by(role='konselor').count()
    total_keluhan = Keluhan.query.count()
    
    return render_template("dashboard_admin.html",
                         total_users=total_users,
                         total_mahasiswa=total_mahasiswa,
                         total_konselor=total_konselor,
                         total_keluhan=total_keluhan)

# ROUTES KELUHAN - MAHASISWA
@app.route("/keluhan/ajukan", methods=["GET", "POST"])
@login_required
def ajukan_keluhan():
    if current_user.role != "mahasiswa":
        flash("Akses ditolak!", "danger")
        return redirect(url_for("home"))
    
    if request.method == "POST":
        judul = request.form["judul"]
        kategori = request.form["kategori"]
        deskripsi = request.form["deskripsi"]
        
        if not judul or not kategori or not deskripsi:
            flash("Semua field harus diisi!", "danger")
        else:
            keluhan_baru = Keluhan(
                judul=judul,
                kategori=kategori,
                deskripsi=deskripsi,
                mahasiswa_id=current_user.id
            )
            db.session.add(keluhan_baru)
            db.session.commit()
            flash("Keluhan berhasil diajukan!", "success")
            return redirect(url_for("riwayat_keluhan"))
    
    return render_template("ajukan_keluhan.html")

@app.route("/keluhan/riwayat")
@login_required
def riwayat_keluhan():
    if current_user.role != "mahasiswa":
        flash("Akses ditolak!", "danger")
        return redirect(url_for("home"))
    
    keluhan_list = Keluhan.query.filter_by(mahasiswa_id=current_user.id)\
                                .order_by(Keluhan.tanggal_dibuat.desc()).all()
    
    return render_template("riwayat_keluhan.html", keluhan_list=keluhan_list)

@app.route("/keluhan/detail/<int:keluhan_id>")
@login_required
def detail_keluhan(keluhan_id):
    keluhan = db.session.get(Keluhan, keluhan_id)
    
    if not keluhan:
        flash("Keluhan tidak ditemukan!", "danger")
        return redirect(url_for("dashboard_mahasiswa"))
    
    # Cek akses: mahasiswa hanya bisa lihat keluhannya sendiri, konselor bisa lihat semua
    if current_user.role == "mahasiswa" and keluhan.mahasiswa_id != current_user.id:
        flash("Akses ditolak!", "danger")
        return redirect(url_for("dashboard_mahasiswa"))
    
    return render_template("detail_keluhan.html", keluhan=keluhan)

# ROUTES KELUHAN - KONSELOR
@app.route("/keluhan/tangani/<int:keluhan_id>", methods=["POST"])
@login_required
def tangani_keluhan(keluhan_id):
    if current_user.role != "konselor":
        flash("Akses ditolak!", "danger")
        return redirect(url_for("home"))
    
    keluhan = db.session.get(Keluhan, keluhan_id)
    if not keluhan:
        flash("Keluhan tidak ditemukan!", "danger")
        return redirect(url_for("dashboard_konselor"))
    
    keluhan.konselor_id = current_user.id
    keluhan.status = "Diproses"
    keluhan.tanggal_direspon = datetime.utcnow()
    db.session.commit()
    
    flash("Keluhan berhasil diambil untuk ditangani!", "success")
    return redirect(url_for("dashboard_konselor"))

@app.route("/keluhan/respon/<int:keluhan_id>", methods=["GET", "POST"])
@login_required
def respon_keluhan(keluhan_id):
    if current_user.role != "konselor":
        flash("Akses ditolak!", "danger")
        return redirect(url_for("home"))
    
    keluhan = db.session.get(Keluhan, keluhan_id)
    if not keluhan or keluhan.konselor_id != current_user.id:
        flash("Keluhan tidak ditemukan atau bukan tanggung jawab Anda!", "danger")
        return redirect(url_for("dashboard_konselor"))
    
    if request.method == "POST":
        pesan = request.form["pesan"]
        status_baru = request.form.get("status", "Diproses")
        
        if not pesan:
            flash("Pesan respon tidak boleh kosong!", "danger")
        else:
            # Tambah respon baru
            respon_baru = ResponKeluhan(
                pesan=pesan,
                keluhan_id=keluhan.id,
                konselor_id=current_user.id
            )
            db.session.add(respon_baru)
            
            # Update status keluhan
            keluhan.status = status_baru
            db.session.commit()
            
            flash("Respon berhasil dikirim!", "success")
            return redirect(url_for("dashboard_konselor"))
    
    return render_template("respon_keluhan.html", keluhan=keluhan)

# INISIALISASI DATABASE (Flask CLI)
@app.cli.command("initdb")
def initdb():
    with app.app_context():
        db.create_all()
        print("Database berhasil dibuat!")

# MAIN
if __name__ == "__main__":
    with app.app_context():
        if not os.path.exists("database.db"):
            db.create_all()
    app.run(debug=True)