from datetime import date, timedelta
import os
import sqlite3

# The sample walks belong to this account once it exists (the demo's host, Aryan).
DEFAULT_HOST_EMAIL = "aryan.kollurishetty@wipro.com"
# Demo admin account (override with PHOTOWALK_ADMIN_EMAIL / PHOTOWALK_ADMIN_PASSWORD).
DEFAULT_ADMIN_EMAIL = "admin@gmail.com"
DEFAULT_ADMIN_PASSWORD = "admin1234"


def ensure_admin(conn: sqlite3.Connection) -> None:
    """The admin account exists and is the only one with the admin role."""
    from security import hash_password  # imported here: security imports the database package

    email = os.getenv("PHOTOWALK_ADMIN_EMAIL", DEFAULT_ADMIN_EMAIL).strip().lower()
    if not email:
        return
    row = conn.execute("SELECT id, role FROM users WHERE lower(email) = ?", (email,)).fetchone()
    if row is None:
        password = os.getenv("PHOTOWALK_ADMIN_PASSWORD", DEFAULT_ADMIN_PASSWORD)
        conn.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES ('Admin', ?, ?, 'admin')",
            (email, hash_password(password)),
        )
    elif row[1] != "admin":
        conn.execute("UPDATE users SET role = 'admin' WHERE id = ?", (row[0],))

STYLES = [
    ("Street", "Candid life, light and people in public spaces."),
    ("Nature", "Gardens, lakes, birds and quiet natural scenes."),
    ("Portrait", "People, expression and natural-light portraits."),
    ("Architecture", "Lines, structure and heritage buildings."),
    ("Travel", "Places, culture and storytelling on the move."),
    ("Night", "Long exposure, city lights and low-light technique."),
    ("Wildlife", "Birds and animals in their habitat."),
    ("Landscape", "Wide scenes, sunrise and sunset light."),
]

