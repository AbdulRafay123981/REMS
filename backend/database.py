import sqlite3
from pathlib import Path

BASE_PATH = Path(__file__).resolve().parent.parent
DB_PATH = BASE_PATH / "database" / "rems.db"
SCHEMA_PATH = BASE_PATH / "database" / "schema.sql"

schema = SCHEMA_PATH.read_text()


def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def db_init():
    connection = get_connection()
    try:
        connection.executescript(schema)
    finally:
        connection.close()


def _fetch_user(query, value):
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        row = connection.execute(query, (value,)).fetchone()

        if row is None:
            return None

        user = dict(row)

        roles = connection.execute(
            "SELECT role FROM user_roles WHERE user_id = ?",
            (user["user_id"],),
        ).fetchall()

        user["roles"] = [role["role"] for role in roles]

        return user

    finally:
        connection.close()


def fetch_user_by_id(user_id):
    return _fetch_user(
        "SELECT * FROM users WHERE user_id = ? AND is_active = 1",
        user_id,
    )


def fetch_user_by_email(email):
    return _fetch_user(
        "SELECT * FROM users WHERE email = ? COLLATE NOCASE AND is_active = 1",
        email,
    )


def fetch_users_by_role(role):
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        rows = connection.execute(
            """
            SELECT u.user_id, u.full_name, u.email
            FROM users u
            JOIN user_roles ur ON ur.user_id = u.user_id
            WHERE ur.role = ? AND u.is_active = 1
            ORDER BY u.full_name
            """,
            (role,),
        ).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()


