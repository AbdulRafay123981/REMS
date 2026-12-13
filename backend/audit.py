import json


def log_activity(connection, actor_user_id, action, entity_type, entity_id=None,
                 details=None, ip_address=None):
    """Write an audit event using the caller's existing transaction."""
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
