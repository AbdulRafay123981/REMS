import sqlite3
from datetime import date
from functools import wraps

from flask import jsonify, request
from flask_login import current_user

import backend.database as db
from backend.audit import record_activity
from . import bp


def staff_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({"error": "Authentication required"}), 401
        if not (current_user.has_role("admin") or current_user.has_role("agent")):
            return jsonify({"error": "Agent or administrator access required"}), 403
        return function(*args, **kwargs)
    return wrapper


def client_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({"error": "Authentication required"}), 401
        if not (current_user.has_role("buyer") or current_user.has_role("owner")):
            return jsonify({"error": "Client access required"}), 403
        return function(*args, **kwargs)
    return wrapper


def _invoice_access(connection, invoice_id):
    connection.row_factory = sqlite3.Row
    row = connection.execute(
        """
        SELECT i.*, p.title AS property_title, p.address, p.city,
               u.full_name AS client_name, u.email AS client_email
        FROM invoices i
        LEFT JOIN properties p ON p.property_id = i.property_id
        JOIN users u ON u.user_id = i.issued_to_user_id
        WHERE i.invoice_id = ?
        """,
        (invoice_id,),
    ).fetchone()
    return dict(row) if row else None


def _invoice_totals(connection, invoice_id):
    row = connection.execute(
        """
        SELECT
            COALESCE(SUM(CASE WHEN status = 'recorded' THEN amount ELSE 0 END), 0)
                AS paid_amount
        FROM payments WHERE invoice_id = ?
        """,
        (invoice_id,),
    ).fetchone()
    return float(row["paid_amount"])


def _refresh_invoice_status(connection, invoice):
    paid = _invoice_totals(connection, invoice["invoice_id"])
    amount = float(invoice["amount"])
    if invoice["status"] in ("draft", "cancelled"):
        status = invoice["status"]
    elif paid >= amount:
        status = "paid"
    elif paid > 0:
        status = "partially_paid"
    elif invoice["due_date"] and invoice["due_date"] < date.today().isoformat():
        status = "overdue"
    else:
        status = "issued"
    connection.execute(
        "UPDATE invoices SET status = ? WHERE invoice_id = ?",
        (status, invoice["invoice_id"]),
    )
    return {"paid_amount": paid, "outstanding_amount": max(0.0, amount - paid), "status": status}


def _can_manage_invoice(connection, invoice):
    if current_user.has_role("admin"):
        return True
    if not current_user.has_role("agent"):
        return False
    if invoice.get("property_id") is None:
        return invoice.get("created_by") == int(current_user.id)
    assignment = connection.execute(
        """
        SELECT 1 FROM agent_assignments
        WHERE agent_id = ? AND property_id = ? AND unassigned_at IS NULL
        """,
        (int(current_user.id), invoice["property_id"]),
    ).fetchone()
    return assignment is not None


