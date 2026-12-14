import sqlite3

from flask import jsonify, request
from flask_login import current_user
from werkzeug.security import generate_password_hash

import backend.database as db
from backend.audit import record_activity
from . import bp
from .properties import admin_required


VALID_ROLES = {"admin", "agent", "buyer", "owner"}


@bp.route("/admin/users/<int:user_id>/reset-password", methods=["PATCH"])
@admin_required
def admin_reset_password(user_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON body must be an object"}), 400

    password = data.get("password")
    if not isinstance(password, str) or len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters"}), 400

    connection = db.get_connection()
    try:
        row = connection.execute(
            "SELECT user_id FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        if row is None:
            return jsonify({"error": "User not found"}), 404

        connection.execute(
            "UPDATE users SET password_hash = ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
            (generate_password_hash(password), user_id),
        )

        # Notify the user whose password was reset
        connection.execute(
            """
            INSERT INTO notifications (
                user_id, notification_type, title, message,
                related_entity_type, related_entity_id
            ) VALUES (?, 'system', 'Your password was reset',
                      ?, 'user', ?)
            """,
            (
                user_id,
                "An administrator has reset your password. "
                "If you did not request this, contact support immediately.",
                user_id,
            ),
        )

        connection.commit()
    finally:
        connection.close()

    record_activity(
        int(current_user.id),
        "reset_password",
        "user",
        user_id,
        {"reset_by_admin": True},
        request.remote_addr,
    )
    return jsonify({"message": "Password reset successfully"}), 200

@bp.route("/admin/users", methods=["GET"])
@admin_required
def list_users():
    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            """
            SELECT u.user_id, u.full_name, u.email, u.phone, u.is_active,
                   u.created_at, GROUP_CONCAT(ur.role, ',') AS roles
            FROM users u
            LEFT JOIN user_roles ur ON ur.user_id = u.user_id
            GROUP BY u.user_id
            ORDER BY u.created_at DESC, u.user_id DESC
            """
        ).fetchall()
        users = []
        for row in rows:
            user = dict(row)
            user["roles"] = user["roles"].split(",") if user["roles"] else []
            users.append(user)
        return jsonify(users), 200
    finally:
        connection.close()


@bp.route("/admin/users", methods=["POST"])
@admin_required
def create_managed_user():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON body must be an object"}), 400

    full_name = data.get("full_name")
    email = data.get("email")
    password = data.get("password")
    roles = data.get("roles")

    if not all(isinstance(value, str) and value.strip() for value in (full_name, email, password)):
        return jsonify({"error": "Name, email and password are required"}), 400
    full_name, email = full_name.strip(), email.strip().lower()
    if "@" not in email or any(char.isspace() for char in email):
        return jsonify({"error": "Please enter a valid email address"}), 400
    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters"}), 400
    if not isinstance(roles, list) or not roles or any(role not in VALID_ROLES for role in roles):
        return jsonify({"error": "Select one or more valid roles"}), 400
    roles = sorted(set(roles))

    connection = db.get_connection()
    try:
        cursor = connection.execute(
            "INSERT INTO users (full_name, email, password_hash) VALUES (?, ?, ?)",
            (full_name, email, generate_password_hash(password)),
        )
        user_id = cursor.lastrowid
        connection.executemany(
            "INSERT INTO user_roles (user_id, role, assigned_by) VALUES (?, ?, ?)",
            [(user_id, role, int(current_user.id)) for role in roles],
        )
        connection.commit()
    except sqlite3.IntegrityError:
        connection.rollback()
        return jsonify({"error": "An account with this email already exists"}), 409
    finally:
        connection.close()

    record_activity(int(current_user.id), "created", "user", user_id,
                    {"email": email, "roles": roles}, request.remote_addr)
    return jsonify({"user_id": user_id, "full_name": full_name,
                    "email": email, "roles": roles, "is_active": 1}), 201


@bp.route("/admin/users/<int:user_id>", methods=["PATCH"])
@admin_required
def update_managed_user(user_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return jsonify({"error": "Provide fields to update"}), 400
    allowed = {"full_name", "phone", "roles", "is_active"}
    if set(data) - allowed:
        return jsonify({"error": "Unknown fields", "fields": sorted(set(data) - allowed)}), 400

    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        user = connection.execute(
            "SELECT user_id, full_name, phone, is_active FROM users WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if user is None:
            return jsonify({"error": "User not found"}), 404

        if "full_name" in data and (not isinstance(data["full_name"], str) or not data["full_name"].strip()):
            return jsonify({"error": "Name cannot be empty"}), 400
        if "phone" in data and data["phone"] is not None and not isinstance(data["phone"], str):
            return jsonify({"error": "Phone must be text"}), 400
        if "is_active" in data and data["is_active"] not in (0, 1, False, True):
            return jsonify({"error": "is_active must be true or false"}), 400
        if "roles" in data:
            roles = data["roles"]
            if not isinstance(roles, list) or not roles or any(role not in VALID_ROLES for role in roles):
                return jsonify({"error": "Select one or more valid roles"}), 400
            roles = sorted(set(roles))
            if user_id == int(current_user.id) and "admin" not in roles:
                return jsonify({"error": "You cannot remove your own administrator role"}), 409
        if data.get("is_active") in (0, False) and user_id == int(current_user.id):
            return jsonify({"error": "You cannot deactivate your own account"}), 409

        updates = {}
        if "full_name" in data:
            updates["full_name"] = data["full_name"].strip()
        if "phone" in data:
            updates["phone"] = data["phone"].strip() if data["phone"] else None
        if "is_active" in data:
            updates["is_active"] = int(bool(data["is_active"]))
        if updates:
            assignments = ", ".join(f"{field} = ?" for field in updates)
            connection.execute(
                f"UPDATE users SET {assignments}, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
                (*updates.values(), user_id),
            )
        if "roles" in data:
            connection.execute("DELETE FROM user_roles WHERE user_id = ?", (user_id,))
            connection.executemany(
                "INSERT INTO user_roles (user_id, role, assigned_by) VALUES (?, ?, ?)",
                [(user_id, role, int(current_user.id)) for role in roles],
            )
        connection.commit()
    except sqlite3.IntegrityError:
        connection.rollback()
        return jsonify({"error": "Could not update user roles"}), 400
    finally:
        connection.close()

    record_activity(int(current_user.id), "updated", "user", user_id,
                    {"updated_fields": sorted(data.keys())}, request.remote_addr)
    return jsonify({"message": "User updated successfully"}), 200


@bp.route("/client/profile", methods=["GET", "PUT"])
def client_profile():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not current_user.has_role("buyer"):
        return jsonify({"error": "Buyer access required"}), 403

    user_id = int(current_user.id)
    if request.method == "GET":
        connection = db.get_connection()
        connection.row_factory = sqlite3.Row
        try:
            row = connection.execute(
                """
                SELECT u.user_id, u.full_name, u.email, u.phone,
                       cp.preferred_listing_type, cp.preferred_city,
                       cp.min_budget, cp.max_budget, cp.min_bedrooms,
                       cp.min_bathrooms, cp.notes, cp.updated_at
                FROM users u LEFT JOIN client_profiles cp ON cp.user_id = u.user_id
                WHERE u.user_id = ?
                """, (user_id,)
            ).fetchone()
            return jsonify(dict(row)), 200
        finally:
            connection.close()

    data = request.get_json(silent=True)
    allowed = {"full_name", "phone", "preferred_listing_type", "preferred_city",
               "min_budget", "max_budget", "min_bedrooms", "min_bathrooms", "notes"}
    if not isinstance(data, dict) or not data:
        return jsonify({"error": "Provide profile fields to update"}), 400
    if set(data) - allowed:
        return jsonify({"error": "Unknown fields", "fields": sorted(set(data) - allowed)}), 400
    if "full_name" in data and (not isinstance(data["full_name"], str) or not data["full_name"].strip()):
        return jsonify({"error": "Name cannot be empty"}), 400
    if "phone" in data and data["phone"] is not None and not isinstance(data["phone"], str):
        return jsonify({"error": "Phone must be text"}), 400
    if data.get("preferred_listing_type") not in (None, "sale", "rent") and "preferred_listing_type" in data:
        return jsonify({"error": "Preferred listing type must be sale or rent"}), 400
    for field in ("min_budget", "max_budget"):
        value = data.get(field)
        if field in data and value is not None and (isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0):
            return jsonify({"error": f"{field} must be a non-negative number"}), 400
    for field in ("min_bedrooms", "min_bathrooms"):
        value = data.get(field)
        if field in data and value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
            return jsonify({"error": f"{field} must be a non-negative integer"}), 400
    min_budget = data.get("min_budget")
    max_budget = data.get("max_budget")
    if min_budget is not None and max_budget is not None and min_budget > max_budget:
        return jsonify({"error": "Minimum budget cannot exceed maximum budget"}), 400

    connection = db.get_connection()
    try:
        if "full_name" in data or "phone" in data:
            fields = {key: data[key].strip() if isinstance(data[key], str) else data[key]
                      for key in ("full_name", "phone") if key in data}
            assignments = ", ".join(f"{key} = ?" for key in fields)
            connection.execute(
                f"UPDATE users SET {assignments}, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?",
                (*fields.values(), user_id),
            )
        profile_fields = {key: data[key] for key in allowed - {"full_name", "phone"} if key in data}
        if profile_fields:
            columns = ["user_id", *profile_fields.keys()]
            values = [user_id, *profile_fields.values()]
            placeholders = ", ".join("?" for _ in columns)
            updates = ", ".join(f"{key} = excluded.{key}" for key in profile_fields)
            connection.execute(
                f"INSERT INTO client_profiles ({', '.join(columns)}) VALUES ({placeholders}) "
                f"ON CONFLICT(user_id) DO UPDATE SET {updates}, updated_at = CURRENT_TIMESTAMP",
                values,
            )
        connection.commit()
    except sqlite3.IntegrityError:
        connection.rollback()
        return jsonify({"error": "Profile values violate a data constraint"}), 400
    finally:
        connection.close()

    record_activity(user_id, "updated", "client_profile", user_id,
                    {"updated_fields": sorted(data.keys())}, request.remote_addr)
    return jsonify({"message": "Profile updated successfully"}), 200