# (title, city, location, lat, lng, style, level, capacity, fee, start, end, day_offset, organizer, equipment)
EVENTS = [
    ("Street Photography", "Bangalore", "12th Main Metro, Indiranagar", 12.9784, 77.6408, "Street", "Beginner", 12, 0, "17:30", "20:00", 6, "Asha R.", "Any camera or phone; comfortable shoes"),
    ("Morning Markets", "Bangalore", "KR Market main gate", 12.9640, 77.5760, "Travel", "Beginner", 14, 299, "07:00", "09:00", 7, "Ravi K.", "Prime lens helps; small bag"),
    ("Portraits in the Park", "Bangalore", "Cubbon Park bandstand", 12.9763, 77.5929, "Portrait", "Beginner", 10, 199, "09:00", "11:00", 10, "Sana M.", "Any camera; 50mm lens if available"),
    ("Lalbagh Lotus Hour", "Bangalore", "Lalbagh West Gate", 12.9507, 77.5848, "Nature", "Intermediate", 8, 0, "06:30", "09:00", 13, "Divya P.", "Macro or telephoto lens"),
    ("Vidhana Soudha Lines", "Bangalore", "Cubbon Road, Vidhana Soudha", 12.9795, 77.5907, "Architecture", "Advanced", 6, 499, "16:00", "18:30", 18, "Kiran B.", "Wide-angle lens; tripod"),
    ("Fort at Golden Hour", "Hyderabad", "Golconda Fort ticket counter", 17.3833, 78.4011, "Architecture", "Intermediate", 10, 499, "16:30", "19:30", 9, "Meera S.", "Wide-angle lens; entry ticket"),
    ("Charminar Evenings", "Hyderabad", "Charminar south side", 17.3616, 78.4747, "Street", "Intermediate", 12, 299, "17:00", "19:30", 12, "Faisal A.", "Compact camera; secure bag"),
    ("Hussain Sagar Sunrise", "Hyderabad", "Necklace Road viewpoint", 17.4239, 78.4738, "Landscape", "Beginner", 15, 0, "05:45", "08:00", 15, "Anita G.", "Any camera; tripod optional"),
    ("Birds of Durgam Cheruvu", "Hyderabad", "Durgam Cheruvu entrance", 17.4333, 78.3917, "Wildlife", "Intermediate", 8, 349, "06:00", "08:30", 20, "Harsha V.", "Telephoto lens"),
    ("Temple Light Study", "Chennai", "Kapaleeshwarar Temple east gate", 13.0339, 80.2697, "Architecture", "Beginner", 16, 0, "06:00", "08:00", 8, "Lakshmi V.", "Any camera; modest clothing"),
    ("Marina Beach Frames", "Chennai", "Marina lighthouse", 13.0418, 80.2810, "Street", "Beginner", 14, 149, "05:30", "07:30", 11, "Arun T.", "Any camera or phone"),
    ("Besant Nagar Blue Hour", "Chennai", "Elliot's Beach entrance", 13.0006, 80.2707, "Night", "Intermediate", 10, 399, "18:00", "20:30", 16, "Keerthi S.", "Tripod; manual-mode camera"),
    ("Pulicat Flamingo Trip", "Chennai", "Pulicat Lake boat jetty", 13.4167, 80.3167, "Wildlife", "Advanced", 6, 899, "06:00", "11:00", 24, "Mohan R.", "Long telephoto lens; binoculars"),
    ("Marine Drive After Dark", "Mumbai", "Marine Drive, Charni Road", 18.9440, 72.8231, "Night", "Intermediate", 12, 399, "19:30", "22:00", 7, "Priya N.", "Tripod; light jacket"),
    ("Colaba Causeway Candids", "Mumbai", "Colaba Causeway, Regal Cinema", 18.9220, 72.8327, "Street", "Beginner", 14, 249, "10:00", "12:30", 10, "Zoya K.", "Compact camera or phone"),
    ("Dhobi Ghat Stories", "Mumbai", "Mahalaxmi Station bridge", 18.9822, 72.8226, "Travel", "Intermediate", 8, 349, "07:30", "10:00", 14, "Rahul D.", "Zoom lens; sun hat"),
    ("Bandra Street Art", "Mumbai", "Chapel Road, Bandra West", 19.0596, 72.8295, "Street", "Beginner", 12, 0, "16:00", "18:30", 19, "Neha J.", "Any camera or phone"),
    ("Old Delhi Lanes", "Delhi", "Chandni Chowk Metro Gate 2", 28.6562, 77.2300, "Street", "Advanced", 8, 699, "08:00", "11:00", 9, "Imran Q.", "Compact camera; secure bag"),
    ("Humayun's Tomb at Dawn", "Delhi", "Humayun's Tomb entrance", 28.5933, 77.2507, "Architecture", "Intermediate", 10, 449, "06:00", "08:30", 13, "Tara B.", "Wide-angle lens; entry ticket"),
    ("Lodhi Garden Portraits", "Delhi", "Lodhi Garden Gate 1", 28.5931, 77.2197, "Portrait", "Beginner", 10, 0, "08:00", "10:00", 17, "Ishaan M.", "Any camera; 50mm lens"),
    ("India Gate Night Lights", "Delhi", "Kartavya Path, India Gate", 28.6129, 77.2295, "Night", "Intermediate", 12, 349, "19:00", "21:30", 21, "Pooja L.", "Tripod; remote shutter"),
    ("Monsoon Lakes", "Pune", "Pashan Lake entrance", 18.5340, 73.7916, "Nature", "Intermediate", 10, 0, "06:15", "08:45", 12, "Nikhil D.", "Telephoto lens; rain cover"),
    ("Shaniwar Wada Heritage Walk", "Pune", "Shaniwar Wada main gate", 18.5195, 73.8553, "Architecture", "Beginner", 14, 199, "16:30", "18:30", 15, "Smita C.", "Any camera"),
    ("Sinhagad Sunrise Trek", "Pune", "Sinhagad base parking", 18.3663, 73.7559, "Landscape", "Advanced", 8, 599, "05:00", "09:30", 22, "Varun P.", "Wide lens; sturdy shoes; headlamp"),
]


def assign_default_host(conn: sqlite3.Connection) -> None:
    """Walks without a host account (the seeded sample walks) are hosted by the default host's account,
    who also gets a small synthetic history of past walks so the host stats have something to show."""
    email = os.getenv("PHOTOWALK_DEFAULT_HOST_EMAIL", DEFAULT_HOST_EMAIL).strip()
    if not email:
        return
    host = conn.execute("SELECT id, name FROM users WHERE lower(email) = lower(?)", (email,)).fetchone()
    if host is None:
        return
    conn.execute("UPDATE events SET organizer_id = ?, organizer_name = ? WHERE organizer_id IS NULL", (host[0], host[1]))
    if not conn.execute("SELECT 1 FROM users WHERE email LIKE ? LIMIT 1", (f"%{SAMPLE_DOMAIN}",)).fetchone():
        seed_host_history(conn, host[0], host[1])


SAMPLE_DOMAIN = "@sample.photowalk"
SAMPLE_PEOPLE = ["Meera S.", "Kiran B.", "Zoya K.", "Ravi K.", "Asha R.", "Nikhil D.", "Pooja L.",
                 "Imran Q.", "Tara B.", "Varun P.", "Sana M.", "Harsha V.", "Divya P.", "Arun T."]
