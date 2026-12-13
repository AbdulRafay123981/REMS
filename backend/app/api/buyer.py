import sqlite3
from flask import jsonify, request
from flask_login import current_user

import backend.database as db
from backend.audit import record_activity
from . import bp


@bp.route("/favorites", methods=["GET"])
def my_favorites():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not (current_user.has_role("buyer") or current_user.has_role("owner")):
        return jsonify({"error": "Buyer or owner access required"}), 403
    return jsonify(db.get_favorites(int(current_user.id)))


@bp.route("/favorites/<int:property_id>", methods=["POST"])
def toggle_favorite(property_id):
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not (current_user.has_role("buyer") or current_user.has_role("owner")):
        return jsonify({"error": "Buyer or owner access required"}), 403

    if db.fetch_property(property_id) is None:
        return jsonify({"error": "Property not found"}), 404

    try:
        is_saved = db.toggle_favorite(int(current_user.id), property_id)
        return jsonify({"saved": is_saved}), 200
    except sqlite3.Error:
        return jsonify({"error": "Could not update favorite"}), 500


@bp.route("/inquiries", methods=["POST"])
def send_inquiry():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not current_user.has_role("buyer"):
        return jsonify({"error": "Only buyers can send inquiries"}), 403

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data.get("message", "").strip():
        return jsonify({"error": "Message is required"}), 400

    try:
        property_id = int(data.get("property_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "property_id must be an integer"}), 400

    if db.fetch_property(property_id) is None:
        return jsonify({"error": "Property not found"}), 404

    inquiry_id = db.create_inquiry(
        property_id=property_id,
        client_id=int(current_user.id),
        message=data["message"].strip()
    )
    record_activity(int(current_user.id), "created", "inquiry", inquiry_id, {"property_id": property_id}, request.remote_addr)
    return jsonify({"inquiry_id": inquiry_id, "message": "Inquiry sent successfully"}), 201

@bp.route("/agent/inquiries", methods=["GET"])
def agent_inquiries():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not current_user.has_role("agent"):
        return jsonify({"error": "Agent access required"}), 403
    return jsonify(db.get_agent_inquiries(int(current_user.id)))

@bp.route("/inquiries/<int:inquiry_id>/reply", methods=["PATCH"])
def reply_to_inquiry(inquiry_id):
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not current_user.has_role("agent"):
        return jsonify({"error": "Agent access required"}), 403

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data.get("reply", "").strip():
        return jsonify({"error": "Reply message is required"}), 400

    reply = data["reply"].strip()

    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        # Verify the agent is assigned to this inquiry
        inquiry = connection.execute(
            "SELECT * FROM inquiries WHERE inquiry_id = ? AND assigned_agent_id = ?",
            (inquiry_id, int(current_user.id))
        ).fetchone()

        if not inquiry:
            return jsonify({"error": "Inquiry not found or not assigned to you"}), 404

        # Update the inquiry
        connection.execute(
            """
            UPDATE inquiries 
            SET reply = ?, status = 'responded', updated_at = CURRENT_TIMESTAMP
            WHERE inquiry_id = ?
            """,
            (reply, inquiry_id)
        )

        # Notify the buyer
        db._insert_notification(
            connection,
            user_id=inquiry["client_id"],
            notification_type="other",
            title="Agent Replied to Your Inquiry",
            message=f"An agent replied to your inquiry regarding property #{inquiry['property_id']}.",
            related_entity_type="inquiry",
            related_entity_id=inquiry_id
        )
        
        connection.commit()
        record_activity(int(current_user.id), "replied", "inquiry", inquiry_id, {"property_id": inquiry["property_id"]}, request.remote_addr)
        return jsonify({"message": "Reply sent successfully"}), 200
    finally:
        connection.close()
        
@bp.route("/buyer/inquiries", methods=["GET"])
def buyer_inquiries():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not current_user.has_role("buyer"):
        return jsonify({"error": "Buyer access required"}), 403
    return jsonify(db.get_buyer_inquiries(int(current_user.id)))