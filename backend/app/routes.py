from flask import send_from_directory

from . import FRONTEND_DIR, app


@app.route("/prototype")
def prototype():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/")
def home():
    return send_from_directory(FRONTEND_DIR / "pages", "home.html")


@app.route("/properties")
def properties():
    return send_from_directory(FRONTEND_DIR / "pages", "properties.html")


@app.route("/property/<int:property_id>")
def property_detail(property_id):
    return send_from_directory(FRONTEND_DIR, "pages/property-detail.html")


@app.route("/login")
def login():
    return send_from_directory(FRONTEND_DIR, "pages/login.html")


@app.route("/register")
def register():
    return send_from_directory(FRONTEND_DIR, "pages/register.html")


@app.route("/admin/properties")
def admin_properties():
    return send_from_directory(FRONTEND_DIR, "pages/admin-properties.html")


@app.route("/invoices")
def invoices():
    return send_from_directory(FRONTEND_DIR, "pages/invoices.html")


@app.route("/reports")
def reports():
    return send_from_directory(FRONTEND_DIR, "pages/reports.html")

@app.route("/favorites")
def favorites():
    return send_from_directory(FRONTEND_DIR, "pages/favorites.html")


@app.route("/inbox")
def inbox():
    return send_from_directory(FRONTEND_DIR, "pages/inbox.html")

@app.route("/applications")
def applications():
    return send_from_directory(FRONTEND_DIR, "pages/applications.html")


@app.route("/admin/users")
def admin_users():
    return send_from_directory(FRONTEND_DIR / "pages", "users.html")


@app.route("/profile")
def client_profile():
    return send_from_directory(FRONTEND_DIR / "pages", "profile.html")


@app.route("/security")
def account_security():
    return send_from_directory(FRONTEND_DIR / "pages", "security.html")


@app.route("/my-properties")
def my_properties():
    return send_from_directory(FRONTEND_DIR / "pages", "my-properties.html")


@app.route("/agents")
def agent_directory():
    return send_from_directory(FRONTEND_DIR / "pages", "agents.html")


@app.route("/agent/profile")
def agent_profile():
    return send_from_directory(FRONTEND_DIR / "pages", "agent-profile.html")
