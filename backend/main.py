"""
Yaggdrasil FastAPI Application
Full-Stack Blood Donation Website with Jinja2 Templates,
SQLite Database Integration, Session Authentication, and GPS Radar Maps.
"""
import os
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, Form, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

# Import our SQLite database layer
import database

# Paths
BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
TEMPLATES_DIR = ROOT_DIR / "templates"
STATIC_DIR = ROOT_DIR / "static"
LOGIN_DIR = ROOT_DIR / "login"

# Initialize FastAPI application
app = FastAPI(
    title="Yaggdrasil",
    description="Community Blood Donor Registry and Emergency Request System",
    version="1.0.0",
)

# Open CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Session Middleware for cookie-based authentication
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SECRET_KEY", "yaggdrasil-blood-donation-secure-session-key-2026"),
    session_cookie="yaggdrasil_session",
    max_age=86400 * 7,  # 7 days
    same_site="lax",
    https_only=False,
)

# Mount static files and assets
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

if (LOGIN_DIR / "css").exists():
    app.mount("/login/css", StaticFiles(directory=str(LOGIN_DIR / "css")), name="login-css")
    app.mount("/css", StaticFiles(directory=str(LOGIN_DIR / "css")), name="root-login-css")

if (LOGIN_DIR / "js").exists():
    app.mount("/login/js", StaticFiles(directory=str(LOGIN_DIR / "js")), name="login-js")
    app.mount("/js", StaticFiles(directory=str(LOGIN_DIR / "js")), name="root-login-js")


@app.get("/styles.css", include_in_schema=False)
@app.get("/style.css", include_in_schema=False)
def get_root_styles():
    style_file = ROOT_DIR / "styles.css" if (ROOT_DIR / "styles.css").exists() else ROOT_DIR / "style.css"
    return FileResponse(str(style_file))


@app.get("/ygg_logo.jpg", include_in_schema=False)
def get_root_logo():
    logo_file = ROOT_DIR / "ygg_logo.jpg"
    if logo_file.exists():
        return FileResponse(str(logo_file))
    raise HTTPException(status_code=404)

# Jinja2 Templates
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


# Ensure database tables and initial seed data are initialized
@app.on_event("startup")
def on_startup():
    database.init_db()


# ============================================================================
# Auth Helpers & Dependencies
# ============================================================================
def get_current_user(request: Request) -> Optional[dict]:
    """Retrieve logged-in user from session if present."""
    user_id = request.session.get("user_id")
    if user_id:
        return database.get_user_by_id(user_id)
    return None


def require_auth(request: Request) -> dict:
    """Dependency that requires user authentication; redirects or raises 401."""
    user = get_current_user(request)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    return user


# ============================================================================
# Page Routes (HTML Templates)
# ============================================================================

# --- Page 2: Home Page ---
@app.get("/", response_class=HTMLResponse, tags=["Pages"])
def home_page(request: Request):
    user = get_current_user(request)
    stats = database.get_platform_statistics()
    urgent_requests = database.get_active_blood_requests(limit=6)

    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={
            "current_user": user,
            "active_page": "home",
            "stats": stats,
            "urgent_requests": urgent_requests,
        },
    )


# --- Completed GPS Location & Radar Map Page ---
@app.get("/map", response_class=FileResponse, tags=["Pages"])
@app.get("/radar", response_class=FileResponse, tags=["Pages"])
def map_page(request: Request):
    """Serves the user's completed GPS Location and Map Page (index.html)."""
    index_file = ROOT_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    raise HTTPException(status_code=404, detail="Map file not found")


# --- Completed Login Page ---
@app.get("/login", response_class=FileResponse, tags=["Auth"])
def login_page(request: Request):
    """
    Serves the user's completed login page.
    If already logged in, redirect to donor dashboard.
    """
    user = get_current_user(request)
    if user:
        return RedirectResponse(url="/dashboard", status_code=303)

    login_file = LOGIN_DIR / "index.html"
    if login_file.exists():
        return FileResponse(str(login_file))
    return templates.TemplateResponse(request=request, name="login.html", context={"current_user": None})


# --- Page 1: Registration Page ---
@app.get("/register", response_class=HTMLResponse, tags=["Auth"])
def register_page(request: Request):
    user = get_current_user(request)
    if user:
        return RedirectResponse(url="/dashboard", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={"current_user": None, "active_page": "register"},
    )


