import sqlite3
from functools import wraps

import backend.database as db
from flask import jsonify, request
from flask_login import current_user

from backend.audit import record_activity
from . import bp


def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return jsonify({"error": "Authentication required"}), 401

        if not current_user.has_role("admin"):
            return jsonify({"error": "Administrator access required"}), 403

        return function(*args, **kwargs)

    return wrapper


@bp.route("/properties")
def get_properties():
    filters = {}

    city = request.args.get("city")
    property_type = request.args.get("property_type")
    listing_type = request.args.get("listing_type")
    min_price = request.args.get("min_price")
    max_price = request.args.get("max_price")
    keyword = (request.args.get("q") or "").strip()
    min_bedrooms = request.args.get("min_bedrooms")
    min_bathrooms = request.args.get("min_bathrooms")

    if property_type and property_type not in (
        "residential",
        "commercial",
        "industrial",
        "land",
        "other",
    ):
        return jsonify({"error": "Unknown property type"}), 400

    if listing_type and listing_type not in ("sale", "rent"):
        return jsonify({"error": "Unknown listing type"}), 400

    try:
        if min_price is not None:
            filters["min_price"] = float(min_price)

        if max_price is not None:
            filters["max_price"] = float(max_price)
    except ValueError:
        return jsonify({"error": "Invalid price filter"}), 400

    if filters.get("min_price", 0) < 0 or filters.get("max_price", 0) < 0:
        return jsonify({"error": "Prices cannot be negative"}), 400

    if (
        "min_price" in filters
        and "max_price" in filters
        and filters["min_price"] > filters["max_price"]
    ):
        return jsonify({"error": "Minimum price exceeds maximum price"}), 400

    if len(keyword) > 100:
        return jsonify({"error": "Search keyword is too long"}), 400
    filters["keyword"] = keyword or None

    try:
        for field, raw in (("min_bedrooms", min_bedrooms), ("min_bathrooms", min_bathrooms)):
            if raw is not None:
                value = int(raw)
                if value < 0:
                    raise ValueError
                filters[field] = value
    except ValueError:
        return jsonify({"error": "Bedroom and bathroom filters must be non-negative integers"}), 400

    filters["city"] = city
    # Public discovery must never expose draft, pending, or archived listings.
    # Administrators retain the full inventory view used by the management page.
    filters["status"] = None if (
        current_user.is_authenticated and current_user.has_role("admin")
    ) else "available"
    filters["property_type"] = property_type
    filters["listing_type"] = listing_type

    properties = db.search_properties(filters)

    return jsonify(properties)


@bp.route("/properties/<int:property_id>")
def get_property(property_id):
    property = db.fetch_property(property_id)

    if property is None:
        return jsonify({"error": "Property not found"}), 404

    if property["status"] != "available" and not (
        current_user.is_authenticated and _my_property_access(
            property, int(current_user.id), current_user.roles
        )
    ):
        return jsonify({"error": "Property not found"}), 404

    property["images"] = db.fetch_property_images(property_id)

    return jsonify(property)


