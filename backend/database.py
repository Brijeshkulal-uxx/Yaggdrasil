"""
Yaggdrasil SQLite Database Layer
Handles database schema creation, connection management, password hashing,
CRUD operations, and initial data seeding.
"""
import math
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bcrypt

DB_PATH = Path(__file__).resolve().parent / "yaggdrasil.db"

RARE_BLOOD_GROUPS = frozenset({"O-", "A-", "B-", "AB-"})


def get_db_connection() -> sqlite3.Connection:
    """Returns a SQLite connection with row factory enabled."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


# ============================================================================
# Password Hashing & Verification
# ============================================================================
def hash_password(password: str) -> str:
    """Securely hash a password with bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against the stored bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            hashed_password.encode("utf-8")
        )
    except Exception:
        return False


# ============================================================================
# Geolocation Distance (Haversine Formula)
# ============================================================================
def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate the great-circle distance between two points in kilometres."""
    R = 6371.0  # Earth's radius in km
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return round(R * c, 2)


# ============================================================================
# Schema Initialization
# ============================================================================
def init_db() -> None:
    """Initialize database tables and seed sample data if empty."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        phone TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        blood_group TEXT NOT NULL,
        gender TEXT NOT NULL,
        age INTEGER NOT NULL,
        location TEXT NOT NULL,
        latitude REAL,
        longitude REAL,
        is_available INTEGER NOT NULL DEFAULT 1,
        is_rare INTEGER NOT NULL DEFAULT 0,
        points INTEGER NOT NULL DEFAULT 100,
        total_donations INTEGER NOT NULL DEFAULT 0,
        bio TEXT DEFAULT '',
        role TEXT NOT NULL DEFAULT 'donor',
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS blood_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_name TEXT NOT NULL,
        hospital_name TEXT NOT NULL,
        blood_group TEXT NOT NULL,
        units INTEGER NOT NULL DEFAULT 1,
        location TEXT NOT NULL,
        latitude REAL,
        longitude REAL,
        contact_phone TEXT NOT NULL,
        emergency_level TEXT NOT NULL DEFAULT 'Urgent',
        required_date TEXT NOT NULL,
        additional_info TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'Active',
        user_id INTEGER,
        created_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
    );

    CREATE TABLE IF NOT EXISTS donations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        hospital_or_camp TEXT NOT NULL,
        blood_group TEXT NOT NULL,
        units INTEGER NOT NULL DEFAULT 1,
        donation_date TEXT NOT NULL,
        notes TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS blood_banks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        address TEXT NOT NULL,
        city TEXT NOT NULL,
        phone TEXT NOT NULL,
        latitude REAL NOT NULL,
        longitude REAL NOT NULL,
        available_units TEXT DEFAULT '',
        created_at TEXT NOT NULL
    );
    """)
    conn.commit()

    # Check if seed data is needed
    cursor.execute("SELECT COUNT(*) as count FROM users")
    count = cursor.fetchone()["count"]

    if count == 0:
        seed_data(conn)

    conn.close()


def seed_data(conn: sqlite3.Connection) -> None:
    """Pre-populates the database with realistic donors, requests, and blood banks."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    cursor = conn.cursor()

    default_pw_hash = hash_password("Password123!")

    # Sample Donors
    donors_data = [
        ("Brijesh Kulal", "brijesh@yaggdrasil.org", "+919876543210", default_pw_hash, "O-", "Male", 22, "Mangaluru, Karnataka", 12.9141, 74.8560, 1, 1, 550, 4, "Proud O- rare blood donor. Ready to help in emergencies.", "donor", now),
        ("Ananya Sharma", "ananya.sharma@example.com", "+919811223344", default_pw_hash, "A+", "Female", 26, "Bengaluru, Karnataka", 12.9716, 77.5946, 1, 0, 320, 3, "Regular donor at Red Cross. Happy to help patients in need.", "donor", now),
        ("Rahul Verma", "rahul.verma@example.com", "+919822334455", default_pw_hash, "O+", "Male", 29, "Bengaluru, Karnataka", 12.9352, 77.6245, 1, 0, 480, 5, "Universal red-cell donor. Available for weekend requests.", "donor", now),
        ("Priya Nair", "priya.nair@example.com", "+919833445566", default_pw_hash, "B+", "Female", 24, "Udupi, Karnataka", 13.3409, 74.7421, 1, 0, 200, 2, "College volunteer and active platelet donor.", "donor", now),
        ("Vikram Singh", "vikram.singh@example.com", "+919844556677", default_pw_hash, "AB+", "Male", 32, "Mumbai, Maharashtra", 19.0760, 72.8777, 1, 0, 400, 4, "AB+ universal plasma donor.", "donor", now),
        ("Kavita Patel", "kavita.patel@example.com", "+919855667788", default_pw_hash, "AB-", "Female", 28, "Surat, Gujarat", 21.1702, 72.8311, 1, 1, 600, 5, "Rare AB- donor. Reached 5 donations milestone!", "donor", now),
        ("Arjun Reddy", "arjun.reddy@example.com", "+919866778899", default_pw_hash, "B-", "Male", 27, "Hyderabad, Telangana", 17.3850, 78.4867, 1, 1, 500, 4, "B- lifesaver. Ready to donate anytime within 15 km.", "donor", now),
        ("Sneha Kulkarni", "sneha.k@example.com", "+919877889900", default_pw_hash, "A-", "Female", 23, "Pune, Maharashtra", 18.5204, 73.8567, 1, 1, 350, 3, "A- donor, passionate healthcare student.", "donor", now),
    ]

    cursor.executemany("""
    INSERT INTO users (
        name, email, phone, password_hash, blood_group, gender, age,
        location, latitude, longitude, is_available, is_rare, points,
        total_donations, bio, role, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, donors_data)

    # Sample Blood Requests
    requests_data = [
        ("Master Ayaan Khan", "Manipal Hospital, Old Airport Rd", "O-", 2, "Bengaluru, Karnataka", 12.9592, 77.6534, "+919810011223", "Critical", "2026-11-26", "Urgent pediatric surgery scheduled. Immediate O- units required.", "Active", 1, now),
        ("Mrs. Shanti Devi", "KMC Hospital, Mangaluru", "B+", 3, "Mangaluru, Karnataka", 12.8710, 74.8430, "+919820022334", "Urgent", "2026-11-27", "Accident patient admitted to ICU. B+ whole blood or PRBC required.", "Active", 2, now),
        ("Ramesh Hegde", "Adarsha Hospital, Udupi", "A+", 2, "Udupi, Karnataka", 13.3360, 74.7470, "+919830033445", "Critical", "2026-11-25", "Cardiac bypass procedure tomorrow morning.", "Active", 3, now),
        ("Sunita Sen", "Tata Memorial Hospital", "AB-", 1, "Mumbai, Maharashtra", 19.0040, 72.8427, "+919840044556", "Standard", "2026-11-28", "Chemotherapy support therapy for oncological patient.", "Active", 4, now),
        ("Deepak Chawla", "Apollo Health City", "O+", 4, "Hyderabad, Telangana", 17.4156, 78.4116, "+919850055667", "Urgent", "2026-11-27", "Major orthopedic reconstruction surgery.", "Active", 5, now),
    ]

    cursor.executemany("""
    INSERT INTO blood_requests (
        patient_name, hospital_name, blood_group, units, location,
        latitude, longitude, contact_phone, emergency_level, required_date,
        additional_info, status, user_id, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, requests_data)

    # Sample Donations for Brijesh (id 1) and others
    donations_data = [
        (1, "Father Muller Charitable Hospital, Mangaluru", "O-", 1, "2026-08-14", "Independence Day Blood Drive", now),
        (1, "Red Cross Blood Bank, Mangaluru", "O-", 1, "2026-05-10", "Emergency call response", now),
        (1, "KMC Hospital Blood Center", "O-", 1, "2026-01-20", "Voluntary blood donation camp", now),
        (1, "Rotary Blood Bank", "O-", 1, "2025-09-18", "Annual college blood drive", now),
        (2, "Rashtrotthana Blood Center, Bengaluru", "A+", 1, "2026-09-02", "Voluntary donation", now),
        (3, "Lions Blood Bank, Bengaluru", "O+", 1, "2026-07-15", "Routine platelet donation", now),
    ]

    cursor.executemany("""
    INSERT INTO donations (
        user_id, hospital_or_camp, blood_group, units, donation_date, notes, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?)
    """, donations_data)

    # Sample Blood Banks for radar map
    blood_banks_data = [
        ("Red Cross Blood Center - Mangaluru", "Hampankatta, Mangaluru", "Mangaluru", "+91 824 242 4111", 12.8682, 74.8427, "O+: 14, A+: 10, B+: 12, O-: 3, AB+: 5", now),
        ("KMC Hospital Blood Center", "Manipal, Udupi", "Udupi", "+91 820 292 2345", 13.3525, 74.7928, "O+: 20, A+: 15, B+: 18, O-: 4, AB-: 2", now),
        ("Rashtrotthana Blood Center", "Gavipuram Guttahalli, Bengaluru", "Bengaluru", "+91 80 2661 2288", 12.9463, 77.5684, "O+: 35, A+: 25, B+: 30, O-: 6, AB+: 12", now),
        ("Victoria Hospital Blood Bank", "Fort, Bengaluru", "Bengaluru", "+91 80 2670 1150", 12.9629, 77.5750, "O+: 28, A+: 18, B+: 22, O-: 5, AB-: 3", now),
        ("Tata Memorial Hospital Blood Bank", "Parel, Mumbai", "Mumbai", "+91 22 2417 7000", 19.0040, 72.8427, "O+: 40, A+: 30, B+: 35, O-: 8, AB-: 4", now),
        ("NIMS Blood Bank", "Punjagutta, Hyderabad", "Hyderabad", "+91 40 2348 9000", 17.4243, 78.4503, "O+: 24, A+: 16, B+: 20, O-: 4, AB+: 8", now),
        ("AIIMS Blood Bank", "Ansari Nagar, New Delhi", "New Delhi", "+91 11 2658 8500", 28.5672, 77.2100, "O+: 50, A+: 40, B+: 45, O-: 10, AB-: 6", now),
    ]

    cursor.executemany("""
    INSERT INTO blood_banks (
        name, address, city, phone, latitude, longitude, available_units, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, blood_banks_data)

    conn.commit()


# ============================================================================
# User Queries
# ============================================================================
def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve user details by ID."""
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(user) if user else None


def get_user_by_email_or_phone(identifier: str) -> Optional[Dict[str, Any]]:
    """Retrieve user by either email or mobile number."""
    conn = get_db_connection()
    clean = identifier.strip()
    user = conn.execute(
        "SELECT * FROM users WHERE LOWER(email) = LOWER(?) OR phone = ?",
        (clean, clean),
    ).fetchone()
    conn.close()
    return dict(user) if user else None


def create_user(
    name: str,
    email: str,
    phone: str,
    password: str,
    blood_group: str,
    gender: str,
    age: int,
    location: str,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    bio: str = "",
) -> Dict[str, Any]:
    """Register a new user / donor."""
    conn = get_db_connection()
    cursor = conn.cursor()

    is_rare = 1 if blood_group.upper() in RARE_BLOOD_GROUPS else 0
    points = 250 if is_rare else 100
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    pw_hash = hash_password(password)

    cursor.execute("""
    INSERT INTO users (
        name, email, phone, password_hash, blood_group, gender, age,
        location, latitude, longitude, is_available, is_rare, points,
        total_donations, bio, role, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, 0, ?, 'donor', ?)
    """, (
        name.strip(),
        email.strip().lower(),
        phone.strip(),
        pw_hash,
        blood_group.strip().upper(),
        gender.strip(),
        age,
        location.strip(),
        latitude,
        longitude,
        is_rare,
        points,
        bio.strip(),
        now,
    ))
    user_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return get_user_by_id(user_id)


def update_user_profile(
    user_id: int,
    name: str,
    phone: str,
    blood_group: str,
    gender: str,
    age: int,
    location: str,
    bio: str = "",
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
) -> bool:
    """Update profile fields for a user."""
    conn = get_db_connection()
    is_rare = 1 if blood_group.upper() in RARE_BLOOD_GROUPS else 0

    conn.execute("""
    UPDATE users SET
        name = ?,
        phone = ?,
        blood_group = ?,
        gender = ?,
        age = ?,
        location = ?,
        bio = ?,
        latitude = COALESCE(?, latitude),
        longitude = COALESCE(?, longitude),
        is_rare = ?
    WHERE id = ?
    """, (
        name.strip(),
        phone.strip(),
        blood_group.strip().upper(),
        gender.strip(),
        age,
        location.strip(),
        bio.strip(),
        latitude,
        longitude,
        is_rare,
        user_id,
    ))
    conn.commit()
    conn.close()
    return True


def toggle_donor_availability(user_id: int, is_available: bool) -> bool:
    """Toggle a donor's active donation availability."""
    conn = get_db_connection()
    conn.execute(
        "UPDATE users SET is_available = ? WHERE id = ?",
        (1 if is_available else 0, user_id),
    )
    conn.commit()
    conn.close()
    return True


# ============================================================================
# Donor Search & Filters
# ============================================================================
def search_donors(
    blood_group: Optional[str] = None,
    location_query: Optional[str] = None,
    user_lat: Optional[float] = None,
    user_lng: Optional[float] = None,
    radius_km: Optional[float] = None,
    only_available: bool = False,
) -> List[Dict[str, Any]]:
    """
    Search registered donors by blood group, location query, and/or GPS distance.
    Returns sorted donors list.
    """
    conn = get_db_connection()
    query = "SELECT * FROM users WHERE 1=1"
    params: List[Any] = []

    if blood_group and blood_group.strip() and blood_group.upper() != "ALL":
        query += " AND UPPER(blood_group) = ?"
        params.append(blood_group.strip().upper())

    if location_query and location_query.strip():
        query += " AND LOWER(location) LIKE ?"
        params.append(f"%{location_query.strip().lower()}%")

    if only_available:
        query += " AND is_available = 1"

    query += " ORDER BY is_available DESC, total_donations DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()

    donors = [dict(r) for r in rows]

    # Calculate distance if user lat/lng is available
    if user_lat is not None and user_lng is not None:
        for d in donors:
            if d.get("latitude") is not None and d.get("longitude") is not None:
                d["distance_km"] = haversine_km(
                    user_lat, user_lng, d["latitude"], d["longitude"]
                )
            else:
                d["distance_km"] = None

        # Filter by radius if requested
        if radius_km is not None and radius_km > 0:
            donors = [
                d for d in donors
                if d.get("distance_km") is not None and d["distance_km"] <= radius_km
            ]

        # Sort nearest first
        donors.sort(key=lambda x: (x["distance_km"] if x["distance_km"] is not None else 999999))

    return donors


# ============================================================================
# Blood Requests Queries
# ============================================================================
def create_blood_request(
    patient_name: str,
    hospital_name: str,
    blood_group: str,
    units: int,
    location: str,
    contact_phone: str,
    emergency_level: str = "Urgent",
    required_date: str = "",
    additional_info: str = "",
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
    user_id: Optional[int] = None,
) -> int:
    """Create a new emergency blood request."""
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute("""
    INSERT INTO blood_requests (
        patient_name, hospital_name, blood_group, units, location,
        latitude, longitude, contact_phone, emergency_level, required_date,
        additional_info, status, user_id, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Active', ?, ?)
    """, (
        patient_name.strip(),
        hospital_name.strip(),
        blood_group.strip().upper(),
        units,
        location.strip(),
        latitude,
        longitude,
        contact_phone.strip(),
        emergency_level.strip(),
        required_date.strip() or now[:10],
        additional_info.strip(),
        user_id,
        now,
    ))
    req_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return req_id


def get_active_blood_requests(limit: int = 20) -> List[Dict[str, Any]]:
    """Retrieve active blood requests ordered by urgency and recency."""
    conn = get_db_connection()
    rows = conn.execute("""
    SELECT * FROM blood_requests
    WHERE status = 'Active'
    ORDER BY
        CASE emergency_level
            WHEN 'Critical' THEN 1
            WHEN 'Urgent' THEN 2
            ELSE 3
        END,
        created_at DESC
    LIMIT ?
    """, (limit,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_requests_for_blood_group(blood_group: str, limit: int = 5) -> List[Dict[str, Any]]:
    """Get active requests that can accept this blood group or match directly."""
    conn = get_db_connection()
    rows = conn.execute("""
    SELECT * FROM blood_requests
    WHERE status = 'Active' AND (
        UPPER(blood_group) = ? OR
        (? = 'O-' AND blood_group IS NOT NULL) OR
        (? = 'O+' AND UPPER(blood_group) IN ('O+', 'A+', 'B+', 'AB+'))
    )
    ORDER BY created_at DESC
    LIMIT ?
    """, (blood_group.upper(), blood_group.upper(), blood_group.upper(), limit)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ============================================================================
# Donation Records Queries
# ============================================================================
def get_user_donations(user_id: int) -> List[Dict[str, Any]]:
    """Get all donation records for a specific donor."""
    conn = get_db_connection()
    rows = conn.execute("""
    SELECT * FROM donations
    WHERE user_id = ?
    ORDER BY donation_date DESC
    """, (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def record_donation(
    user_id: int,
    hospital_or_camp: str,
    blood_group: str,
    units: int = 1,
    donation_date: str = "",
    notes: str = "",
) -> int:
    """Record a donation and update user points and total donations."""
    conn = get_db_connection()
    cursor = conn.cursor()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    date_str = donation_date.strip() or now[:10]

    cursor.execute("""
    INSERT INTO donations (
        user_id, hospital_or_camp, blood_group, units, donation_date, notes, created_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        user_id,
        hospital_or_camp.strip(),
        blood_group.strip().upper(),
        units,
        date_str,
        notes.strip(),
        now,
    ))
    don_id = cursor.lastrowid

    # Award points: standard 100 points, rare blood group 500 points
    is_rare = blood_group.strip().upper() in RARE_BLOOD_GROUPS
    earned_points = 500 if is_rare else 100

    cursor.execute("""
    UPDATE users SET
        total_donations = total_donations + 1,
        points = points + ?
    WHERE id = ?
    """, (earned_points, user_id))

    conn.commit()
    conn.close()
    return don_id


# ============================================================================
# Blood Banks Queries
# ============================================================================
def get_all_blood_banks() -> List[Dict[str, Any]]:
    """Retrieve all blood banks with coordinates."""
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM blood_banks ORDER BY city, name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ============================================================================
# Global Platform Statistics
# ============================================================================
def get_platform_statistics() -> Dict[str, int]:
    """Retrieve site-wide statistics for display on the home page."""
    conn = get_db_connection()
    cursor = conn.cursor()

    total_donors = cursor.execute("SELECT COUNT(*) as c FROM users").fetchone()["c"]
    available_donors = cursor.execute("SELECT COUNT(*) as c FROM users WHERE is_available = 1").fetchone()["c"]
    total_donations = cursor.execute("SELECT COALESCE(SUM(units), 0) as s FROM donations").fetchone()["s"]
    active_requests = cursor.execute("SELECT COUNT(*) as c FROM blood_requests WHERE status = 'Active'").fetchone()["c"]
    blood_banks_count = cursor.execute("SELECT COUNT(*) as c FROM blood_banks").fetchone()["c"]

    conn.close()

    # Estimate lives saved (typically 1 unit of blood can save up to 3 lives)
    lives_saved = max(total_donations * 3, 12)

    return {
        "total_donors": total_donors,
        "available_donors": available_donors,
        "total_donations": total_donations,
        "lives_saved": lives_saved,
        "active_requests": active_requests,
        "blood_banks_count": blood_banks_count,
    }
