import sqlite3
from pathlib import Path
from werkzeug.security import generate_password_hash

DB_PATH = Path(__file__).resolve().parent / "database" / "rems.db"

def seed():
    print("Connecting to database...")
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    
        # Create tables if they don't exist
    print("Initializing database schema...")
    schema_path = Path(__file__).resolve().parent / "database" / "schema.sql"
    with open(schema_path, "r") as f:
        conn.executescript(f.read())
    
    print("Clearing existing data...")
    tables = [
        "notifications", 
        "payments", 
        "invoices", 
        "transactions", 
        "inquiries", 
        "applications", 
        "visits", 
        "agent_assignments", 
        "property_features", 
        "property_images", 
        "properties", 
        "client_profiles", 
        "user_roles", 
        "users"
    ]
    for table in tables:
        conn.execute(f"DELETE FROM {table}")
    pw_hash = generate_password_hash("password123")
    
    print("Creating users...")
    users = [
        (1, "Admin User", "admin@rems.com", pw_hash),
        (2, "Agent Smith", "agent1@rems.com", pw_hash),
        (3, "Agent Sarah", "agent2@rems.com", pw_hash),
        (4, "Buyer Bob", "buyer1@rems.com", pw_hash),
        (5, "Buyer Alice", "buyer2@rems.com", pw_hash),
        (6, "Owner John", "owner1@rems.com", pw_hash),
        (7, "Owner Jane", "owner2@rems.com", pw_hash),
    ]
    conn.executemany("INSERT INTO users (user_id, full_name, email, password_hash) VALUES (?, ?, ?, ?)", users)
    
    print("Assigning roles...")
    roles = [
        (1, "admin"), (2, "agent"), (3, "agent"), 
        (4, "buyer"), (5, "buyer"), 
        (6, "owner"), (7, "owner")
    ]
    conn.executemany("INSERT INTO user_roles (user_id, role) VALUES (?, ?)", roles)
    
    print("Creating properties...")
    # Notice we added price_period as the 8th parameter in the tuples below
    props = [
        (1, 6, 1, "Luxury Villa in DHA", "residential", "sale", 45000000, None, "Phase 6, DHA", "Lahore", "available"),
        (2, 7, 1, "Cozy Apartment", "residential", "rent", 85000, "monthly", "Gulberg III", "Lahore", "available"),
        (3, 6, 1, "Commercial Plaza", "commercial", "rent", 250000, "monthly", "Blue Area", "Islamabad", "available"),
        (4, 7, 1, "Green Mountain Home", "residential", "sale", 12000000, None, "Bahria Town", "Rawalpindi", "available"),
    ]
    conn.executemany("""
        INSERT INTO properties (property_id, owner_id, created_by, title, property_type, listing_type, price, price_period, address, city, status) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, props)
    
    print("Assigning agents to properties...")
    assignments = [
        (2, 1, 1), # Agent Smith -> Villa
        (3, 2, 1), # Agent Sarah -> Apartment
        (2, 4, 1), # Agent Smith -> Mountain Home
    ]
    conn.executemany("INSERT INTO agent_assignments (agent_id, property_id, assigned_by) VALUES (?, ?, ?)", assignments)
    
    print("Creating visits...")
    visits = [
        # Pending visit: Buyer Bob -> Villa (Agent Smith)
        (1, 4, 2, "2026-12-15 10:00", "pending", "Looking forward to it!"),
        # Approved visit: Buyer Alice -> Apartment (Agent Sarah)
        (2, 5, 3, "2026-12-18 14:00", "approved", "Please bring the keys."),
        # Completed visit: Buyer Bob -> Mountain Home (Agent Smith)
        (4, 4, 2, "2026-12-01 11:00", "completed", "Loved the house."),
    ]
    conn.executemany("""
        INSERT INTO visits (property_id, client_id, assigned_agent_id, scheduled_at, status, note) 
        VALUES (?, ?, ?, ?, ?, ?)
    """, visits)
    
    print("Creating notifications...")
    notifs = [
        # Agent Smith (id 2) gets notified about the pending visit
        (2, "visit", "New visit request", "A visit was requested for 2026-12-15 10:00.", "visit", 1),
        # Buyer Alice (id 5) gets notified about the approved visit
        (5, "visit", "Visit approved", "Your visit on 2026-12-18 14:00 is now approved.", "visit", 2),
        # Buyer Bob (id 4) gets notified about the completed visit
        (4, "visit", "Visit completed", "Your visit on 2026-12-01 11:00 is now completed.", "visit", 3),
    ]
    conn.executemany("""
        INSERT INTO notifications (user_id, notification_type, title, message, related_entity_type, related_entity_id) 
        VALUES (?, ?, ?, ?, ?, ?)
    """, notifs)

    conn.commit()
    conn.close()
    print("✅ Database seeded successfully!")

if __name__ == "__main__":
    seed()