# (title, city, location, style, level, capacity, fee, start, end, days_ago, confirmed attendees)
HOSTED_HISTORY = [
    ("Old City Dawn Walk", "Hyderabad", "Charminar east gate", "Street", "Beginner", 10, 0, "06:00", "08:30", 12, 9),
    ("Hussain Sagar Sunset Frames", "Hyderabad", "Lumbini Park entrance", "Landscape", "Beginner", 8, 199, "17:00", "19:00", 26, 7),
    ("Golconda Fort Lines and Light", "Hyderabad", "Golconda Fort main gate", "Architecture", "Intermediate", 12, 299, "07:00", "10:00", 41, 10),
    ("Necklace Road Night Lights", "Hyderabad", "Necklace Road railway station", "Night", "Intermediate", 10, 0, "19:00", "21:30", 55, 6),
    ("KBR Park Birding Morning", "Hyderabad", "KBR Park main gate", "Wildlife", "Beginner", 6, 149, "06:30", "09:00", 70, 6),
]
# (title, city, location, style, level, capacity, fee, start, end, days_ago, other attendees, host index in SAMPLE_PEOPLE)
JOINED_HISTORY = [
    ("Lodhi Garden Portrait Hour", "Delhi", "Lodhi Garden gate 1", "Portrait", "Beginner", 10, 0, "16:30", "18:30", 18, 5, 0),
    ("Kala Ghoda Street Stories", "Mumbai", "Kala Ghoda fountain", "Street", "Intermediate", 12, 249, "08:00", "10:30", 33, 8, 1),
    ("Cubbon Park Green Walk", "Bangalore", "Cubbon Park bandstand", "Nature", "Beginner", 8, 0, "07:00", "09:00", 48, 4, 2),
]


def seed_host_history(conn: sqlite3.Connection, host_id: int, host_name: str) -> None:
    """Synthetic past walks: some the host ran (with attendees) and some the host joined. Sample accounts cannot log in."""
    people = []
    for i, name in enumerate(SAMPLE_PEOPLE):
        cur = conn.execute("INSERT INTO users (name, email, password_hash) VALUES (?, ?, '!')", (name, f"sample{i + 1}{SAMPLE_DOMAIN}"))
        people.append(cur.lastrowid)
    today = date.today()

    def add_walk(organizer_id, organizer_name, title, city, loc, style, level, cap, fee, start, end, days_ago, attendees):
        when = today - timedelta(days=days_ago)
        event_id = conn.execute(
            """
            INSERT INTO events (organizer_id, organizer_name, title, description, city, exact_location, event_date, start_time,
                end_time, photography_style, experience_level, max_participants, registration_fee, equipment_recommendations,
                event_status, is_synthetic)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'published', 1)
            """,
            (organizer_id, organizer_name, title, f"{style} photography walk in {city}. Sample past walk for demonstration.",
             city, loc, when.isoformat(), start, end, style, level, cap, fee, "Any camera; water; comfortable shoes"),
        ).lastrowid
        conn.executemany(
            """INSERT INTO registrations (event_id, user_id, booking_status, payment_status, amount, registered_at)
               VALUES (?, ?, 'confirmed', ?, ?, ?)""",
            [(event_id, uid, "demo_paid" if fee else "not_required", fee, f"{when - timedelta(days=5)} 10:00:00") for uid in attendees],
        )

    for n, (title, city, loc, style, level, cap, fee, start, end, days_ago, count) in enumerate(HOSTED_HISTORY):
        attendees = [people[(n * 3 + k) % len(people)] for k in range(count)]
        add_walk(host_id, host_name, title, city, loc, style, level, cap, fee, start, end, days_ago, attendees)
    for title, city, loc, style, level, cap, fee, start, end, days_ago, count, host_index in JOINED_HISTORY:
        others = [p for p in people if p != people[host_index]][:count]
        add_walk(people[host_index], SAMPLE_PEOPLE[host_index], title, city, loc, style, level, cap, fee, start, end, days_ago,
                 [host_id, *others])


def seed_if_empty(conn: sqlite3.Connection) -> None:
    if conn.execute("SELECT 1 FROM events LIMIT 1").fetchone():
        return
    conn.executemany("INSERT OR IGNORE INTO photography_styles (style_name, description) VALUES (?, ?)", STYLES)
    today = date.today()
    for (title, city, loc, lat, lng, style, level, cap, fee, start, end, offset, organizer, gear) in EVENTS:
        conn.execute(
            """
            INSERT INTO events (organizer_name, title, description, city, exact_location, latitude, longitude,
                event_date, start_time, end_time, photography_style, experience_level, max_participants,
                registration_fee, equipment_recommendations, event_status, is_synthetic)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'published', 1)
            """,
            (
                organizer, title,
                f"{style} photography walk in {city} for {level.lower()} photographers. Sample event for demonstration.",
                city, loc, lat, lng, (today + timedelta(days=offset)).isoformat(), start, end,
                style, level, cap, fee, gear,
            ),
        )
