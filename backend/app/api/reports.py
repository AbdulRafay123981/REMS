import sqlite3
from flask import jsonify, request
from flask_login import current_user

import backend.database as db
from . import bp


def _admin_only():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not current_user.has_role("admin"):
        return jsonify({"error": "Administrator access required"}), 403
    return None


@bp.route("/reports/overview", methods=["GET"])
def report_overview():
    denied = _admin_only()
    if denied:
        return denied

    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        inventory = connection.execute("""
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN status = 'available' THEN 1 ELSE 0 END) AS available,
                   SUM(CASE WHEN status IN ('pending','under_offer','under_contract') THEN 1 ELSE 0 END) AS in_progress,
                   SUM(CASE WHEN status IN ('sold','rented') THEN 1 ELSE 0 END) AS closed,
                   SUM(CASE WHEN status = 'archived' THEN 1 ELSE 0 END) AS archived
            FROM properties
        """).fetchone()

        by_status = connection.execute("""
            SELECT status, COUNT(*) AS count
            FROM properties GROUP BY status ORDER BY count DESC, status
        """).fetchall()
        by_type = connection.execute("""
            SELECT property_type, COUNT(*) AS count
            FROM properties GROUP BY property_type ORDER BY count DESC, property_type
        """).fetchall()
        by_city = connection.execute("""
            SELECT city, COUNT(*) AS count
            FROM properties GROUP BY city ORDER BY count DESC, city LIMIT 10
        """).fetchall()

        transactions = connection.execute("""
            SELECT COUNT(*) AS total,
                   COALESCE(SUM(CASE WHEN status IN ('active','completed') THEN agreed_amount ELSE 0 END), 0) AS value,
                   SUM(CASE WHEN transaction_type = 'sale' THEN 1 ELSE 0 END) AS sales,
                   SUM(CASE WHEN transaction_type = 'rent' THEN 1 ELSE 0 END) AS rentals
            FROM transactions
        """).fetchone()

        monthly = connection.execute("""
            SELECT strftime('%Y-%m', created_at) AS month,
                   COUNT(*) AS transactions,
                   COALESCE(SUM(agreed_amount), 0) AS value
            FROM transactions
            WHERE status IN ('active','completed')
            GROUP BY strftime('%Y-%m', created_at)
            ORDER BY month DESC LIMIT 12
        """).fetchall()

        payments = connection.execute("""
            SELECT COUNT(*) AS count,
                   COALESCE(SUM(CASE WHEN status = 'recorded' THEN amount ELSE 0 END), 0) AS collected
            FROM payments
        """).fetchone()

        invoices = connection.execute("""
            SELECT COALESCE(SUM(amount), 0) AS invoiced,
                   COALESCE(SUM(CASE WHEN status IN ('issued','partially_paid','overdue') THEN amount ELSE 0 END), 0) AS open_amount
            FROM invoices WHERE status != 'cancelled'
        """).fetchone()

        return jsonify({
            "inventory": dict(inventory),
            "inventory_by_status": [dict(row) for row in by_status],
            "inventory_by_type": [dict(row) for row in by_type],
            "inventory_by_city": [dict(row) for row in by_city],
            "transactions": dict(transactions),
            "monthly_transactions": [dict(row) for row in monthly],
            "payments": dict(payments),
            "invoices": dict(invoices),
        }), 200
    finally:
        connection.close()


@bp.route("/reports/activity", methods=["GET"])
def report_activity():
    denied = _admin_only()
    if denied:
        return denied

    try:
        limit = int(request.args.get("limit", 100))
    except (TypeError, ValueError):
        return jsonify({"error": "limit must be an integer"}), 400
    if not 1 <= limit <= 500:
        return jsonify({"error": "limit must be between 1 and 500"}), 400

    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute("""
            SELECT l.activity_id, l.actor_user_id, u.full_name AS actor_name,
                   l.action, l.entity_type, l.entity_id, l.details,
                   l.ip_address, l.created_at
            FROM activity_logs l
            LEFT JOIN users u ON u.user_id = l.actor_user_id
            ORDER BY l.created_at DESC, l.activity_id DESC
            LIMIT ?
        """, (limit,)).fetchall()
        return jsonify([dict(row) for row in rows]), 200
    finally:
        connection.close()

@bp.route("/reports/agent-performance", methods=["GET"])
def report_agent_performance():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    is_admin = current_user.has_role("admin")
    is_agent = current_user.has_role("agent")
    if not (is_admin or is_agent):
        return jsonify({"error": "Administrator or agent access required"}), 403

    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        where = "" if is_admin else "WHERE u.user_id = ?"
        params = () if is_admin else (int(current_user.id),)
        rows = connection.execute(f"""
            SELECT u.user_id AS agent_id, u.full_name AS agent_name,
                   COUNT(t.transaction_id) AS transaction_count,
                   SUM(CASE WHEN t.status = 'completed' AND t.transaction_type = 'sale' THEN 1 ELSE 0 END) AS completed_sales,
                   SUM(CASE WHEN t.status IN ('active','completed') THEN t.agreed_amount ELSE 0 END) AS transaction_value,
                   SUM(CASE WHEN t.status = 'active' AND t.transaction_type = 'rent' THEN 1 ELSE 0 END) AS active_rentals
            FROM users u
            JOIN user_roles ur ON ur.user_id = u.user_id AND ur.role = 'agent'
            LEFT JOIN transactions t ON t.agent_id = u.user_id
            {where}
            GROUP BY u.user_id, u.full_name
            ORDER BY transaction_value DESC, completed_sales DESC, u.full_name
        """, params).fetchall()
        return jsonify([dict(row) for row in rows]), 200
    finally:
        connection.close()


@bp.route("/reports/my-performance", methods=["GET"])
def report_my_performance():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not current_user.has_role("agent"):
        return jsonify({"error": "Agent access required"}), 403

    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute("""
            SELECT COUNT(*) AS transaction_count,
                   SUM(CASE WHEN status = 'completed' AND transaction_type = 'sale' THEN 1 ELSE 0 END) AS completed_sales,
                   COALESCE(SUM(CASE WHEN status IN ('active','completed') THEN agreed_amount ELSE 0 END), 0) AS transaction_value,
                   SUM(CASE WHEN status = 'active' AND transaction_type = 'rent' THEN 1 ELSE 0 END) AS active_rentals
            FROM transactions WHERE agent_id = ?
        """, (int(current_user.id),)).fetchone()
        return jsonify(dict(row)), 200
    finally:
        connection.close()
