import sqlite3

import backend.database as db
from flask import jsonify, request
from flask_login import current_user

from backend.audit import record_activity

from .. import User
from . import bp
from .properties import admin_required


@bp.route("/admin/agents/assign", methods=["POST"])
@admin_required
def assign_agent_to_property():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Missing JSON body"}), 400

    try:
        agent_id = int(data.get("agent_id"))
        property_id = int(data.get("property_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "agent_id and property_id must be integers"}), 400

    agent = db.fetch_user_by_id(agent_id)
    if agent is None:
        return jsonify({"error": "Agent user not found"}), 404
    if "agent" not in agent["roles"]:
        return jsonify({"error": "Selected user does not have the agent role"}), 400

    if db.fetch_property(property_id) is None:
        return jsonify({"error": "Property not found"}), 404

    try:
        assignment_id = db.assign_agent(agent_id, property_id, int(current_user.id))
    except sqlite3.IntegrityError:
        return jsonify({"error": "Agent is already assigned to this property"}), 409

    record_activity(int(current_user.id), "assigned", "agent_property", assignment_id, {"agent_id": agent_id, "property_id": property_id}, request.remote_addr)
    return jsonify({"assignment_id": assignment_id}), 201


@bp.route("/admin/agents/assign/<int:assignment_id>", methods=["DELETE"])
@admin_required
def unassign_agent(assignment_id):
    connection = db.get_connection()
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute("SELECT agent_id, property_id FROM agent_assignments WHERE assignment_id = ? AND unassigned_at IS NULL", (assignment_id,)).fetchone()
    finally:
        connection.close()
    if not db.unassign_agent(assignment_id):
        return jsonify({"error": "Active assignment not found"}), 404
    record_activity(int(current_user.id), "unassigned", "agent_property", assignment_id, {"agent_id": row["agent_id"], "property_id": row["property_id"]}, request.remote_addr)
    return jsonify({"message": "Agent unassigned"}), 200


@bp.route("/admin/agents/assignments")
@admin_required
def list_assignments():
    property_id = request.args.get("property_id")
    if property_id is not None:
        try:
            property_id = int(property_id)
        except ValueError:
            return jsonify({"error": "property_id must be an integer"}), 400
    return jsonify(db.list_agent_assignments(property_id))

@bp.route("/admin/agents")
@admin_required
def get_agents():
    agents = db.fetch_users_by_role("agent")
    return jsonify(agents)