@bp.route("/invoices", methods=["GET"])
def list_invoices():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401

    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        if current_user.has_role("admin"):
            rows = connection.execute(
                "SELECT invoice_id FROM invoices ORDER BY created_at DESC"
            ).fetchall()
        elif current_user.has_role("agent"):
            rows = connection.execute(
                """
                SELECT DISTINCT i.invoice_id
                FROM invoices i
                LEFT JOIN agent_assignments aa
                  ON aa.property_id = i.property_id
                 AND aa.agent_id = ? AND aa.unassigned_at IS NULL
                WHERE i.created_by = ? OR aa.assignment_id IS NOT NULL
                ORDER BY i.created_at DESC
                """,
                (int(current_user.id), int(current_user.id)),
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT invoice_id FROM invoices
                WHERE issued_to_user_id = ?
                ORDER BY created_at DESC
                """,
                (int(current_user.id),),
            ).fetchall()

        result = []
        for row in rows:
            invoice = _invoice_access(connection, row["invoice_id"])
            totals = _refresh_invoice_status(connection, invoice)
            result.append({**invoice, **totals})
        connection.commit()
        return jsonify(result), 200
    finally:
        connection.close()


@bp.route("/invoices/<int:invoice_id>", methods=["GET"])
def get_invoice(invoice_id):
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401

    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        invoice = _invoice_access(connection, invoice_id)
        if invoice is None:
            return jsonify({"error": "Invoice not found"}), 404

        is_client = int(current_user.id) == invoice["issued_to_user_id"]
        if not is_client and not _can_manage_invoice(connection, invoice):
            return jsonify({"error": "You cannot access this invoice"}), 403

        totals = _refresh_invoice_status(connection, invoice)
        payments = connection.execute(
            """
            SELECT payment_id, amount, payment_method, status, paid_at,
                   reference_number, notes, created_at
            FROM payments WHERE invoice_id = ?
            ORDER BY COALESCE(paid_at, created_at) DESC
            """,
            (invoice_id,),
        ).fetchall()
        connection.commit()
        return jsonify({**invoice, **totals, "payments": [dict(row) for row in payments]}), 200
    finally:
        connection.close()


@bp.route("/invoices", methods=["POST"])
@staff_required
def create_invoice():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    required = ("issued_to_user_id", "invoice_type", "amount")
    missing = [field for field in required if field not in data]
    if missing:
        return jsonify({"error": "Missing required fields", "missing_fields": missing}), 400

    try:
        client_id = int(data["issued_to_user_id"])
        amount = float(data["amount"])
        property_id = int(data["property_id"]) if data.get("property_id") is not None else None
        transaction_id = int(data["transaction_id"]) if data.get("transaction_id") is not None else None
        application_id = int(data["application_id"]) if data.get("application_id") is not None else None
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid numeric field"}), 400

    allowed_types = ("booking_fee", "security_deposit", "rent", "installment", "listing_fee", "other")
    if client_id <= 0 or amount <= 0 or data["invoice_type"] not in allowed_types:
        return jsonify({"error": "Invalid client, amount, or invoice type"}), 400

    due_date = data.get("due_date")
    if due_date:
        try:
            date.fromisoformat(due_date)
        except (TypeError, ValueError):
            return jsonify({"error": "Due date must use YYYY-MM-DD format"}), 400

    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        client = connection.execute(
            "SELECT user_id FROM users WHERE user_id = ? AND is_active = 1",
            (client_id,),
        ).fetchone()
        if client is None:
            return jsonify({"error": "Client account not found"}), 404

        roles = connection.execute(
            "SELECT role FROM user_roles WHERE user_id = ?", (client_id,)
        ).fetchall()
        if not any(row["role"] in ("buyer", "owner") for row in roles):
            return jsonify({"error": "Invoice recipient must be a buyer or owner"}), 400

        if property_id is not None:
            prop = connection.execute(
                "SELECT property_id FROM properties WHERE property_id = ?", (property_id,)
            ).fetchone()
            if prop is None:
                return jsonify({"error": "Property not found"}), 404
            if current_user.has_role("agent") and not connection.execute(
                """
                SELECT 1 FROM agent_assignments
                WHERE agent_id = ? AND property_id = ? AND unassigned_at IS NULL
                """, (int(current_user.id), property_id)
            ).fetchone():
                return jsonify({"error": "You are not assigned to this property"}), 403

        if transaction_id is not None:
            transaction = connection.execute(
                """
                SELECT buyer_tenant_id, property_id FROM transactions
                WHERE transaction_id = ?
                """, (transaction_id,)
            ).fetchone()
            if transaction is None:
                return jsonify({"error": "Transaction not found"}), 404
            if transaction["buyer_tenant_id"] != client_id:
                return jsonify({"error": "Transaction does not belong to this client"}), 400
            if property_id is not None and transaction["property_id"] != property_id:
                return jsonify({"error": "Transaction and property do not match"}), 400
            property_id = transaction["property_id"]

        # An agent must be assigned to the final property, including when the
        # property was obtained indirectly through a transaction ID.
        if property_id is not None and current_user.has_role("agent"):
            assigned = connection.execute(
                """
                SELECT 1 FROM agent_assignments
                WHERE agent_id = ? AND property_id = ? AND unassigned_at IS NULL
                """,
                (int(current_user.id), property_id),
            ).fetchone()
            if assigned is None:
                return jsonify({"error": "You are not assigned to this property"}), 403

        invoice_number = "INV-" + date.today().strftime("%Y%m%d") + "-" + str(
            connection.execute("SELECT COALESCE(MAX(invoice_id), 0) + 1 FROM invoices").fetchone()[0]
        ).zfill(4)
        cursor = connection.execute(
            """
            INSERT INTO invoices (
                invoice_number, transaction_id, application_id, property_id,
                issued_to_user_id, created_by, invoice_type, amount,
                due_date, status, description, issued_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'issued', ?, CURRENT_TIMESTAMP)
            """,
            (
                invoice_number, transaction_id, application_id, property_id,
                client_id, int(current_user.id), data["invoice_type"], amount,
                due_date, (data.get("description") or "").strip() or None,
            ),
        )
        invoice_id = cursor.lastrowid
        connection.execute(
            """
            INSERT INTO notifications (
                user_id, notification_type, title, message,
                related_entity_type, related_entity_id
            ) VALUES (?, 'payment', 'New invoice issued',
                      ?, 'invoice', ?)
            """,
            (client_id, f"Invoice {invoice_number} has been issued.", invoice_id),
        )
        connection.commit()
        record_activity(int(current_user.id), "issued", "invoice", invoice_id, {"invoice_number": invoice_number, "amount": amount}, request.remote_addr)
        return jsonify(_invoice_access(connection, invoice_id)), 201
    except sqlite3.IntegrityError as error:
        connection.rollback()
        return jsonify({"error": "Invoice could not be created", "details": str(error)}), 400
    finally:
        connection.close()


@bp.route("/invoices/<int:invoice_id>/payments", methods=["POST"])
@staff_required
def record_payment(invoice_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    try:
        amount = float(data.get("amount"))
    except (TypeError, ValueError):
        return jsonify({"error": "Payment amount must be a number"}), 400
    method = data.get("payment_method")
    allowed_methods = ("cash", "credit_card", "bank_transfer", "cheque", "other")
    if amount <= 0 or method not in allowed_methods:
        return jsonify({"error": "Invalid payment amount or method"}), 400

    paid_at = data.get("paid_at")
    if paid_at:
        try:
            date.fromisoformat(paid_at[:10])
        except (TypeError, ValueError):
            return jsonify({"error": "Payment date must use YYYY-MM-DD format"}), 400

    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        invoice = _invoice_access(connection, invoice_id)
        if invoice is None:
            return jsonify({"error": "Invoice not found"}), 404
        if not _can_manage_invoice(connection, invoice):
            return jsonify({"error": "You cannot record payments for this invoice"}), 403
        if invoice["status"] in ("draft", "cancelled"):
            return jsonify({"error": "Payments cannot be recorded for this invoice"}), 400

        totals = _refresh_invoice_status(connection, invoice)
        if amount > totals["outstanding_amount"]:
            return jsonify({
                "error": "Payment exceeds the outstanding balance",
                "outstanding_amount": totals["outstanding_amount"],
            }), 400

        cursor = connection.execute(
            """
            INSERT INTO payments (
                invoice_id, amount, payment_method, status, paid_at,
                reference_number, recorded_by, notes
            ) VALUES (?, ?, ?, 'recorded', ?, ?, ?, ?)
            """,
            (
                invoice_id, amount, method, paid_at or date.today().isoformat(),
                (data.get("reference_number") or "").strip() or None,
                int(current_user.id), (data.get("notes") or "").strip() or None,
            ),
        )
        payment_id = cursor.lastrowid
        updated = _invoice_access(connection, invoice_id)
        totals = _refresh_invoice_status(connection, updated)
        connection.execute(
            """
            INSERT INTO notifications (
                user_id, notification_type, title, message,
                related_entity_type, related_entity_id
            ) VALUES (?, 'payment', 'Payment recorded', ?, 'invoice', ?)
            """,
            (
                invoice["issued_to_user_id"],
                f"A payment of {amount:.2f} has been recorded for invoice {invoice['invoice_number']}.",
                invoice_id,
            ),
        )
        connection.commit()
        record_activity(int(current_user.id), "recorded", "payment", payment_id, {"invoice_id": invoice_id, "amount": amount}, request.remote_addr)
        return jsonify({
            "payment_id": payment_id,
            "invoice_id": invoice_id,
            **totals,
        }), 201
    except sqlite3.IntegrityError:
        connection.rollback()
        return jsonify({"error": "Payment could not be recorded"}), 400
    finally:
        connection.close()


@bp.route("/payments/mine", methods=["GET"])
@client_required
def my_payments():
    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            """
            SELECT p.payment_id, p.invoice_id, i.invoice_number, i.invoice_type,
                   p.amount, p.payment_method, p.status, p.paid_at,
                   p.reference_number, p.notes
            FROM payments p
            JOIN invoices i ON i.invoice_id = p.invoice_id
            WHERE i.issued_to_user_id = ?
            ORDER BY COALESCE(p.paid_at, p.created_at) DESC
            """,
            (int(current_user.id),),
        ).fetchall()
        return jsonify([dict(row) for row in rows]), 200
    finally:
        connection.close()


@bp.route("/invoice-recipients", methods=["GET"])
@staff_required
def invoice_recipients():
    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            """
            SELECT DISTINCT u.user_id, u.full_name, u.email
            FROM users u
            JOIN user_roles ur ON ur.user_id = u.user_id
            WHERE ur.role IN ('buyer', 'owner') AND u.is_active = 1
            ORDER BY u.full_name
            """
        ).fetchall()
        return jsonify([dict(row) for row in rows]), 200
    finally:
        connection.close()
