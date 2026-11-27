"""
Unit and integration test script for Yaggdrasil FastAPI Application
Verifies all 6 pages, authentication, database operations, and map endpoints.
"""
import sys
from pathlib import Path

# Add backend directory to path
backend_dir = Path(r"C:\login page\backend")
sys.path.insert(0, str(backend_dir))

from fastapi.testclient import TestClient
from main import app
import database

client = TestClient(app)

print("\n--- 1. Testing Health and Database Initialization ---")
res = client.get("/health")
print("Health Check:", res.status_code, res.json())
assert res.status_code == 200

print("\n--- 2. Testing Page 2: Home Page (/) ---")
res = client.get("/")
print("Home Page:", res.status_code)
assert res.status_code == 200
assert "Every Drop Counts" in res.text
assert "Yaggdrasil" in res.text
assert "Registered Donors" in res.text

print("\n--- 3. Testing Completed Login Page (/login) ---")
res = client.get("/login")
print("Login Page:", res.status_code)
assert res.status_code == 200

print("\n--- 4. Testing Page 1: Registration Page (/register) ---")
res = client.get("/register")
print("Registration GET:", res.status_code)
assert res.status_code == 200
assert "Register as a Blood Donor" in res.text

# Test Registration Form Submission
import time
test_email = f"donor_{int(time.time())}@test.com"
test_phone = f"+91{int(time.time())}"[:13]
reg_data = {
    "name": "Karthik Shenoy",
    "email": test_email,
    "phone": test_phone,
    "password": "Password123!",
    "confirm_password": "Password123!",
    "blood_group": "O-",
    "gender": "Male",
    "age": 25,
    "location": "Udupi, Karnataka",
    "latitude": 13.3409,
    "longitude": 74.7421,
}
res = client.post("/register", data=reg_data, follow_redirects=False)
print("Registration POST:", res.status_code, res.headers.get("location"))
assert res.status_code == 303
assert res.headers["location"] == "/dashboard"

print("\n--- 5. Testing REST Login Endpoint (/api/auth/login) ---")
login_payload = {
    "identifier": "brijesh@yaggdrasil.org",
    "password": "Password123!",
    "remember": True,
}
res = client.post("/api/auth/login", json=login_payload)
print("REST Login:", res.status_code, res.json())
assert res.status_code == 200
assert res.json()["redirectTo"] == "/dashboard"

print("\n--- 6. Testing Page 3: Donor Dashboard (Protected) ---")
# Authenticated session request
dash_res = client.get("/dashboard")
print("Donor Dashboard (Auth):", dash_res.status_code)
assert dash_res.status_code == 200
assert "Welcome back" in dash_res.text
assert "Brijesh Kulal" in dash_res.text or "Karthik Shenoy" in dash_res.text
assert "DONOR AVAILABILITY STATUS" in dash_res.text

# Unauthenticated request (with a fresh client without cookies)
unauth_client = TestClient(app)
unauth_res = unauth_client.get("/dashboard", follow_redirects=False)
print("Donor Dashboard (Unauth Redirect):", unauth_res.status_code, unauth_res.headers.get("location"))
assert unauth_res.status_code == 303
assert "/login" in unauth_res.headers["location"]

print("\n--- 7. Testing Donor Availability Toggle (/api/donor/availability) ---")
avail_res = client.post("/api/donor/availability")
print("Toggle Availability:", avail_res.status_code, avail_res.json())
assert avail_res.status_code == 200
assert "is_available" in avail_res.json()

print("\n--- 8. Testing Page 4: Search Blood Donors (/donors) ---")
# All donors
res = client.get("/donors")
print("Search Donors (All):", res.status_code)
assert res.status_code == 200
assert "Interactive Donor Radar Map" in res.text

# Filter by blood group
res = client.get("/donors?group=O-")
print("Search Donors (O- Filter):", res.status_code)
assert res.status_code == 200
assert "O-" in res.text

# GPS Distance search
res = client.get("/donors?lat=12.9716&lng=77.5946")
print("Search Donors (GPS coordinates Bengaluru):", res.status_code)
assert res.status_code == 200
assert "km away from you" in res.text

print("\n--- 9. Testing Page 5: Blood Request Page (/request-blood) ---")
res = client.get("/request-blood")
print("Blood Request GET:", res.status_code)
assert res.status_code == 200
assert "Submit an Emergency Blood Request" in res.text

# Submit blood request
req_data = {
    "patient_name": "Deepa Rao",
    "hospital_name": "AJ Hospital, Mangaluru",
    "blood_group": "A-",
    "units": 2,
    "location": "Mangaluru, Karnataka",
    "contact_phone": "+919988776655",
    "emergency_level": "Critical",
    "required_date": "2026-11-28",
    "additional_info": "Immediate requirement for emergency surgery.",
}
res = client.post("/request-blood", data=req_data, follow_redirects=True)
print("Blood Request POST:", res.status_code)
assert res.status_code == 200
assert "Emergency blood request posted successfully" in res.text

print("\n--- 10. Testing Page 6: User Profile Page (/profile) ---")
prof_res = client.get("/profile")
print("Profile GET:", prof_res.status_code)
assert prof_res.status_code == 200
assert "User Profile & Settings" in prof_res.text

# Profile update
update_data = {
    "name": "Brijesh Kulal (Verified)",
    "phone": "+919876543210",
    "blood_group": "O-",
    "gender": "Male",
    "age": 23,
    "location": "Mangaluru City, Karnataka",
    "bio": "Certified O- Rare Lifesaver.",
    "is_available": 1,
}
prof_post_res = client.post("/profile", data=update_data)
print("Profile POST:", prof_post_res.status_code)
assert prof_post_res.status_code == 200
assert "Your profile information has been successfully updated!" in prof_post_res.text

print("\n--- 11. Testing Completed GPS Location & Radar Map Page (/map) ---")
map_res = client.get("/map")
print("Map Page (/map):", map_res.status_code)
assert map_res.status_code == 200
assert "Regional Blood Banks &amp; Emergency Radar" in map_res.text or "Radar" in map_res.text

print("\n--- 12. Testing Blood Banks API (/blood-banks) ---")
banks_res = client.get("/blood-banks")
print("Blood Banks API:", banks_res.status_code, f"{len(banks_res.json())} banks loaded")
assert banks_res.status_code == 200
assert len(banks_res.json()) > 0

print("\n--- 13. Testing Donation Recording (/donations/record) ---")
don_data = {
    "hospital_or_camp": "Father Muller Blood Center",
    "donation_date": "2026-11-20",
    "units": 1,
    "notes": "Emergency platelet donation",
}
don_res = client.post("/donations/record", data=don_data, follow_redirects=False)
print("Donation Record POST:", don_res.status_code, don_res.headers.get("location"))
assert don_res.status_code == 303

print("\n--- 14. Testing Logout (/logout) ---")
logout_res = client.get("/logout", follow_redirects=False)
print("Logout:", logout_res.status_code, logout_res.headers.get("location"))
assert logout_res.status_code == 303
assert "/login" in logout_res.headers["location"]

print("\n========================================================")
print("🎉 ALL 14 TEST SUITES PASSED FLAWLESSLY!")
print("========================================================")
