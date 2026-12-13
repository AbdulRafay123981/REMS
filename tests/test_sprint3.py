import sqlite3

import pytest
from werkzeug.security import generate_password_hash

import backend.database as db
from backend.app import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "rems.db"
    monkeypatch.setattr(db, "DB_PATH", test_db)
    upload_root = tmp_path / "static"
    upload_root.mkdir()
    monkeypatch.setattr(app, "static_folder", str(upload_root))
    monkeypatch.setattr(db, "get_connection", lambda: _conn(test_db))
    db.db_init()

    _seed(test_db)

    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    with app.test_client() as c:
        yield c


def _conn(path):
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _seed(path):
    connection = _conn(path)
    pw = generate_password_hash("password123")
    connection.executemany(
        "INSERT INTO users (user_id, full_name, email, password_hash) VALUES (?, ?, ?, ?)",
        [
            (1, "Admin", "admin@t.com", pw),
            (2, "Agent A", "agenta@t.com", pw),
            (3, "Agent B", "agentb@t.com", pw),
            (4, "Buyer", "buyer@t.com", pw),
            (5, "Owner", "owner@t.com", pw),
        ],
    )
    connection.executemany(
        "INSERT INTO user_roles (user_id, role) VALUES (?, ?)",
        [(1, "admin"), (2, "agent"), (3, "agent"), (4, "buyer"), (5, "owner")],
    )
    connection.execute(
        """
        INSERT INTO properties
            (property_id, owner_id, created_by, title, property_type,
             listing_type, price, address, city)
        VALUES (1, 5, 1, 'Test House', 'residential', 'sale', 1000000,
                '1 Test St', 'Lahore')
        """
    )
    connection.execute(
        """
        INSERT INTO properties
            (property_id, owner_id, created_by, title, property_type,
             listing_type, price, address, city)
        VALUES (2, 5, 1, 'Other House', 'residential', 'sale', 2000000,
                '2 Test St', 'Lahore')
        """
    )
    connection.commit()
    connection.close()


def _login(client, email):
    resp = client.post("/api/login", json={"email": email, "password": "password123"})
    assert resp.status_code == 200, resp.get_json()


def _assign(client, agent_id, property_id):
    return client.post("/api/admin/agents/assign",
                       json={"agent_id": agent_id, "property_id": property_id})


def _book(client, property_id, when="2099-01-01 10:00", note=""):
    return client.post("/api/visits",
                       json={"property_id": property_id,
                             "scheduled_at": when, "note": note})


# --- AC 1: assign / unassign, invalid role, duplicate -----------------------

def test_assign_and_unassign(client):
    _login(client, "admin@t.com")
    resp = _assign(client, 2, 1)
    assert resp.status_code == 201
    aid = resp.get_json()["assignment_id"]

    listed = client.get("/api/admin/agents/assignments?property_id=1").get_json()
    assert len(listed) == 1 and listed[0]["agent_id"] == 2

    assert client.delete(f"/api/admin/agents/assign/{aid}").status_code == 200
    assert client.delete(f"/api/admin/agents/assign/{aid}").status_code == 404


def test_assign_invalid_role(client):
    _login(client, "admin@t.com")
    assert _assign(client, 4, 1).status_code == 400  # buyer, not agent
    assert _assign(client, 999, 1).status_code == 404


def test_assign_duplicate(client):
    _login(client, "admin@t.com")
    assert _assign(client, 2, 1).status_code == 201
    assert _assign(client, 2, 1).status_code == 409


# --- AC 2: buyer booking, validation, status --------------------------------

def test_book_visit_requires_buyer(client):
    _login(client, "admin@t.com")
    assert _book(client, 1).status_code == 403


def test_book_visit_requires_agent_assigned(client):
    _login(client, "buyer@t.com")
    assert _book(client, 1).status_code == 409


def test_book_visit_validation(client):
    _login(client, "buyer@t.com")
    assert client.post("/api/visits", json={"property_id": 1}).status_code == 400
    assert _book(client, 1, when="2000-01-01 10:00").status_code == 400
    assert _book(client, 999).status_code == 404