@bp.route("/properties", methods=["POST"])
@admin_required
def create_property():

    required_fields = [
        "owner_id",
        "title",
        "property_type",
        "listing_type",
        "price",
        "address",
        "city",
    ]

    allowed_types = ("residential", "commercial", "industrial", "land", "other")
    listing_types = ("sale", "rent")
    allowed_periods = ("daily", "weekly", "monthly", "yearly")

    data = request.get_json()

    if data is None:
        return jsonify({"error": "Missing JSON"}), 400

    if not isinstance(data, dict):
        return jsonify({"error": "JSON Body must be an object"}), 400

    missing_fields = [field for field in required_fields if field not in data]

    if missing_fields:
        return jsonify(
            {"error": "Missing required fields", "missing_fields": missing_fields}
        ), 400

    if data["property_type"] not in allowed_types:
        return jsonify({"error": "Unknown property type"}), 400

    if data["listing_type"] not in listing_types:
        return jsonify({"error": "Unknown listing type"}), 400

    if data["listing_type"] == "rent":
        if data.get("price_period") not in allowed_periods:
            return jsonify({"error": "Invalid or missing price period"}), 400

    elif data.get("price_period") is not None:
        return jsonify({"error": "Sale properties cannot have a price period"}), 400

    if (
        not isinstance(data["owner_id"], int)
        or isinstance(data["owner_id"], bool)
        or data["owner_id"] <= 0
    ):
        return jsonify({"error": "Invalid owner ID"}), 400

    owner = db.fetch_user_by_id(data["owner_id"])

    if owner is None or "owner" not in owner["roles"]:
        return jsonify({"error": "Selected user is not a registered owner"}), 400

    data["created_by"] = int(current_user.id)

    for field in ("title", "address", "city"):
        if not isinstance(data[field], str) or not data[field].strip():
            return jsonify({"error": f"Invalid {field}"}), 400

    if (
        isinstance(data["price"], bool)
        or not isinstance(data["price"], (int, float))
        or data["price"] < 0
    ):
        return jsonify({"error": "Price must be a non-negative number"}), 400
    try:
        property_id = db.insert_property(data)

    except sqlite3.IntegrityError:
        return jsonify({"error": "Invalid owner ID or property data"}), 400

    except sqlite3.Error:
        return jsonify({"error": "Database operation failed"}), 500

    new_property = db.fetch_property(property_id)
    record_activity(int(current_user.id), "created", "property", property_id, {"title": new_property.get("title")}, request.remote_addr)

    return jsonify(new_property), 201


@bp.route("/properties/<int:property_id>", methods=["PATCH"])
@admin_required
def update_property(property_id):
    allowed_fields = {
        "title",
        "description",
        "property_type",
        "listing_type",
        "price",
        "price_period",
        "area_marla",
        "area_sqft",
        "bedrooms",
        "bathrooms",
        "address",
        "area",
        "city",
        "province",
        "postal_code",
        "latitude",
        "longitude",
        "status",
    }

    allowed_statuses = (
        "draft",
        "available",
        "pending",
        "under_offer",
        "under_contract",
        "sold",
        "rented",
        "archived",
    )

    property = db.fetch_property(property_id)

    if property is None:
        return jsonify({"error": "Property not found"}), 404

    data = request.get_json()

    if data is None:
        return jsonify({"error": "Missing JSON"}), 400

    if not isinstance(data, dict):
        return jsonify({"error": "JSON body must be an object"}), 400

    if not data:
        return jsonify({"error": "No fields provided"}), 400

    unknown_fields = set(data) - allowed_fields

    if unknown_fields:
        return jsonify(
            {
                "error": "Unknown fields",
                "fields": list(unknown_fields),
            }
        ), 400

    updated_data = {**property, **data}

    if updated_data["property_type"] not in (
        "residential",
        "commercial",
        "industrial",
        "land",
        "other",
    ):
        return jsonify({"error": "Unknown property type"}), 400

    if updated_data["listing_type"] not in ("sale", "rent"):
        return jsonify({"error": "Unknown listing type"}), 400

    if "status" in updated_data and updated_data["status"] not in allowed_statuses:
        return jsonify({"error": "Invalid property status"}), 400

    if updated_data["listing_type"] == "rent":
        if updated_data.get("price_period") not in (
            "daily",
            "weekly",
            "monthly",
            "yearly",
        ):
            return jsonify({"error": "Invalid or missing price period"}), 400
    elif updated_data.get("price_period") is not None:
        return jsonify({"error": "Sale properties cannot have a price period"}), 400

    for field in ("title", "address", "city"):
        if field in data:
            if not isinstance(data[field], str) or not data[field].strip():
                return jsonify({"error": f"Invalid {field}"}), 400

    if "price" in data:
        if (
            isinstance(data["price"], bool)
            or not isinstance(data["price"], (int, float))
            or data["price"] < 0
        ):
            return jsonify({"error": "Price must be a non-negative number"}), 400

    for field in ("area_marla", "area_sqft"):
        if field in data and data[field] is not None:
            if (
                isinstance(data[field], bool)
                or not isinstance(data[field], (int, float))
                or data[field] <= 0
            ):
                return jsonify({"error": f"Invalid {field}"}), 400

    for field in ("bedrooms", "bathrooms"):
        if field in data and data[field] is not None:
            if (
                isinstance(data[field], bool)
                or not isinstance(data[field], int)
                or data[field] < 0
            ):
                return jsonify({"error": f"Invalid {field}"}), 400

    try:
        success = db.update_property(property_id, data)

    except sqlite3.IntegrityError:
        return jsonify({"error": "Invalid property data"}), 400

    except sqlite3.Error:
        return jsonify({"error": "Database operation failed"}), 500

    if not success:
        return jsonify({"error": "Property not found"}), 404

    updated_property = db.fetch_property(property_id)

    record_activity(
        actor_user_id=int(current_user.id),
        action="updated",
        entity_type="property",
        entity_id=property_id,
        details={
            "updated_fields": sorted(data.keys()),
            "title": updated_property.get("title"),
        },
        ip_address=request.remote_addr,
    )

    return jsonify(updated_property), 200


