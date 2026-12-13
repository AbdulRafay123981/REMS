import sqlite3

from flask import jsonify, request
from flask_login import current_user

import backend.database as db
from backend.audit import record_activity
from . import bp


@bp.route("/applications", methods=["GET"])
def list_applications():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401

    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        if current_user.has_role("admin"):
            where, params = "1 = 1", ()
        elif current_user.has_role("agent"):
            where = """EXISTS (
                SELECT 1 FROM agent_assignments aa
                WHERE aa.property_id = a.property_id
                  AND aa.agent_id = ? AND aa.unassigned_at IS NULL
            )"""
            params = (int(current_user.id),)
        elif current_user.has_role("buyer"):
            where, params = "a.applicant_id = ?", (int(current_user.id),)
        else:
            return jsonify({"error": "Application access required"}), 403

        rows = connection.execute(
            f"""
            SELECT a.*, p.title AS property_title, p.city AS property_city,
                   p.price AS asking_price, p.listing_type,
                   u.full_name AS applicant_name, u.email AS applicant_email
            FROM applications a
            JOIN properties p ON p.property_id = a.property_id
            JOIN users u ON u.user_id = a.applicant_id
            WHERE {where}
            ORDER BY a.created_at DESC
            """,
            params,
        ).fetchall()
        return jsonify([dict(row) for row in rows]), 200
    finally:
        connection.close()


@bp.route("/applications", methods=["POST"])
def submit_application():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not current_user.has_role("buyer"):
        return jsonify({"error": "Only buyers can submit applications"}), 403

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    try:
        property_id = int(data.get("property_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "property_id must be an integer"}), 400

    property = db.fetch_property(property_id)
    if property is None:
        return jsonify({"error": "Property not found"}), 404
    if property["status"] != "available":
        return jsonify({"error": "Applications are only accepted for available properties"}), 409

    application_type = property["listing_type"]
    proposed_amount = data.get("proposed_amount")
    if proposed_amount not in (None, ""):
        try:
            proposed_amount = float(proposed_amount)
        except (TypeError, ValueError):
            return jsonify({"error": "Proposed amount must be a number"}), 400
        if proposed_amount < 0:
            return jsonify({"error": "Proposed amount cannot be negative"}), 400
    else:
        proposed_amount = None

    rent_period = data.get("proposed_rent_period")
    if application_type == "sale":
        rent_period = None
    elif rent_period is not None and rent_period not in ("daily", "weekly", "monthly", "yearly"):
        return jsonify({"error": "Invalid proposed rent period"}), 400

    message = data.get("message") or ""
    if not isinstance(message, str) or len(message) > 2000:
        return jsonify({"error": "Message must be 2000 characters or fewer"}), 400

    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        duplicate = connection.execute(
            """
            SELECT application_id FROM applications
            WHERE property_id = ? AND applicant_id = ?
              AND status IN ('submitted', 'under_review', 'accepted')
            """,
            (property_id, int(current_user.id)),
        ).fetchone()
        if duplicate:
            return jsonify({"error": "You already have an active application for this property"}), 409

        cursor = connection.execute(
            """
            INSERT INTO applications (
                property_id, applicant_id, application_type,
                proposed_amount, proposed_rent_period, message
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                property_id, int(current_user.id), application_type,
                proposed_amount, rent_period, message.strip() or None,
            ),
        )
        application_id = cursor.lastrowid

        agent = connection.execute(
            """
            SELECT agent_id FROM agent_assignments
            WHERE property_id = ? AND unassigned_at IS NULL
            ORDER BY assigned_at DESC LIMIT 1
            """,
            (property_id,),
        ).fetchone()
        recipients = [agent["agent_id"]] if agent else []
        if not recipients:
            recipients = [
                row["user_id"] for row in connection.execute(
                    """SELECT ur.user_id FROM user_roles ur
                       JOIN users u ON u.user_id = ur.user_id
                       WHERE ur.role = 'admin' AND u.is_active = 1"""
                ).fetchall()
            ]
        for recipient_id in recipients:
            connection.execute(
                """
                INSERT INTO notifications (
                    user_id, notification_type, title, message,
                    related_entity_type, related_entity_id
                ) VALUES (?, 'application', 'New property application', ?, 'application', ?)
                """,
                (
                    recipient_id,
                    f"{current_user.full_name} submitted an application for {property['title']}.",
                    application_id,
                ),
            )

        connection.commit()
        record_activity(int(current_user.id), "submitted", "application", application_id, {"property_id": property_id}, request.remote_addr)
        return jsonify({
            "application_id": application_id,
            "property_id": property_id,
            "application_type": application_type,
            "status": "submitted",
            "message": "Application submitted successfully",
        }), 201
    except sqlite3.IntegrityError:
        connection.rollback()
        return jsonify({"error": "Application could not be submitted"}), 400
    finally:
        connection.close()


@bp.route("/applications/<int:application_id>", methods=["PATCH"])
def update_application(application_id):
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or data.get("status") not in (
        "under_review", "accepted", "rejected", "withdrawn"
    ):
        return jsonify({"error": "A valid application status is required"}), 400

    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        application = connection.execute(
            """
            SELECT a.*, p.title AS property_title
            FROM applications a JOIN properties p ON p.property_id = a.property_id
            WHERE a.application_id = ?
            """,
            (application_id,),
        ).fetchone()
        if application is None:
            return jsonify({"error": "Application not found"}), 404

        new_status = data["status"]
        is_applicant = int(current_user.id) == application["applicant_id"]
        is_admin = current_user.has_role("admin")
        is_assigned_agent = current_user.has_role("agent") and connection.execute(
            """
            SELECT 1 FROM agent_assignments
            WHERE agent_id = ? AND property_id = ? AND unassigned_at IS NULL
            """,
            (int(current_user.id), application["property_id"]),
        ).fetchone() is not None

        if new_status == "withdrawn":
            if not is_applicant or application["status"] not in ("submitted", "under_review"):
                return jsonify({"error": "You cannot withdraw this application"}), 403
            reviewer_id = None
        else:
            if not (is_admin or is_assigned_agent):
                return jsonify({"error": "Only the assigned agent or an administrator can review applications"}), 403
            if application["status"] not in ("submitted", "under_review"):
                return jsonify({"error": "This application has already been decided"}), 409
            reviewer_id = int(current_user.id)

        connection.execute(
            """
            UPDATE applications
            SET status = ?, reviewed_by = ?, reviewed_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE application_id = ?
            """,
            (new_status, reviewer_id, application_id),
        )
        if not is_applicant:
            connection.execute(
                """
                INSERT INTO notifications (
                    user_id, notification_type, title, message,
                    related_entity_type, related_entity_id
                ) VALUES (?, 'application', 'Application updated', ?, 'application', ?)
                """,
                (
                    application["applicant_id"],
                    f"Your application for {application['property_title']} is now {new_status.replace('_', ' ')}.",
                    application_id,
                ),
            )
        connection.commit()
        record_activity(int(current_user.id), new_status, "application", application_id, None, request.remote_addr)
        return jsonify({
            "application_id": application_id,
            "status": new_status,
            "message": "Application updated successfully",
        }), 200
    finally:
        connection.close()