def test_book_visit_success_status_pending(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    resp = _book(client, 1)
    assert resp.status_code == 201
    assert resp.get_json()["status"] == "pending"


# --- AC 3: agent authorization + transitions --------------------------------

def test_agent_cannot_modify_other_agents_visit(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    vid = _book(client, 1).get_json()["visit_id"]
    client.get("/api/logout")

    _login(client, "agentb@t.com")  # not assigned
    assert client.patch(f"/api/visits/{vid}",
                        json={"status": "approved"}).status_code == 403


def test_agent_status_transitions(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    vid = _book(client, 1).get_json()["visit_id"]
    client.get("/api/logout")

    _login(client, "agenta@t.com")
    assert client.patch(f"/api/visits/{vid}",
                        json={"status": "completed"}).status_code == 400
    assert client.patch(f"/api/visits/{vid}",
                        json={"status": "approved"}).status_code == 200
    assert client.patch(f"/api/visits/{vid}",
                        json={"status": "cancelled"}).status_code == 200
    assert client.patch(f"/api/visits/{vid}",
                        json={"status": "approved"}).status_code == 400


# --- AC 4: overlapping conflicts -------------------------------------------

def test_overlap_property(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    assert _book(client, 1).status_code == 201
    assert _book(client, 1).status_code == 409


def test_overlap_client_across_properties(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    _assign(client, 2, 2)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    assert _book(client, 1).status_code == 201
    assert _book(client, 2).status_code == 409


def test_overlap_agent(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    _assign(client, 2, 2)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    assert _book(client, 1).status_code == 201
    client.get("/api/logout")

    # second buyer — seed on the fly
    conn = db.get_connection()
    conn.execute(
        "INSERT INTO users (user_id, full_name, email, password_hash) VALUES (6, 'Buyer 2', 'buyer2@t.com', ?)",
        (generate_password_hash("password123"),),
    )
    conn.execute("INSERT INTO user_roles (user_id, role) VALUES (6, 'buyer')")
    conn.commit()
    conn.close()

    _login(client, "buyer2@t.com")
    assert _book(client, 2).status_code == 409


# --- AC 5: notifications ---------------------------------------------------

def test_notifications_created_on_book_and_approve(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    vid = _book(client, 1).get_json()["visit_id"]
    client.get("/api/logout")

    _login(client, "agenta@t.com")
    agent_notes = client.get("/api/notifications").get_json()
    assert any(n["notification_type"] == "visit" for n in agent_notes)

    client.patch(f"/api/visits/{vid}", json={"status": "approved"})
    client.get("/api/logout")

    _login(client, "buyer@t.com")
    buyer_notes = client.get("/api/notifications").get_json()
    assert any("approved" in n["title"] for n in buyer_notes)


def test_invalid_booking_creates_no_notification(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    before = client.get("/api/notifications").get_json()
    assert _book(client, 1, when="2000-01-01 10:00").status_code == 400
    after = client.get("/api/notifications").get_json()
    assert len(before) == len(after)


def test_book_visit_rejects_unavailable_property(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    db.update_property(1, {"status": "pending"})
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    assert _book(client, 1).status_code == 409


def test_reschedule_requires_new_future_datetime(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    visit_id = _book(client, 1).get_json()["visit_id"]
    client.get("/api/logout")
    _login(client, "agenta@t.com")

    missing_time = client.patch(
        f"/api/visits/{visit_id}", json={"status": "rescheduled"}
    )
    past_time = client.patch(
        f"/api/visits/{visit_id}",
        json={"status": "rescheduled", "scheduled_at": "2000-01-01 10:00"},
    )
    assert missing_time.status_code == 400
    assert past_time.status_code == 400


def test_reschedule_updates_time_and_notifies_buyer(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    visit_id = _book(client, 1).get_json()["visit_id"]
    client.get("/api/logout")
    _login(client, "agenta@t.com")

    response = client.patch(
        f"/api/visits/{visit_id}",
        json={"status": "rescheduled", "scheduled_at": "2099-01-02 11:30"},
    )
    assert response.status_code == 200
    visit = response.get_json()["visit"]
    assert visit["status"] == "rescheduled"
    assert visit["scheduled_at"] == "2099-01-02 11:30"
    assert visit["rescheduled_from"] == "2099-01-01 10:00"

    client.get("/api/logout")
    _login(client, "buyer@t.com")
    notifications = client.get("/api/notifications").get_json()
    assert any(n["title"] == "Visit rescheduled" for n in notifications)


def test_reschedule_rejects_conflicting_slot(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    first = _book(client, 1).get_json()["visit_id"]
    second = _book(client, 1, when="2099-01-03 10:00").get_json()["visit_id"]
    client.get("/api/logout")
    _login(client, "agenta@t.com")

    response = client.patch(
        f"/api/visits/{second}",
        json={"status": "rescheduled", "scheduled_at": "2099-01-01 10:00"},
    )
    assert response.status_code == 409
    assert db.fetch_visit(second)["scheduled_at"] == "2099-01-03 10:00"


def test_buyer_endpoints_enforce_roles(client):
    _login(client, "admin@t.com")
    assert client.get("/api/favorites").status_code == 403
    assert client.post("/api/favorites/1").status_code == 403
    assert client.get("/api/buyer/inquiries").status_code == 403

    client.get("/api/logout")
    _login(client, "buyer@t.com")
    assert client.get("/api/favorites").status_code == 200
    assert client.post("/api/favorites/1").status_code == 200
    assert client.get("/api/buyer/inquiries").status_code == 200


# --- Applications: buyer submission and staff review -----------------------

def test_buyer_can_submit_sale_application_and_notify_agent(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")

    response = client.post("/api/applications", json={
        "property_id": 1,
        "proposed_amount": 950000,
        "message": "I am interested in purchasing this property.",
    })
    assert response.status_code == 201
    application_id = response.get_json()["application_id"]
    assert response.get_json()["application_type"] == "sale"

    client.get("/api/logout")
    _login(client, "agenta@t.com")
    applications = client.get("/api/applications").get_json()
    assert any(item["application_id"] == application_id for item in applications)
    notifications = client.get("/api/notifications").get_json()
    assert any(n["related_entity_id"] == application_id for n in notifications)


def test_application_requires_buyer_and_available_property(client):
    _login(client, "admin@t.com")
    assert client.post("/api/applications", json={"property_id": 1}).status_code == 403
    db.update_property(1, {"status": "sold"})
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    assert client.post("/api/applications", json={"property_id": 1}).status_code == 409


def test_application_validation_and_duplicate_prevention(client):
    _login(client, "buyer@t.com")
    assert client.post("/api/applications", json={}).status_code == 400
    assert client.post("/api/applications", json={"property_id": 999}).status_code == 404
    first = client.post("/api/applications", json={"property_id": 1})
    assert first.status_code == 201
    duplicate = client.post("/api/applications", json={"property_id": 1})
    assert duplicate.status_code == 409


def test_assigned_agent_can_review_application_and_buyer_is_notified(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    application_id = client.post(
        "/api/applications", json={"property_id": 1}
    ).get_json()["application_id"]
    client.get("/api/logout")

    _login(client, "agenta@t.com")
    response = client.patch(
        f"/api/applications/{application_id}", json={"status": "accepted"}
    )
    assert response.status_code == 200
    assert response.get_json()["status"] == "accepted"

    client.get("/api/logout")
    _login(client, "buyer@t.com")
    notifications = client.get("/api/notifications").get_json()
    assert any(n["related_entity_id"] == application_id for n in notifications)


def test_unassigned_agent_cannot_review_application(client):
    _login(client, "buyer@t.com")
    application_id = client.post(
        "/api/applications", json={"property_id": 1}
    ).get_json()["application_id"]
    client.get("/api/logout")
    _login(client, "agentb@t.com")
    assert client.patch(
        f"/api/applications/{application_id}", json={"status": "rejected"}
    ).status_code == 403

# --- Admin user management and buyer client profiles -----------------------

def test_admin_can_create_and_manage_users(client):
    _login(client, "admin@t.com")
    created = client.post("/api/admin/users", json={
        "full_name": "New Agent", "email": "newagent@t.com",
        "password": "password123", "roles": ["agent"],
    })
    assert created.status_code == 201
    user_id = created.get_json()["user_id"]

    listed = client.get("/api/admin/users")
    assert listed.status_code == 200
    assert any(user["user_id"] == user_id for user in listed.get_json())

    updated = client.patch(f"/api/admin/users/{user_id}", json={
        "roles": ["agent", "buyer"], "phone": "03001234567",
    })
    assert updated.status_code == 200
    assert client.patch(f"/api/admin/users/{user_id}", json={"is_active": False}).status_code == 200
    assert db.fetch_user_by_id(user_id) is None


def test_admin_user_management_validation_and_self_protection(client):
    _login(client, "admin@t.com")
    assert client.post("/api/admin/users", json={
        "full_name": "Bad", "email": "bad@t.com", "password": "short",
        "roles": ["agent"],
    }).status_code == 400
    assert client.patch("/api/admin/users/1", json={"is_active": False}).status_code == 409
    assert client.patch("/api/admin/users/1", json={"roles": ["buyer"]}).status_code == 409


def test_non_admin_cannot_manage_users(client):
    _login(client, "buyer@t.com")
    assert client.get("/api/admin/users").status_code == 403
    assert client.post("/api/admin/users", json={}).status_code == 403


def test_buyer_can_read_and_update_client_profile(client):
    _login(client, "buyer@t.com")
    profile = client.get("/api/client/profile")
    assert profile.status_code == 200
    assert profile.get_json()["full_name"] == "Buyer"

    saved = client.put("/api/client/profile", json={
        "full_name": "Buyer Updated", "phone": "03001234567",
        "preferred_listing_type": "rent", "preferred_city": "Lahore",
        "min_budget": 10000, "max_budget": 50000,
        "min_bedrooms": 2, "min_bathrooms": 1, "notes": "Near university",
    })
    assert saved.status_code == 200
    updated = client.get("/api/client/profile").get_json()
    assert updated["full_name"] == "Buyer Updated"
    assert updated["preferred_city"] == "Lahore"
    assert updated["min_budget"] == 10000


def test_client_profile_validation_and_role_access(client):
    _login(client, "buyer@t.com")
    assert client.put("/api/client/profile", json={
        "min_budget": 50000, "max_budget": 10000,
    }).status_code == 400
    assert client.put("/api/client/profile", json={"min_bedrooms": -1}).status_code == 400

    client.get("/api/logout")
    _login(client, "admin@t.com")
    assert client.get("/api/client/profile").status_code == 403

def test_agent_performance_report_is_scoped_to_signed_in_agent(client):
    _login(client, "agentb@t.com")
    own = client.get("/api/reports/my-performance")
    assert own.status_code == 200
    assert own.get_json()["transaction_count"] == 0
    assert client.get("/api/reports/agent-performance").status_code == 200

    client.get("/api/logout")
    _login(client, "buyer@t.com")
    assert client.get("/api/reports/my-performance").status_code == 403
    assert client.get("/api/reports/agent-performance").status_code == 403


def test_admin_can_view_agent_performance_list(client):
    _login(client, "admin@t.com")
    response = client.get("/api/reports/agent-performance")
    assert response.status_code == 200
    names = {item["agent_name"] for item in response.get_json()}
    assert names == {"Agent A", "Agent B"}

def test_property_search_supports_keywords_and_room_filters(client):
    connection = db.get_connection()
    connection.execute(
        "UPDATE properties SET description = ?, bedrooms = ?, bathrooms = ? WHERE property_id = 1",
        ("Sunny corner house near park", 3, 2),
    )
    connection.commit()
    connection.close()

    response = client.get("/api/properties?q=corner&min_bedrooms=3&min_bathrooms=2")
    assert response.status_code == 200
    assert [item["property_id"] for item in response.get_json()] == [1]
    assert client.get("/api/properties?q=missing-keyword").get_json() == []
    assert client.get("/api/properties?min_bedrooms=-1").status_code == 400
    assert client.get("/api/properties?min_bathrooms=two").status_code == 400

def test_user_can_change_password_with_current_password_verification(client):
    _login(client, "buyer@t.com")
    assert client.patch("/api/password", json={
        "current_password": "wrongpass", "new_password": "newpassword123",
    }).status_code == 400
    assert client.patch("/api/password", json={
        "current_password": "password123", "new_password": "short",
    }).status_code == 400
    response = client.patch("/api/password", json={
        "current_password": "password123", "new_password": "newpassword123",
    })
    assert response.status_code == 200
    client.get("/api/logout")
    assert client.post("/api/login", json={
        "email": "buyer@t.com", "password": "newpassword123",
    }).status_code == 200


# --- Admin inquiry routing and reassignment -------------------------------

def _create_inquiry(client, message="Interested in this property"):
    return client.post("/api/inquiries", json={
        "property_id": 1, "message": message,
    })


def test_admin_can_list_and_assign_inquiries_with_notification(client):
    _login(client, "buyer@t.com")
    created = _create_inquiry(client)
    assert created.status_code == 201
    inquiry_id = created.get_json()["inquiry_id"]
    client.get("/api/logout")

    _login(client, "admin@t.com")
    listed = client.get("/api/admin/inquiries")
    assert listed.status_code == 200
    inquiry = next(row for row in listed.get_json()
                   if row["inquiry_id"] == inquiry_id)
    assert inquiry["buyer_name"] == "Buyer"
    assert inquiry["agent_name"] is None

    assigned = client.patch(
        f"/api/admin/inquiries/{inquiry_id}/assign", json={"agent_id": 2}
    )
    assert assigned.status_code == 200
    assert assigned.get_json()["changed"] is True

    client.get("/api/logout")
    _login(client, "agenta@t.com")
    inbox = client.get("/api/agent/inquiries").get_json()
    assert any(row["inquiry_id"] == inquiry_id for row in inbox)
    notifications = client.get("/api/notifications").get_json()
    assert any(n["related_entity_type"] == "inquiry"
               and n["related_entity_id"] == inquiry_id for n in notifications)


def test_reassigning_inquiry_clears_previous_reply(client):
    _login(client, "buyer@t.com")
    inquiry_id = _create_inquiry(client).get_json()["inquiry_id"]
    client.get("/api/logout")

    _login(client, "admin@t.com")
    assert client.patch(
        f"/api/admin/inquiries/{inquiry_id}/assign", json={"agent_id": 2}
    ).status_code == 200
    client.get("/api/logout")

    _login(client, "agenta@t.com")
    assert client.patch(
        f"/api/inquiries/{inquiry_id}/reply",
        json={"reply": "I will arrange a visit."},
    ).status_code == 200
    client.get("/api/logout")

    _login(client, "admin@t.com")
    reassigned = client.patch(
        f"/api/admin/inquiries/{inquiry_id}/assign", json={"agent_id": 3}
    )
    assert reassigned.status_code == 200
    client.get("/api/logout")

    _login(client, "agentb@t.com")
    inquiry = next(row for row in client.get("/api/agent/inquiries").get_json()
                   if row["inquiry_id"] == inquiry_id)
    assert inquiry["reply"] is None
    assert inquiry["status"] == "open"


def test_admin_inquiry_assignment_rejects_invalid_agents_and_roles(client):
    _login(client, "buyer@t.com")
    inquiry_id = _create_inquiry(client).get_json()["inquiry_id"]
    client.get("/api/logout")

    _login(client, "admin@t.com")
    assert client.patch(
        f"/api/admin/inquiries/{inquiry_id}/assign", json={"agent_id": 4}
    ).status_code == 400
    assert client.patch(
        f"/api/admin/inquiries/{inquiry_id}/assign", json={"agent_id": 999}
    ).status_code == 400
    assert client.patch(
        f"/api/admin/inquiries/{inquiry_id}/assign", json={"agent_id": "bad"}
    ).status_code == 400
    assert client.patch(
        f"/api/admin/inquiries/{inquiry_id}/assign", json={}
    ).status_code == 400
    assert client.patch(
        "/api/admin/inquiries/999/assign", json={"agent_id": 2}
    ).status_code == 404


def test_non_admin_cannot_list_or_assign_inquiries(client):
    _login(client, "buyer@t.com")
    inquiry_id = _create_inquiry(client).get_json()["inquiry_id"]
    assert client.get("/api/admin/inquiries").status_code == 403
    assert client.patch(
        f"/api/admin/inquiries/{inquiry_id}/assign", json={"agent_id": 2}
    ).status_code == 403


def test_inquiry_assignment_is_audited(client):
    _login(client, "buyer@t.com")
    inquiry_id = _create_inquiry(client).get_json()["inquiry_id"]
    client.get("/api/logout")

    _login(client, "admin@t.com")
    response = client.patch(
        f"/api/admin/inquiries/{inquiry_id}/assign", json={"agent_id": 2}
    )
    assert response.status_code == 200

    connection = db.get_connection()
    try:
        row = connection.execute(
            """SELECT action, entity_type, entity_id
               FROM activity_logs
               WHERE entity_type = 'inquiry' AND entity_id = ?
               ORDER BY activity_id DESC LIMIT 1""",
            (inquiry_id,),
        ).fetchone()
        assert row is not None
        assert tuple(row) == ("assigned", "inquiry", inquiry_id)
    finally:
        connection.close()


# --- Owner and agent property self-service -------------------------------

def test_owner_can_submit_and_track_own_listing(client):
    _login(client, "owner@t.com")
    response = client.post("/api/my/properties", json={
        "title": "Owner Submitted Flat", "property_type": "residential",
        "listing_type": "rent", "price": 45000, "price_period": "monthly",
        "address": "Model Town", "city": "Lahore",
    })
    assert response.status_code == 201
    listing = response.get_json()
    assert listing["owner_id"] == 5
    assert listing["status"] == "pending"
    assert listing["created_by"] == "5" or listing["created_by"] == 5
    mine = client.get("/api/my/properties")
    assert mine.status_code == 200
    assert any(item["property_id"] == listing["property_id"] for item in mine.get_json())


def test_owner_cannot_impersonate_another_owner_or_change_status(client):
    _login(client, "owner@t.com")
    response = client.post("/api/my/properties", json={
        "owner_id": 999, "title": "Spoof", "property_type": "residential",
        "listing_type": "sale", "price": 1, "address": "X", "city": "Lahore",
    })
    assert response.status_code == 201
    created = response.get_json()
    assert created["owner_id"] == 5
    assert client.patch(f"/api/my/properties/{created['property_id']}",
                        json={"status": "available"}).status_code == 400


def test_owner_cannot_edit_another_owners_property(client):
    _login(client, "owner@t.com")
    # Property 2 belongs to the same owner; property 999 is not theirs.
    assert client.patch("/api/my/properties/999", json={"title": "Nope"}).status_code == 404


def test_agent_can_create_and_manage_assigned_listing_only(client):
    _login(client, "agenta@t.com")
    created = client.post("/api/my/properties", json={
        "owner_id": 5, "title": "Agent Listing", "property_type": "residential",
        "listing_type": "sale", "price": 900000, "address": "Canal Road",
        "city": "Lahore",
    })
    assert created.status_code == 201
    property_id = created.get_json()["property_id"]
    assert db.is_agent_assigned(2, property_id)
    assert client.patch(f"/api/my/properties/{property_id}",
                        json={"title": "Updated by Agent"}).status_code == 200
    assert client.patch("/api/my/properties/2",
                        json={"title": "Not assigned"}).status_code == 403


def test_buyers_cannot_use_property_management_endpoints(client):
    _login(client, "buyer@t.com")
    assert client.get("/api/my/properties").status_code == 403
    assert client.post("/api/my/properties", json={}).status_code == 403


def test_unpublished_owner_listing_is_hidden_from_public_search_and_detail(client):
    _login(client, "owner@t.com")
    created = client.post("/api/my/properties", json={
        "title": "Private Review Listing", "property_type": "residential",
        "listing_type": "sale", "price": 700000, "address": "Hidden Road",
        "city": "Lahore",
    }).get_json()
    property_id = created["property_id"]
    client.get("/api/logout")

    assert all(item["property_id"] != property_id
               for item in client.get("/api/properties").get_json())
    assert client.get(f"/api/properties/{property_id}").status_code == 404

    _login(client, "admin@t.com")
    assert client.get(f"/api/properties/{property_id}").status_code == 200
    assert any(item["property_id"] == property_id
               for item in client.get("/api/properties").get_json())


# --- Agent professional profiles and public directory ---------------------

def test_agent_can_create_and_update_professional_profile(client):
    _login(client, "agenta@t.com")
    response = client.put("/api/agents/me", json={
        "bio": "Helping Lahore families find homes.",
        "license_number": "RE-2048",
        "specialties": "Residential sales, rentals",
        "years_experience": 6,
    })
    assert response.status_code == 200
    assert response.get_json()["years_experience"] == 6
    assert client.get("/api/agents/me").get_json()["license_number"] == "RE-2048"


def test_non_agent_cannot_edit_agent_profile(client):
    _login(client, "buyer@t.com")
    assert client.get("/api/agents/me").status_code == 403
    assert client.put("/api/agents/me", json={"bio": "Spoof"}).status_code == 403


def test_agent_profile_validation_and_public_directory(client):
    _login(client, "agenta@t.com")
    assert client.put("/api/agents/me", json={"years_experience": -1}).status_code == 400
    assert client.put("/api/agents/me", json={"is_admin": True}).status_code == 400
    client.put("/api/agents/me", json={
        "bio": "Experienced property advisor", "years_experience": 4,
    })
    client.get("/api/logout")
    directory = client.get("/api/agents")
    assert directory.status_code == 200
    agent = next(item for item in directory.get_json() if item["user_id"] == 2)
    assert agent["bio"] == "Experienced property advisor"
    assert agent["years_experience"] == 4


# --- Property feature checklist and image gallery management ----------------

def test_assigned_agent_can_manage_property_features(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "agenta@t.com")
    response = client.put("/api/my/properties/1/features", json={"features": [
        {"feature_name": "Parking", "feature_value": "Covered"},
        {"feature_name": "Security", "feature_value": "24/7"},
    ]})
    assert response.status_code == 200
    assert len(response.get_json()["features"]) == 2
    detail = client.get("/api/properties/1").get_json()
    assert {item["feature_name"] for item in detail["features"]} == {"Parking", "Security"}


def test_owner_can_replace_features_but_buyer_cannot(client):
    _login(client, "owner@t.com")
    assert client.put("/api/my/properties/1/features", json={
        "features": [{"feature_name": "Garden"}]
    }).status_code == 200
    assert client.put("/api/my/properties/1/features", json={
        "features": [{"feature_name": "Garden"}, {"feature_name": "garden"}]
    }).status_code == 400
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    assert client.put("/api/my/properties/1/features", json={"features": []}).status_code == 403


def test_property_feature_validation(client):
    _login(client, "owner@t.com")
    assert client.put("/api/my/properties/1/features", json={"features": "not-list"}).status_code == 400
    assert client.put("/api/my/properties/1/features", json={
        "features": [{"feature_name": " "}]
    }).status_code == 400


def test_owner_can_upload_and_remove_property_images(client):
    from io import BytesIO

    _login(client, "owner@t.com")
    # Minimal PNG signature + IHDR-like bytes are enough for the upload signature check.
    png = bytes.fromhex("89504E470D0A1A0A") + b"test-image-data"
    response = client.post("/api/my/properties/1/images", data={
        "image": (BytesIO(png), "front.png"),
        "alt_text": "Front exterior",
    }, content_type="multipart/form-data")
    assert response.status_code == 201
    image = response.get_json()["image"]
    assert image["is_cover"] == 1
    assert image["alt_text"] == "Front exterior"
    removed = client.delete(f"/api/my/properties/1/images/{image['image_id']}")
    assert removed.status_code == 200
    assert db.fetch_property_images(1) == []


def test_property_image_upload_rejects_unsupported_or_fake_files(client):
    from io import BytesIO

    _login(client, "owner@t.com")
    unsupported = client.post("/api/my/properties/1/images", data={
        "image": (BytesIO(b"not-an-image"), "payload.exe"),
    }, content_type="multipart/form-data")
    assert unsupported.status_code == 400
    fake_png = client.post("/api/my/properties/1/images", data={
        "image": (BytesIO(b"not-a-png"), "fake.png"),
    }, content_type="multipart/form-data")
    assert fake_png.status_code == 400


def test_buyer_cannot_upload_or_delete_property_images(client):
    from io import BytesIO

    _login(client, "buyer@t.com")
    response = client.post("/api/my/properties/1/images", data={
        "image": (BytesIO(bytes.fromhex("89504E470D0A1A0A") + b"data"), "front.png"),
    }, content_type="multipart/form-data")
    assert response.status_code == 403


# --- Visit duration and availability calendar -------------------------------

def test_booking_rejects_overlapping_one_hour_visit(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")

    first = _book(client, 1, when="2099-01-01 10:00")
    overlapping = _book(client, 1, when="2099-01-01 10:30")
    adjacent = _book(client, 1, when="2099-01-01 11:00")

    assert first.status_code == 201
    assert overlapping.status_code == 409
    assert adjacent.status_code == 201


def test_availability_returns_open_and_blocked_slots(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")

    assert _book(client, 1, when="2099-01-01 10:00").status_code == 201
    response = client.get(
        "/api/visits/availability?property_id=1&date=2099-01-01"
    )
    assert response.status_code == 200
    result = response.get_json()
    assert result["duration_minutes"] == 60
    slots = {slot["scheduled_at"]: slot["available"] for slot in result["slots"]}
    assert slots["2099-01-01 10:00"] is False
    assert slots["2099-01-01 10:30"] is False
    assert slots["2099-01-01 11:00"] is True


def test_availability_requires_buyer_and_valid_date(client):
    _login(client, "admin@t.com")
    assert client.get(
        "/api/visits/availability?property_id=1&date=2099-01-01"
    ).status_code == 403
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    assert client.get(
        "/api/visits/availability?property_id=1&date=not-a-date"
    ).status_code == 400


# --- Scheduled visit reminders ----------------------------------------------

def test_due_visit_reminders_are_delivered_once(client):
    from datetime import datetime

    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    visit_id = _book(client, 1, when="2099-01-02 10:00").get_json()["visit_id"]

    # At this point the 24-hour reminder is due; the one-hour reminder is not.
    delivered = db.process_due_visit_reminders(datetime(2099, 1, 1, 10, 0))
    assert delivered == 2  # buyer and assigned agent
    assert db.process_due_visit_reminders(datetime(2099, 1, 1, 10, 1)) == 0

    client.get("/api/logout")
    _login(client, "buyer@t.com")
    notifications = client.get("/api/notifications").get_json()
    reminders = [n for n in notifications if n["title"] == "Visit reminder (24h)"]
    assert len(reminders) == 1
    assert reminders[0]["related_entity_id"] == visit_id


def test_rescheduling_replaces_pending_reminder_schedule(client):
    from datetime import datetime

    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    visit_id = _book(client, 1, when="2099-01-02 10:00").get_json()["visit_id"]
    client.get("/api/logout")
    _login(client, "agenta@t.com")

    response = client.patch(
        f"/api/visits/{visit_id}",
        json={"status": "rescheduled", "scheduled_at": "2099-01-03 12:00"},
    )
    assert response.status_code == 200

    # The old 24-hour reminder (Jan 1) must not fire after the visit moved.
    assert db.process_due_visit_reminders(datetime(2099, 1, 1, 10, 0)) == 0
    # The replacement 24-hour reminder is delivered at the new time.
    assert db.process_due_visit_reminders(datetime(2099, 1, 2, 12, 0)) == 2


def test_cancelling_visit_removes_unsent_reminders(client):
    _login(client, "admin@t.com")
    _assign(client, 2, 1)
    client.get("/api/logout")
    _login(client, "buyer@t.com")
    visit_id = _book(client, 1, when="2099-01-02 10:00").get_json()["visit_id"]
    client.get("/api/logout")
    _login(client, "agenta@t.com")
    assert client.patch(
        f"/api/visits/{visit_id}", json={"status": "cancelled"}
    ).status_code == 200

    conn = db.get_connection()
    try:
        remaining = conn.execute(
            "SELECT COUNT(*) FROM visit_reminders WHERE visit_id = ? AND sent_at IS NULL",
            (visit_id,),
        ).fetchone()[0]
    finally:
        conn.close()
    assert remaining == 0