def create_user(full_name, email, password_hash):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO users (full_name, email, password_hash)
            VALUES (?, ?, ?)
            """,
            (full_name, email, password_hash),
        )

        user_id = cursor.lastrowid

        connection.execute(
            """
            INSERT INTO user_roles (user_id, role)
            VALUES (?, 'buyer')
            """,
            (user_id,),
        )

        connection.commit()
        return user_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def fetch_table(table_name):
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.execute(f"select * from {table_name}")
        rows = cursor.fetchall()
        properties = []

        for row in rows:
            properties.append(dict(row))
        return properties

    finally:
        connection.close()


def fetch_property(property_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        cursor = connection.execute(
            "select * from properties where property_id = ?", (property_id,)
        )
        row = cursor.fetchone()

        return dict(row) if row else None
    finally:
        connection.close()


def fetch_property_images(property_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.execute(
            """
            SELECT image_id, image_path, alt_text, display_order, is_cover
            FROM property_images
            WHERE property_id = ?
            ORDER BY is_cover DESC, display_order ASC
            """,
            (property_id,),
        )

        return [dict(row) for row in cursor.fetchall()]

    finally:
        connection.close()


def search_properties(filters):
    query = "SELECT * FROM properties"
    conditions = []
    values = []

    if filters.get("status"):
        conditions.append("status = ?")
        values.append(filters["status"])

    if filters.get("city"):
        conditions.append("city LIKE ?")
        values.append(f"%{filters['city']}%")
    if filters.get("keyword"):
        conditions.append(
            "(title LIKE ? OR description LIKE ? OR address LIKE ? OR city LIKE ? OR area LIKE ?)"
        )
        keyword = "%" + filters["keyword"] + "%"
        values.extend([keyword] * 5)

    if filters.get("min_bedrooms") is not None:
        conditions.append("COALESCE(bedrooms, 0) >= ?")
        values.append(filters["min_bedrooms"])

    if filters.get("min_bathrooms") is not None:
        conditions.append("COALESCE(bathrooms, 0) >= ?")
        values.append(filters["min_bathrooms"])


    if filters.get("property_type"):
        conditions.append("property_type = ?")
        values.append(filters["property_type"])

    if filters.get("listing_type"):
        conditions.append("listing_type = ?")
        values.append(filters["listing_type"])

    if filters.get("min_price") is not None:
        conditions.append("price >= ?")
        values.append(filters["min_price"])

    if filters.get("max_price") is not None:
        conditions.append("price <= ?")
        values.append(filters["max_price"])

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    connection = get_connection()
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.execute(query, values)
        return [dict(row) for row in cursor.fetchall()]
    finally:
        connection.close()


def insert_property(data):
    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO properties (
                owner_id, created_by, title, description,
                property_type, listing_type, price, price_period,
                address, city, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                data["owner_id"],
                data["created_by"],
                data["title"],
                data.get("description"),
                data["property_type"],
                data["listing_type"],
                data["price"],
                data.get("price_period"),
                data["address"],
                data["city"],
                data.get("status", "available"),
            ),
        )

        connection.commit()
        return cursor.lastrowid

    finally:
        connection.close()


def update_property(property_id, data):
    allowed_fields = (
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
    )

    fields = [field for field in data if field in allowed_fields]

    if not fields:
        return False

    set_clause = ", ".join(f"{field} = ?" for field in fields)

    values = [data[field] for field in fields]
    values.extend([property_id])

    connection = get_connection()

    try:
        cursor = connection.execute(
            f"""
            UPDATE properties
            SET {set_clause}, updated_at = CURRENT_TIMESTAMP
            WHERE property_id = ?
            """,
            values,
        )

        connection.commit()
        return cursor.rowcount > 0

    finally:
        connection.close()


def delete_property(property_id):
    connection = get_connection()

    cursor = connection.execute(
        "DELETE FROM properties WHERE property_id = ?",
        (property_id,),
    )

    connection.commit()
    connection.close()

    return cursor.rowcount > 0


# ---------------------------------------------------------------------------
# Sprint 3: agent assignments, visits, notifications
# ---------------------------------------------------------------------------

VALID_VISIT_TRANSITIONS = {
    "pending": {"approved", "rescheduled", "cancelled"},
    "approved": {"completed", "cancelled", "rescheduled"},
    "rescheduled": {"approved", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}


def assign_agent(agent_id, property_id, assigned_by):
    """Insert an active agent->property assignment. Raises sqlite3.IntegrityError on duplicate."""
    connection = get_connection()
    try:
        cursor = connection.execute(
            """
            INSERT INTO agent_assignments (agent_id, property_id, assigned_by)
            VALUES (?, ?, ?)
            """,
            (agent_id, property_id, assigned_by),
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def unassign_agent(assignment_id):
    """Soft-unassign: sets unassigned_at if still active. Returns True if a row changed."""
    connection = get_connection()
    try:
        cursor = connection.execute(
            """
            UPDATE agent_assignments
            SET unassigned_at = CURRENT_TIMESTAMP
            WHERE assignment_id = ? AND unassigned_at IS NULL
            """,
            (assignment_id,),
        )
        connection.commit()
        return cursor.rowcount > 0
    finally:
        connection.close()


def list_agent_assignments(property_id=None):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        query = """
            SELECT aa.assignment_id, aa.agent_id, aa.property_id,
                   aa.assigned_at, aa.unassigned_at,
                   u.full_name AS agent_name,
                   p.title AS property_title
            FROM agent_assignments aa
            JOIN users u ON u.user_id = aa.agent_id
            JOIN properties p ON p.property_id = aa.property_id
            WHERE aa.unassigned_at IS NULL
        """
        params = ()
        if property_id is not None:
            query += " AND aa.property_id = ?"
            params = (property_id,)
        query += " ORDER BY aa.assigned_at DESC"
        return [dict(row) for row in connection.execute(query, params).fetchall()]
    finally:
        connection.close()


def get_active_agent_for_property(property_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute(
            """
            SELECT agent_id FROM agent_assignments
            WHERE property_id = ? AND unassigned_at IS NULL
            ORDER BY assigned_at DESC LIMIT 1
            """,
            (property_id,),
        ).fetchone()
        return row["agent_id"] if row else None
    finally:
        connection.close()


def visit_has_conflict(scheduled_at, property_id, client_id, assigned_agent_id, exclude_visit_id=None, duration_minutes=60):
    """Return True when a visit overlaps another active visit for the same property, client, or agent."""
    connection = get_connection()
    try:
        query = """
            SELECT 1 FROM visits
            WHERE status IN ('pending', 'approved', 'rescheduled')
              AND scheduled_at < datetime(?, '+' || ? || ' minutes')
              AND datetime(scheduled_at, '+' || ? || ' minutes') > ?
              AND (
                    property_id = ?
                    OR client_id = ?
                    OR (? IS NOT NULL AND assigned_agent_id = ?)
              )
        """
        params = [
            scheduled_at, duration_minutes, duration_minutes, scheduled_at,
            property_id, client_id, assigned_agent_id, assigned_agent_id,
        ]
        if exclude_visit_id is not None:
            query += " AND visit_id != ?"
            params.append(exclude_visit_id)
        return connection.execute(query + " LIMIT 1", params).fetchone() is not None
    finally:
        connection.close()


def list_visit_busy_starts(day, property_id, client_id, assigned_agent_id, duration_minutes=60):
    """Return start times that overlap any active visit during the requested date."""
    connection = get_connection()
    try:
        rows = connection.execute(
            """
            SELECT scheduled_at FROM visits
            WHERE status IN ('pending', 'approved', 'rescheduled')
              AND scheduled_at < datetime(?, '+1 day')
              AND datetime(scheduled_at, '+' || ? || ' minutes') > ?
              AND (
                    property_id = ?
                    OR client_id = ?
                    OR (? IS NOT NULL AND assigned_agent_id = ?)
              )
            """,
            (day, duration_minutes, day, property_id, client_id,
             assigned_agent_id, assigned_agent_id),
        ).fetchall()
        return [row[0] for row in rows]
    finally:
        connection.close()


def _schedule_visit_reminders(connection, visit_id, client_id, assigned_agent_id, scheduled_at):
    """Create 24-hour and 1-hour reminders for both visit participants."""
    visit_time = sqlite3.Connection  # keep reminder timestamps in the app's local-time convention
    from datetime import datetime, timedelta

    scheduled = datetime.strptime(scheduled_at, "%Y-%m-%d %H:%M")
    now = datetime.now()
    for user_id in {client_id, assigned_agent_id}:
        if user_id is None:
            continue
        for reminder_type, delta in (("24h", timedelta(hours=24)), ("1h", timedelta(hours=1))):
            reminder_at = scheduled - delta
            if reminder_at > now:
                connection.execute(
                    """
                    INSERT OR REPLACE INTO visit_reminders
                        (visit_id, user_id, reminder_type, scheduled_for, sent_at)
                    VALUES (?, ?, ?, ?, NULL)
                    """,
                    (visit_id, user_id, reminder_type, reminder_at.strftime("%Y-%m-%d %H:%M:%S")),
                )


def process_due_visit_reminders(now=None):
    """Deliver due reminders once. Safe to call repeatedly from a worker process."""
    from datetime import datetime

    now_value = (now or datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    delivered = 0
    try:
        connection.execute("BEGIN IMMEDIATE")
        rows = connection.execute(
            """
            SELECT r.reminder_id, r.visit_id, r.user_id, r.reminder_type,
                   v.scheduled_at, p.title AS property_title
            FROM visit_reminders r
            JOIN visits v ON v.visit_id = r.visit_id
            JOIN properties p ON p.property_id = v.property_id
            WHERE r.sent_at IS NULL AND r.scheduled_for <= ?
              AND v.status IN ('pending', 'approved', 'rescheduled')
            ORDER BY r.scheduled_for
            """,
            (now_value,),
        ).fetchall()
        for row in rows:
            _insert_notification(
                connection,
                user_id=row["user_id"],
                notification_type="visit",
                title=f"Visit reminder ({row['reminder_type']})",
                message=f"Reminder: your visit for {row['property_title']} is scheduled for {row['scheduled_at']}.",
                related_entity_type="visit",
                related_entity_id=row["visit_id"],
            )
            connection.execute(
                "UPDATE visit_reminders SET sent_at = ? WHERE reminder_id = ? AND sent_at IS NULL",
                (now_value, row["reminder_id"]),
            )
            delivered += 1
        connection.commit()
        return delivered
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def create_visit(property_id, client_id, assigned_agent_id, scheduled_at, note):
    connection = get_connection()
    try:
        cursor = connection.execute(
            """
            INSERT INTO visits
                (property_id, client_id, assigned_agent_id, scheduled_at, note)
            VALUES (?, ?, ?, ?, ?)
            """,
            (property_id, client_id, assigned_agent_id, scheduled_at, note),
        )
        visit_id = cursor.lastrowid
        _schedule_visit_reminders(
            connection, visit_id, client_id, assigned_agent_id, scheduled_at
        )
        _insert_notification(
            connection,
            user_id=assigned_agent_id,
            notification_type="visit",
            title="New visit request",
            message=f"A visit was requested for {scheduled_at}.",
            related_entity_type="visit",
            related_entity_id=visit_id,
        )
        connection.commit()
        return visit_id
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def fetch_visit(visit_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute(
            "SELECT * FROM visits WHERE visit_id = ?", (visit_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


def list_visits_for_client(client_id):
    return _list_visits("client_id", client_id)


def list_visits_for_agent(agent_id):
    return _list_visits("assigned_agent_id", agent_id)


def list_all_visits():
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT * FROM visits ORDER BY scheduled_at DESC"
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def _list_visits(column, value):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            f"SELECT * FROM visits WHERE {column} = ? ORDER BY scheduled_at DESC",
            (value,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()



def reschedule_visit(visit_id, new_scheduled_at, actor_id):
    """Move an active visit to a future slot and notify the client.

    Raises ValueError for an invalid transition and sqlite3.IntegrityError
    when the new slot conflicts with another active visit.
    """
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute(
            "SELECT * FROM visits WHERE visit_id = ?", (visit_id,)
        ).fetchone()
        if row is None:
            return None

        current = row["status"]
        if "rescheduled" not in VALID_VISIT_TRANSITIONS.get(current, set()):
            raise ValueError(
                f"Cannot transition visit from {current!r} to 'rescheduled'"
            )

        old_scheduled_at = row["scheduled_at"]
        connection.execute(
            "DELETE FROM visit_reminders WHERE visit_id = ? AND sent_at IS NULL",
            (visit_id,),
        )
        _schedule_visit_reminders(
            connection, visit_id, row["client_id"], row["assigned_agent_id"], new_scheduled_at
        )
        connection.execute(
            """
            UPDATE visits
            SET status = 'rescheduled',
                rescheduled_from = ?,
                scheduled_at = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE visit_id = ?
            """,
            (old_scheduled_at, new_scheduled_at, visit_id),
        )
        _insert_notification(
            connection,
            user_id=row["client_id"],
            notification_type="visit",
            title="Visit rescheduled",
            message=f"Your visit has been moved from {old_scheduled_at} to {new_scheduled_at}.",
            related_entity_type="visit",
            related_entity_id=visit_id,
        )
        connection.commit()
        return current
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def set_visit_status(visit_id, new_status, actor_id):
    """Applies a status transition, writes a notification to the client, returns old status.

    Raises ValueError on illegal transition; returns None if visit missing.
    """
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute(
            "SELECT * FROM visits WHERE visit_id = ?", (visit_id,)
        ).fetchone()
        if row is None:
            return None

        current = row["status"]
        if new_status not in VALID_VISIT_TRANSITIONS.get(current, set()):
            raise ValueError(
                f"Cannot transition visit from {current!r} to {new_status!r}"
            )

        if new_status in ("cancelled", "completed"):
            connection.execute(
                "DELETE FROM visit_reminders WHERE visit_id = ? AND sent_at IS NULL",
                (visit_id,),
            )
        connection.execute(
            """
            UPDATE visits
            SET status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE visit_id = ?
            """,
            (new_status, visit_id),
        )
        _insert_notification(
            connection,
            user_id=row["client_id"],
            notification_type="visit",
            title=f"Visit {new_status}",
            message=f"Your visit on {row['scheduled_at']} is now {new_status}.",
            related_entity_type="visit",
            related_entity_id=visit_id,
        )
        connection.commit()
        return current
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _insert_notification(connection, user_id, notification_type, title, message,
                         related_entity_type=None, related_entity_id=None):
    if user_id is None:
        return
    connection.execute(
        """
        INSERT INTO notifications
            (user_id, notification_type, title, message,
             related_entity_type, related_entity_id)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, notification_type, title, message,
         related_entity_type, related_entity_id),
    )