@app.post("/register", response_class=HTMLResponse, tags=["Auth"])
def handle_register_form(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...),
    blood_group: str = Form(...),
    gender: str = Form(...),
    age: int = Form(...),
    location: str = Form(...),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
):
    form_data = {
        "name": name,
        "email": email,
        "phone": phone,
        "blood_group": blood_group,
        "gender": gender,
        "age": age,
        "location": location,
        "latitude": latitude,
        "longitude": longitude,
    }

    # Validation
    if password != confirm_password:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "current_user": None,
                "error": "Passwords do not match.",
                "form_data": form_data,
            },
            status_code=400,
        )

    if age < 18:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "current_user": None,
                "error": "Donors must be at least 18 years old.",
                "form_data": form_data,
            },
            status_code=400,
        )

    # Check for existing email or phone
    existing = database.get_user_by_email_or_phone(email) or database.get_user_by_email_or_phone(phone)
    if existing:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "current_user": None,
                "error": "An account with this email or phone number already exists.",
                "form_data": form_data,
            },
            status_code=400,
        )

    # Create user in database
    new_user = database.create_user(
        name=name,
        email=email,
        phone=phone,
        password=password,
        blood_group=blood_group,
        gender=gender,
        age=age,
        location=location,
        latitude=latitude,
        longitude=longitude,
    )

    # Log in immediately
    request.session["user_id"] = new_user["id"]
    return RedirectResponse(url="/dashboard", status_code=303)


# --- Page 3: Donor Dashboard (Protected) ---
@app.get("/dashboard", response_class=HTMLResponse, tags=["Pages"])
def donor_dashboard(request: Request):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login?next=/dashboard", status_code=303)

    donations = database.get_user_donations(user["id"])
    matching_requests = database.get_requests_for_blood_group(user["blood_group"], limit=4)

    return templates.TemplateResponse(
        request=request,
        name="donor-dashboard.html",
        context={
            "current_user": user,
            "active_page": "dashboard",
            "donations": donations,
            "matching_requests": matching_requests,
        },
    )


# --- Page 4: Search Blood Donors Page ---
@app.get("/donors", response_class=HTMLResponse, tags=["Pages"])
def search_donors_page(
    request: Request,
    group: Optional[str] = Query(None),
    loc: Optional[str] = Query(None),
    lat: Optional[float] = Query(None),
    lng: Optional[float] = Query(None),
    radius: Optional[float] = Query(None),
):
    user = get_current_user(request)

    donors = database.search_donors(
        blood_group=group if group != "All" else None,
        location_query=loc,
        user_lat=lat,
        user_lng=lng,
        radius_km=radius,
    )

    return templates.TemplateResponse(
        request=request,
        name="search-donors.html",
        context={
            "current_user": user,
            "active_page": "donors",
            "donors": donors,
            "selected_group": group or "All",
            "location_query": loc or "",
            "user_lat": lat,
            "user_lng": lng,
        },
    )


# --- Page 5: Blood Request Page ---
@app.get("/request-blood", response_class=HTMLResponse, tags=["Pages"])
def blood_request_page(request: Request):
    user = get_current_user(request)
    requests = database.get_active_blood_requests(limit=15)

    return templates.TemplateResponse(
        request=request,
        name="blood-request.html",
        context={
            "current_user": user,
            "active_page": "request",
            "requests": requests,
        },
    )


@app.post("/request-blood", response_class=HTMLResponse, tags=["Pages"])
def handle_blood_request_form(
    request: Request,
    patient_name: str = Form(...),
    hospital_name: str = Form(...),
    blood_group: str = Form(...),
    units: int = Form(1),
    location: str = Form(...),
    contact_phone: str = Form(...),
    emergency_level: str = Form("Urgent"),
    required_date: str = Form(...),
    additional_info: str = Form(""),
):
    user = get_current_user(request)

    database.create_blood_request(
        patient_name=patient_name,
        hospital_name=hospital_name,
        blood_group=blood_group,
        units=units,
        location=location,
        contact_phone=contact_phone,
        emergency_level=emergency_level,
        required_date=required_date,
        additional_info=additional_info,
        user_id=user["id"] if user else None,
    )

    requests = database.get_active_blood_requests(limit=15)
    return templates.TemplateResponse(
        request=request,
        name="blood-request.html",
        context={
            "current_user": user,
            "active_page": "request",
            "requests": requests,
            "flash_message": "Emergency blood request posted successfully. Nearby donors have been notified!",
            "flash_type": "success",
        },
    )


# --- Page 6: User Profile Page (Protected) ---
@app.get("/profile", response_class=HTMLResponse, tags=["Pages"])
def user_profile_page(request: Request):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login?next=/profile", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="profile.html",
        context={
            "current_user": user,
            "active_page": "profile",
        },
    )


