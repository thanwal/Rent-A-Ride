from flask import Flask, jsonify, redirect, render_template, url_for
from controllers.auth_routes import auth_bp
from controllers.rental_routes import rental_bp
from controllers.provider_routes import provider_bp

app = Flask(__name__)

app.register_blueprint(auth_bp)
app.register_blueprint(rental_bp)
app.register_blueprint(provider_bp)

# --- Multi-Page Frontend Routes ---
@app.route("/", methods=["GET"])
def index():
    return render_template("index.html")

@app.route("/login", methods=["GET"])
def login_redirect():
    return redirect(url_for("index"))

@app.route("/dashboard", methods=["GET"])
def dashboard():
    return render_template("dashboard.html")

@app.route("/provider", methods=["GET"])
def provider():
    return render_template("provider.html")

@app.route("/admin", methods=["GET"])
def admin_panel():
    return render_template("admin.html")

@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "Rent-A-Ride API running"}), 200

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