def list_notifications_for_user(user_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC",
            (user_id,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def mark_notifications_read(user_id):
    connection = get_connection()
    try:
        connection.execute(
            """
            UPDATE notifications 
            SET is_read = 1, read_at = CURRENT_TIMESTAMP 
            WHERE user_id = ? AND is_read = 0
            """,
            (user_id,)
        )
        connection.commit()
    finally:
        connection.close()

# ---------------------------------------------------------------------------
# Sprint 3 Catch-up: Buyer Favorites & Inquiries
# ---------------------------------------------------------------------------

def toggle_favorite(user_id, property_id):
    connection = get_connection()
    try:
        # Check if it exists
        row = connection.execute(
            "SELECT 1 FROM saved_properties WHERE user_id = ? AND property_id = ?",
            (user_id, property_id)
        ).fetchone()
        
        if row:
            connection.execute(
                "DELETE FROM saved_properties WHERE user_id = ? AND property_id = ?",
                (user_id, property_id)
            )
            is_saved = False
        else:
            connection.execute(
                "INSERT INTO saved_properties (user_id, property_id) VALUES (?, ?)",
                (user_id, property_id)
            )
            is_saved = True
            
        connection.commit()
        return is_saved
    finally:
        connection.close()


def get_favorites(user_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            """
            SELECT p.*, sp.saved_at 
            FROM saved_properties sp
            JOIN properties p ON p.property_id = sp.property_id
            WHERE sp.user_id = ?
            ORDER BY sp.saved_at DESC
            """,
            (user_id,)
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def create_inquiry(property_id, client_id, message):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        # Find the assigned agent (if any) to route the inquiry
        agent_row = connection.execute(
            "SELECT agent_id FROM agent_assignments WHERE property_id = ? AND unassigned_at IS NULL",
            (property_id,)
        ).fetchone()
        agent_id = agent_row["agent_id"] if agent_row else None

        cursor = connection.execute(
            """
            INSERT INTO inquiries (property_id, client_id, assigned_agent_id, message)
            VALUES (?, ?, ?, ?)
            """,
            (property_id, client_id, agent_id, message)
        )
        inquiry_id = cursor.lastrowid
        
        # Notify the agent if one is assigned
        if agent_id:
            _insert_notification(
                connection,
                user_id=agent_id,
                notification_type="other",
                title="New Buyer Inquiry",
                message=f"You have a new inquiry for property #{property_id}.",
                related_entity_type="inquiry",
                related_entity_id=inquiry_id
            )
            
        connection.commit()
        return inquiry_id
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
        
def get_agent_inquiries(agent_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            """
            SELECT i.*, p.title AS property_title, u.full_name AS buyer_name
            FROM inquiries i
            JOIN properties p ON p.property_id = i.property_id
            JOIN users u ON u.user_id = i.client_id
            WHERE i.assigned_agent_id = ?
            ORDER BY i.created_at DESC
            """,
            (agent_id,)
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()
 
 
def get_buyer_inquiries(client_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            """
            SELECT i.*, p.title AS property_title, u.full_name AS agent_name
            FROM inquiries i
            JOIN properties p ON p.property_id = i.property_id
            LEFT JOIN users u ON u.user_id = i.assigned_agent_id
            WHERE i.client_id = ?
            ORDER BY i.created_at DESC
            """,
            (client_id,)
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()
        
if __name__ == "__main__":
    db_init()
    print(fetch_table("properties"))


def list_admin_inquiries():
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            """
            SELECT i.*, p.title AS property_title,
                   buyer.full_name AS buyer_name,
                   agent.full_name AS agent_name
            FROM inquiries i
            JOIN properties p ON p.property_id = i.property_id
            JOIN users buyer ON buyer.user_id = i.client_id
            LEFT JOIN users agent ON agent.user_id = i.assigned_agent_id
            ORDER BY i.created_at DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def assign_inquiry_agent(inquiry_id, agent_id):
    """Assign or reassign an inquiry and notify the newly assigned agent."""
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        inquiry = connection.execute(
            "SELECT inquiry_id, property_id, assigned_agent_id FROM inquiries WHERE inquiry_id = ?",
            (inquiry_id,),
        ).fetchone()
        if inquiry is None:
            return None

        agent = connection.execute(
            """
            SELECT u.user_id FROM users u
            JOIN user_roles ur ON ur.user_id = u.user_id
            WHERE u.user_id = ? AND u.is_active = 1 AND ur.role = 'agent'
            """,
            (agent_id,),
        ).fetchone()
        if agent is None:
            raise ValueError("Selected user is not an active agent")

        if inquiry["assigned_agent_id"] == agent_id:
            return {"changed": False, "property_id": inquiry["property_id"]}

        connection.execute(
            """
            UPDATE inquiries
            SET assigned_agent_id = ?, status = 'open', reply = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE inquiry_id = ?
            """,
            (agent_id, inquiry_id),
        )
        _insert_notification(
            connection,
            user_id=agent_id,
            notification_type="other",
            title="Buyer inquiry assigned to you",
            message=f"A buyer inquiry for property #{inquiry['property_id']} has been assigned to you.",
            related_entity_type="inquiry",
            related_entity_id=inquiry_id,
        )
        connection.commit()
        return {"changed": True, "property_id": inquiry["property_id"],
                "previous_agent_id": inquiry["assigned_agent_id"]}
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def list_properties_for_user(user_id, roles):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        if "admin" in roles:
            rows = connection.execute(
                "SELECT * FROM properties ORDER BY created_at DESC"
            ).fetchall()
        elif "agent" in roles:
            rows = connection.execute(
                """
                SELECT DISTINCT p.* FROM properties p
                JOIN agent_assignments aa ON aa.property_id = p.property_id
                WHERE aa.agent_id = ? AND aa.unassigned_at IS NULL
                ORDER BY p.created_at DESC
                """,
                (user_id,),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM properties WHERE owner_id = ? ORDER BY created_at DESC",
                (user_id,),
            ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def is_agent_assigned(agent_id, property_id):
    connection = get_connection()
    try:
        row = connection.execute(
            """
            SELECT 1 FROM agent_assignments
            WHERE agent_id = ? AND property_id = ? AND unassigned_at IS NULL
            LIMIT 1
            """,
            (agent_id, property_id),
        ).fetchone()
        return row is not None
    finally:
        connection.close()


def get_agent_profile(user_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute(
            """
            SELECT u.user_id, u.full_name, u.email, u.phone, u.is_active,
                   ap.bio, ap.license_number, ap.specialties,
                   ap.years_experience, ap.updated_at
            FROM users u
            JOIN user_roles ur ON ur.user_id = u.user_id AND ur.role = 'agent'
            LEFT JOIN agent_profiles ap ON ap.user_id = u.user_id
            WHERE u.user_id = ? AND u.is_active = 1
            """,
            (user_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


def list_public_agent_profiles():
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            """
            SELECT u.user_id, u.full_name, u.email, u.phone,
                   ap.bio, ap.license_number, ap.specialties,
                   ap.years_experience,
                   COUNT(DISTINCT aa.property_id) AS active_listings
            FROM users u
            JOIN user_roles ur ON ur.user_id = u.user_id AND ur.role = 'agent'
            LEFT JOIN agent_profiles ap ON ap.user_id = u.user_id
            LEFT JOIN agent_assignments aa
              ON aa.agent_id = u.user_id AND aa.unassigned_at IS NULL
            LEFT JOIN properties p
              ON p.property_id = aa.property_id AND p.status = 'available'
            WHERE u.is_active = 1
            GROUP BY u.user_id, u.full_name, u.email, u.phone,
                     ap.bio, ap.license_number, ap.specialties,
                     ap.years_experience
            ORDER BY u.full_name
            """
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def save_agent_profile(user_id, data):
    connection = get_connection()
    try:
        connection.execute(
            """
            INSERT INTO agent_profiles
                (user_id, bio, license_number, specialties, years_experience,
                 updated_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id) DO UPDATE SET
                bio = excluded.bio,
                license_number = excluded.license_number,
                specialties = excluded.specialties,
                years_experience = excluded.years_experience,
                updated_at = CURRENT_TIMESTAMP
            """,
            (user_id, data.get("bio"), data.get("license_number"),
             data.get("specialties"), data.get("years_experience")),
        )
        connection.commit()
        return get_agent_profile(user_id)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def fetch_property_features(property_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            """
            SELECT feature_id, feature_name, feature_value
            FROM property_features
            WHERE property_id = ?
            ORDER BY feature_name COLLATE NOCASE
            """,
            (property_id,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def replace_property_features(property_id, features):
    connection = get_connection()
    try:
        connection.execute("DELETE FROM property_features WHERE property_id = ?",
                           (property_id,))
        connection.executemany(
            """
            INSERT INTO property_features (property_id, feature_name, feature_value)
            VALUES (?, ?, ?)
            """,
            [(property_id, item["feature_name"], item.get("feature_value"))
             for item in features],
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def insert_property_image(property_id, image_path, alt_text, is_cover=False):
    connection = get_connection()
    try:
        if is_cover:
            connection.execute(
                "UPDATE property_images SET is_cover = 0 WHERE property_id = ?",
                (property_id,),
            )
        cursor = connection.execute(
            """
            INSERT INTO property_images
                (property_id, image_path, alt_text, display_order, is_cover)
            VALUES (?, ?, ?, COALESCE(
                (SELECT MAX(display_order) + 1 FROM property_images WHERE property_id = ?), 0
            ), ?)
            """,
            (property_id, image_path, alt_text, property_id, int(is_cover)),
        )
        connection.commit()
        return cursor.lastrowid
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def fetch_property_image(image_id, property_id):
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    try:
        row = connection.execute(
            """
            SELECT image_id, image_path, alt_text, is_cover
            FROM property_images WHERE image_id = ? AND property_id = ?
            """,
            (image_id, property_id),
        ).fetchone()
        return dict(row) if row else None
    finally:
        connection.close()


def delete_property_image(image_id, property_id):
    connection = get_connection()
    try:
        cursor = connection.execute(
            "DELETE FROM property_images WHERE image_id = ? AND property_id = ?",
            (image_id, property_id),
        )
        if cursor.rowcount:
            connection.execute(
                """
                UPDATE property_images SET is_cover = 1
                WHERE image_id = (
                    SELECT image_id FROM property_images
                    WHERE property_id = ?
                    ORDER BY display_order ASC, image_id ASC LIMIT 1
                )
                """,
                (property_id,),
            )
        connection.commit()
        return cursor.rowcount > 0
    finally:
        connection.close()