@app.post("/profile", response_class=HTMLResponse, tags=["Pages"])
def handle_profile_update(
    request: Request,
    name: str = Form(...),
    phone: str = Form(...),
    blood_group: str = Form(...),
    gender: str = Form(...),
    age: int = Form(...),
    location: str = Form(...),
    bio: str = Form(""),
    is_available: Optional[int] = Form(0),
    latitude: Optional[float] = Form(None),
    longitude: Optional[float] = Form(None),
):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    database.update_user_profile(
        user_id=user["id"],
        name=name,
        phone=phone,
        blood_group=blood_group,
        gender=gender,
        age=age,
        location=location,
        bio=bio,
        latitude=latitude,
        longitude=longitude,
    )
    database.toggle_donor_availability(user["id"], bool(is_available))

    updated_user = database.get_user_by_id(user["id"])
    return templates.TemplateResponse(
        request=request,
        name="profile.html",
        context={
            "current_user": updated_user,
            "active_page": "profile",
            "success": "Your profile information has been successfully updated!",
        },
    )


# --- Log a Donation (Donor Action) ---
@app.post("/donations/record", tags=["Donations"])
def handle_record_donation(
    request: Request,
    hospital_or_camp: str = Form(...),
    donation_date: str = Form(...),
    units: int = Form(1),
    notes: str = Form(""),
):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=303)

    database.record_donation(
        user_id=user["id"],
        hospital_or_camp=hospital_or_camp,
        blood_group=user["blood_group"],
        units=units,
        donation_date=donation_date,
        notes=notes,
    )

    return RedirectResponse(url="/dashboard", status_code=303)


# --- Logout ---
@app.get("/logout", tags=["Auth"])
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)


# ============================================================================
# REST API Endpoints (For Client JS, Leaflet Map & Mobile Apps)
# ============================================================================

@app.post("/api/auth/login", tags=["API Auth"])
async def api_login(request: Request):
    """
    Matches the window.Auth signIn() contract from login/js/auth.js:
    POST JSON { identifier, password, remember }
    Returns { redirectTo: "/dashboard" } or HTTP 400/401 with { message: "..." }.
    """
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail={"message": "Invalid JSON payload."})

    identifier = (data.get("identifier") or "").strip()
    password = data.get("password") or ""

    if not identifier or not password:
        return JSONResponse(
            status_code=400,
            content={"message": "Please enter your email/mobile and password."},
        )

    user = database.get_user_by_email_or_phone(identifier)
    if not user or not database.verify_password(password, user["password_hash"]):
        return JSONResponse(
            status_code=401,
            content={"message": "Incorrect email/mobile number or password."},
        )

    # Establish session cookie
    request.session["user_id"] = user["id"]
    return {"redirectTo": "/dashboard", "user": {"id": user["id"], "name": user["name"]}}


@app.post("/api/auth/register", tags=["API Auth"])
async def api_register(request: Request):
    """REST API registration endpoint."""
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail={"message": "Invalid JSON."})

    email = data.get("email", "").strip()
    phone = data.get("phone", "").strip()
    name = data.get("name", "").strip()
    password = data.get("password", "")
    blood_group = data.get("blood_group", "").strip()

    if not all([email, phone, name, password, blood_group]):
        return JSONResponse(status_code=400, content={"message": "Missing required fields."})

    if database.get_user_by_email_or_phone(email) or database.get_user_by_email_or_phone(phone):
        return JSONResponse(status_code=400, content={"message": "Account already exists."})

    new_user = database.create_user(
        name=name,
        email=email,
        phone=phone,
        password=password,
        blood_group=blood_group,
        gender=data.get("gender", "Other"),
        age=int(data.get("age", 20)),
        location=data.get("location", "Not specified"),
        latitude=data.get("latitude"),
        longitude=data.get("longitude"),
    )
    request.session["user_id"] = new_user["id"]
    return {"success": True, "redirectTo": "/dashboard"}


@app.post("/api/donor/availability", tags=["API Donors"])
def api_toggle_availability(request: Request):
    """Toggle current donor's availability."""
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    new_status = not bool(user["is_available"])
    database.toggle_donor_availability(user["id"], new_status)
    return {"success": True, "is_available": new_status}


@app.get("/api/blood-banks", tags=["API Facilities"])
@app.get("/blood-banks", tags=["API Facilities"])
def get_blood_banks_api():
    """Returns list of blood centers for the completed Leaflet GPS Radar."""
    return database.get_all_blood_banks()


@app.get("/api/donors/search", tags=["API Donors"])
def api_search_donors(
    group: Optional[str] = None,
    loc: Optional[str] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    radius: Optional[float] = None,
):
    """JSON search endpoint returning donors with GPS distance calculation."""
    return database.search_donors(
        blood_group=group if group != "All" else None,
        location_query=loc,
        user_lat=lat,
        user_lng=lng,
        radius_km=radius,
    )


@app.get("/api/requests", tags=["API Requests"])
def api_get_requests(limit: int = 15):
    """Get active emergency blood requests."""
    return database.get_active_blood_requests(limit=limit)


@app.get("/health", tags=["Health"])
def health_check():
    return {"app": "Yaggdrasil", "status": "ok", "database": "sqlite"}
