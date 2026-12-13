import sqlite3
from datetime import datetime

import backend.database as db
from backend.audit import record_activity
from flask import jsonify, request
from flask_login import current_user

from . import bp


def _parse_scheduled_at(value):
    if not isinstance(value, str):
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


@bp.route("/visits/availability")
def visit_availability():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not current_user.has_role("buyer"):
        return jsonify({"error": "Only buyers can view booking availability"}), 403

    try:
        property_id = int(request.args.get("property_id", ""))
        day = datetime.strptime(request.args.get("date", ""), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return jsonify({"error": "property_id and date=YYYY-MM-DD are required"}), 400

    property = db.fetch_property(property_id)
    if property is None:
        return jsonify({"error": "Property not found"}), 404
    if property["status"] != "available":
        return jsonify({"error": "This property is not available for visits"}), 409

    agent_id = db.get_active_agent_for_property(property_id)
    if agent_id is None:
        return jsonify({"error": "No agent assigned to this property"}), 409

    # Standard viewing window: 09:00–17:00, in 30-minute increments.
    # Each viewing reserves one hour; all times use the app's existing local-time format.
    busy = db.list_visit_busy_starts(
        day.strftime("%Y-%m-%d"), property_id, int(current_user.id), agent_id
    )
    busy_datetimes = [
        datetime.strptime(value, "%Y-%m-%d %H:%M") for value in busy
    ]
    now = datetime.now()
    slots = []
    for hour in range(9, 17):
        for minute in (0, 30):
            slot = datetime.combine(day, datetime.min.time()).replace(
                hour=hour, minute=minute
            )
            if slot.hour == 16 and slot.minute == 30:
                continue
            end = slot.replace() + __import__("datetime").timedelta(minutes=60)
            available = slot > now and not any(
                slot < existing + __import__("datetime").timedelta(minutes=60)
                and end > existing
                for existing in busy_datetimes
            )
            slots.append({
                "scheduled_at": slot.strftime("%Y-%m-%d %H:%M"),
                "available": available,
            })

    return jsonify({
        "date": day.strftime("%Y-%m-%d"),
        "duration_minutes": 60,
        "slots": slots,
    })


@bp.route("/visits", methods=["POST"])
def create_visit():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not current_user.has_role("buyer"):
        return jsonify({"error": "Only buyers can book visits"}), 403

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Missing JSON body"}), 400

    try:
        property_id = int(data.get("property_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "property_id must be an integer"}), 400

    scheduled = _parse_scheduled_at(data.get("scheduled_at"))
    if scheduled is None:
        return jsonify({"error": "scheduled_at must be 'YYYY-MM-DD HH:MM'"}), 400
    if scheduled <= datetime.now():
        return jsonify({"error": "scheduled_at must be in the future"}), 400

    property = db.fetch_property(property_id)
    if property is None:
        return jsonify({"error": "Property not found"}), 404
    if property["status"] != "available":
        return jsonify({"error": "Visits can only be booked for available properties"}), 409

    agent_id = db.get_active_agent_for_property(property_id)
    if agent_id is None:
        return jsonify({"error": "No agent assigned to this property"}), 409

    if db.visit_has_conflict(
        scheduled.strftime("%Y-%m-%d %H:%M"),
        property_id,
        int(current_user.id),
        agent_id,
    ):
        return jsonify({"error": "That time overlaps another active one-hour visit"}), 409

    try:
        visit_id = db.create_visit(
            property_id=property_id,
            client_id=int(current_user.id),
            assigned_agent_id=agent_id,
            scheduled_at=scheduled.strftime("%Y-%m-%d %H:%M"),
            note=(data.get("note") or "").strip() or None,
        )
    except sqlite3.IntegrityError:
        return jsonify({
            "error": "That time slot conflicts with an existing visit "
                     "(same property, client, or agent)."
        }), 409

    record_activity(int(current_user.id), "booked", "visit", visit_id, {"property_id": property_id, "scheduled_at": scheduled.strftime("%Y-%m-%d %H:%M")}, request.remote_addr)
    return jsonify(db.fetch_visit(visit_id)), 201


@bp.route("/visits/mine")
def my_visits():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    return jsonify(db.list_visits_for_client(int(current_user.id)))


@bp.route("/agent/visits")
def agent_visits():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not current_user.has_role("agent"):
        return jsonify({"error": "Agent access required"}), 403
    return jsonify(db.list_visits_for_agent(int(current_user.id)))


@bp.route("/admin/visits")
def admin_visits():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    if not current_user.has_role("admin"):
        return jsonify({"error": "Administrator access required"}), 403
    return jsonify(db.list_all_visits())


@bp.route("/visits/<int:visit_id>", methods=["PATCH"])
def update_visit_status(visit_id):
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or "status" not in data:
        return jsonify({"error": "Missing 'status' field"}), 400

    visit = db.fetch_visit(visit_id)
    if visit is None:
        return jsonify({"error": "Visit not found"}), 404

    is_admin = current_user.has_role("admin")
    is_assigned_agent = (
        current_user.has_role("agent")
        and visit["assigned_agent_id"] == int(current_user.id)
    )
    if not (is_admin or is_assigned_agent):
        return jsonify({"error": "Not authorized to modify this visit"}), 403

    try:
        if data["status"] == "rescheduled":
            scheduled = _parse_scheduled_at(data.get("scheduled_at"))
            if scheduled is None:
                return jsonify({
                    "error": "Rescheduling requires scheduled_at in 'YYYY-MM-DD HH:MM' format"
                }), 400
            if scheduled <= datetime.now():
                return jsonify({"error": "scheduled_at must be in the future"}), 400
            if db.visit_has_conflict(
                scheduled.strftime("%Y-%m-%d %H:%M"),
                visit["property_id"],
                visit["client_id"],
                visit["assigned_agent_id"],
                exclude_visit_id=visit_id,
            ):
                return jsonify({"error": "That time overlaps another active one-hour visit"}), 409
            old = db.reschedule_visit(
                visit_id,
                scheduled.strftime("%Y-%m-%d %H:%M"),
                int(current_user.id),
            )
        else:
            old = db.set_visit_status(visit_id, data["status"], int(current_user.id))
    except sqlite3.IntegrityError:
        return jsonify({"error": "That time slot conflicts with another active visit"}), 409
    except ValueError as error:
        return jsonify({"error": str(error)}), 400

    record_activity(int(current_user.id), data["status"], "visit", visit_id, {"scheduled_at": data.get("scheduled_at")}, request.remote_addr)
    return jsonify({
        "visit_id": visit_id,
        "old_status": old,
        "new_status": data["status"],
        "visit": db.fetch_visit(visit_id),
    }), 200


@bp.route("/notifications")
def my_notifications():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    return jsonify(db.list_notifications_for_user(int(current_user.id)))

@bp.route("/notifications/read", methods=["PATCH"])
def mark_notifications_read():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    db.mark_notifications_read(int(current_user.id))
    return jsonify({"message": "Notifications marked as read"}), 200

