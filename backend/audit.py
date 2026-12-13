import json


def record_activity(actor_user_id, action, entity_type, entity_id=None,
                    details=None, ip_address=None):
    """Persist an audit event in its own short database transaction."""
    from backend.database import get_connection

    connection = get_connection()
    try:
        connection.execute(
            """
            INSERT INTO activity_logs (
                actor_user_id, action, entity_type, entity_id, details, ip_address
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                actor_user_id,
                action,
                entity_type,
                entity_id,
                json.dumps(details, ensure_ascii=False, default=str) if details is not None else None,
                ip_address,
            ),
        )
        connection.commit()
    finally:
        connection.close()