@bp.route("/properties/<int:property_id>", methods=["DELETE"])
@admin_required
def delete_property(property_id):
    property_data = db.fetch_property(property_id)
    if property_data is None:
        return jsonify({"error": "Property not found"}), 404

    deleted = db.delete_property(property_id)
    if not deleted:
        return jsonify({"error": "Property not found"}), 404

    record_activity(int(current_user.id), "deleted", "property", property_id, {"title": property_data.get("title")}, request.remote_addr)
    return jsonify({"message": "Property deleted successfully"}), 200


@bp.route("/admin/owners")
@admin_required
def get_owners():
    owners = db.fetch_users_by_role("owner")
    return jsonify(owners)


def _my_property_access(property_data, user_id, roles):
    if "admin" in roles:
        return True
    if "owner" in roles and property_data["owner_id"] == user_id:
        return True
    if "agent" in roles and db.is_agent_assigned(user_id, property_data["property_id"]):
        return True
    return False


@bp.route("/my/properties", methods=["GET"])
def get_my_properties():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    roles = current_user.roles
    if not ({"admin", "agent", "owner"} & roles):
        return jsonify({"error": "Property management access required"}), 403
    return jsonify(db.list_properties_for_user(int(current_user.id), roles))


@bp.route("/my/properties", methods=["POST"])
def submit_my_property():
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    roles = current_user.roles
    if not ({"agent", "owner", "admin"} & roles):
        return jsonify({"error": "Property management access required"}), 403

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON body must be an object"}), 400

    required = ("title", "property_type", "listing_type", "price", "address", "city")
    missing = [field for field in required if field not in data]
    if missing:
        return jsonify({"error": "Missing required fields", "missing_fields": missing}), 400

    if data["property_type"] not in ("residential", "commercial", "industrial", "land", "other"):
        return jsonify({"error": "Unknown property type"}), 400
    if data["listing_type"] not in ("sale", "rent"):
        return jsonify({"error": "Unknown listing type"}), 400
    if data["listing_type"] == "rent":
        if data.get("price_period") not in ("daily", "weekly", "monthly", "yearly"):
            return jsonify({"error": "Invalid or missing price period"}), 400
    elif data.get("price_period") is not None:
        return jsonify({"error": "Sale properties cannot have a price period"}), 400
    for field in ("title", "address", "city"):
        if not isinstance(data[field], str) or not data[field].strip():
            return jsonify({"error": f"Invalid {field}"}), 400
    if isinstance(data["price"], bool) or not isinstance(data["price"], (int, float)) or data["price"] < 0:
        return jsonify({"error": "Price must be a non-negative number"}), 400

    user_id = int(current_user.id)
    if "owner" in roles and "admin" not in roles and "agent" not in roles:
        owner_id = user_id
        status = "pending"
    else:
        owner_id = data.get("owner_id")
        if not isinstance(owner_id, int) or isinstance(owner_id, bool) or owner_id <= 0:
            return jsonify({"error": "A valid owner_id is required"}), 400
        owner = db.fetch_user_by_id(owner_id)
        if owner is None or "owner" not in owner["roles"]:
            return jsonify({"error": "Selected user is not a registered owner"}), 400
        status = "available"

    payload = {
        "owner_id": owner_id,
        "created_by": user_id,
        "title": data["title"].strip(),
        "description": (data.get("description") or "").strip() or None,
        "property_type": data["property_type"],
        "listing_type": data["listing_type"],
        "price": data["price"],
        "price_period": data.get("price_period"),
        "address": data["address"].strip(),
        "city": data["city"].strip(),
        "status": status,
    }
    try:
        property_id = db.insert_property(payload)
        if "agent" in roles and "admin" not in roles:
            db.assign_agent(user_id, property_id, user_id)
    except sqlite3.IntegrityError:
        return jsonify({"error": "Invalid property or assignment data"}), 400
    except sqlite3.Error:
        return jsonify({"error": "Database operation failed"}), 500

    created = db.fetch_property(property_id)
    record_activity(user_id, "submitted" if status == "pending" else "created",
                    "property", property_id, {"title": created["title"]},
                    request.remote_addr)
    return jsonify(created), 201


