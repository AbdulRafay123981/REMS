import sqlite3
from flask import jsonify, request
from flask_login import current_user

import backend.database as db
from . import bp


@bp.route("/favorites", methods=["GET"])
def my_favorites():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    return jsonify(db.get_favorites(int(current_user.id)))


@bp.route("/favorites/<int:property_id>", methods=["POST"])
def toggle_favorite(property_id):
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    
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
    return jsonify({"inquiry_id": inquiry_id, "message": "Inquiry sent successfully"}), 201

@bp.route("/agent/inquiries", methods=["GET"])
def agent_inquiries():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not current_user.has_role("agent"):
        return jsonify({"error": "Agent access required"}), 403
    return jsonify(db.get_agent_inquiries(int(current_user.id)))