@bp.route("/my/properties/<int:property_id>", methods=["PATCH"])
def update_my_property(property_id):
    if not current_user.is_authenticated:
        return jsonify({"error": "Authentication required"}), 401
    property_data = db.fetch_property(property_id)
    if property_data is None:
        return jsonify({"error": "Property not found"}), 404

    user_id = int(current_user.id)
    roles = current_user.roles
    if not _my_property_access(property_data, user_id, roles):
        return jsonify({"error": "You cannot manage this property"}), 403

    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        return jsonify({"error": "A non-empty JSON object is required"}), 400

    allowed_fields = {
        "title", "description", "property_type", "listing_type", "price",
        "price_period", "area_marla", "area_sqft", "bedrooms", "bathrooms",
        "address", "area", "city", "province", "postal_code", "latitude", "longitude",
    }
    if "agent" in roles or "admin" in roles:
        allowed_fields.add("status")
    unknown = set(data) - allowed_fields
    if unknown:
        return jsonify({"error": "Fields cannot be updated", "fields": sorted(unknown)}), 400

    merged = {**property_data, **data}
    if merged["property_type"] not in ("residential", "commercial", "industrial", "land", "other"):
        return jsonify({"error": "Unknown property type"}), 400
    if merged["listing_type"] not in ("sale", "rent"):
        return jsonify({"error": "Unknown listing type"}), 400
    if merged["listing_type"] == "rent":
        if merged.get("price_period") not in ("daily", "weekly", "monthly", "yearly"):
            return jsonify({"error": "Invalid or missing price period"}), 400
    elif merged.get("price_period") is not None:
        return jsonify({"error": "Sale properties cannot have a price period"}), 400
    if "status" in data and data["status"] not in (
        "draft", "available", "pending", "under_offer", "under_contract",
        "sold", "rented", "archived",
    ):
        return jsonify({"error": "Invalid property status"}), 400
    for field in ("title", "address", "city"):
        if field in data and (not isinstance(data[field], str) or not data[field].strip()):
            return jsonify({"error": f"Invalid {field}"}), 400
    if "price" in data and (
        isinstance(data["price"], bool) or not isinstance(data["price"], (int, float))
        or data["price"] < 0
    ):
        return jsonify({"error": "Price must be a non-negative number"}), 400

    try:
        if not db.update_property(property_id, data):
            return jsonify({"error": "No valid property fields supplied"}), 400
    except sqlite3.IntegrityError:
        return jsonify({"error": "Invalid property data"}), 400
    except sqlite3.Error:
        return jsonify({"error": "Database operation failed"}), 500

    updated = db.fetch_property(property_id)
    record_activity(user_id, "updated", "property", property_id,
                    {"updated_fields": sorted(data), "title": updated["title"]},
                    request.remote_addr)
    return jsonify(updated), 200
