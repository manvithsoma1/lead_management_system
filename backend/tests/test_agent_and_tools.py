import io
import os
import sys
import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database.session import Base, get_db
from app.database.seed import seed_database
from app.main import app
from app.models.db_models import ActionApproval, Customer, FollowupTask

TEST_DB_URL = "sqlite:///./test_ev_sales.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    seed_database(db)
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if os.path.exists("test_ev_sales.db"):
        os.remove("test_ev_sales.db")


client = TestClient(app)


def test_health_and_dashboard():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    d = client.get("/api/dashboard")
    assert d.status_code == 200
    kpis = d.json()["kpis"]
    assert kpis["total_enquiries"] >= 15
    assert kpis["high_priority_leads"] >= 1


def test_customer_crud_and_filter():
    r = client.post(
        "/api/customers",
        json={
            "full_name": "Kiran Hegde",
            "phone": "+91-9880099881",
            "email": "kiran.h@example.in",
            "lead_source": "Website",
            "preferred_model": "Ather 450X",
            "budget": 145000,
            "purchase_timeline": "10 days",
            "financing_required": True,
            "test_ride_required": True,
        },
    )
    assert r.status_code == 201
    created = r.json()
    assert created["lead_priority"] == "HIGH"

    list_r = client.get("/api/customers?search=Kiran")
    assert list_r.status_code == 200
    assert len(list_r.json()) == 1


def test_all_five_agent_scenarios():
    scenarios = client.get("/api/agent/scenarios").json()
    assert len(scenarios) == 5

    for sc in scenarios:
        res = client.post(
            "/api/agent/analyze",
            json={"customer_id": sc["customer_id"], "enquiry_text": sc["enquiry_text"]},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "COMPLETED"
        assert "verify_action_status" in body["selected_tools"]
        assert body["verification_status"] in ("VERIFIED", "PARTIAL")

        # Scenario 3: demo unavailable should adapt and suggest alternatives
        if sc["key"] == "test_ride_unavailable":
            low_exp = body["decision_explanation"].lower()
            assert any(w in low_exp for w in ("adapted", "unavailable", "maintenance", "alternative"))

        # Scenario 5: DO_NOT_CONTACT should cancel pending followups
        if sc["key"] == "not_interested":
            cust = client.get(f"/api/customers/{sc['customer_id']}").json()
            assert cust["consent_status"] == "DO_NOT_CONTACT"


def test_duplicate_test_ride_prevention():
    db = TestingSessionLocal()
    c = db.query(Customer).filter(Customer.customer_code == "EV-1001").first()
    db.close()

    r1 = client.post(
        "/api/test-rides",
        json={"customer_id": c.id, "vehicle_model": "Ather 450X", "booking_date": "2026-12-10", "booking_time": "10:00 AM"},
    )
    assert r1.status_code == 201

    # Different customer, same slot -> should fail with 400 and alternative slots
    db = TestingSessionLocal()
    c2 = db.query(Customer).filter(Customer.customer_code == "EV-1007").first()
    db.close()
    r2 = client.post(
        "/api/test-rides",
        json={"customer_id": c2.id, "vehicle_model": "Ather 450X", "booking_date": "2026-12-10", "booking_time": "10:00 AM"},
    )
    assert r2.status_code == 400
    assert "alternative_slots" in r2.json()["detail"]


def test_human_approval_workflow():
    approvals = client.get("/api/approvals").json()
    pending = [a for a in approvals if a["status"] == "PENDING"]
    assert len(pending) >= 1

    target_id = pending[0]["id"]
    r = client.post(f"/api/approvals/{target_id}/approve", json={"reviewed_by": "Demo Manager"})
    assert r.status_code == 200
    assert r.json()["status"] == "APPROVED"


def test_voice_turn_and_complete():
    db = TestingSessionLocal()
    c = db.query(Customer).filter(Customer.customer_code == "EV-1004").first()
    db.close()

    r1 = client.post(
        "/api/voice/turn",
        json={
            "session_id": "test-voice-1",
            "customer_id": c.id,
            "user_message": "My budget is 1.4 lakh and I want to buy within 10 days with EMI and a test ride.",
            "history": [],
        },
    )
    assert r1.status_code == 200
    assert r1.json()["extracted_fields"]["budget"] == 140000.0
    assert r1.json()["extracted_fields"]["financing_required"] is True

    r2 = client.post(
        "/api/voice/complete",
        json={
            "session_id": "test-voice-1",
            "customer_id": c.id,
            "transcript": [{"role": "user", "content": "My budget is 1.4 lakh..."}, {"role": "assistant", "content": r1.json()["assistant_reply"]}],
        },
    )
    assert r2.status_code == 200
    assert r2.json()["lead_priority"] == "HIGH"


def test_admin_employee_auth_and_vehicle_and_excel_import():
    # Admin login
    admin_res = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert admin_res.status_code == 200
    admin_token = admin_res.json()["access_token"]
    assert admin_res.json()["user"]["role"] == "ADMIN"

    # Employee login
    emp_res = client.post("/api/auth/login", json={"username": "employee", "password": "emp123"})
    assert emp_res.status_code == 200
    emp_token = emp_res.json()["access_token"]
    assert emp_res.json()["user"]["role"] == "EMPLOYEE"

    # Employee cannot access admin users list
    forbidden = client.get("/api/admin/users", headers={"Authorization": f"Bearer {emp_token}"})
    assert forbidden.status_code == 403

    # Admin can list users
    allowed = client.get("/api/admin/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert allowed.status_code == 200
    assert len(allowed.json()) >= 2

    # Add new company EV vehicle
    veh = client.post(
        "/api/vehicles",
        json={"model_name": "River Indie", "variant": "Gen 2", "ex_showroom_price": 138000, "range_km": 120},
    )
    assert veh.status_code == 201
    assert veh.json()["model_name"] == "River Indie"

    # Excel .xlsx bulk import with 40-column dealership headers
    wb = Workbook()
    ws = wb.active
    ws.append([
        "sl no", "id", "Name", "Email", "Mobile", "State", "City", "Focused City",
        "pin_code", "Dealer", "Assigned To", "Lead Source", "Lead Stage", "model_info",
        "Vehicle Quantity", "Lead Managers", "Status", "Follow Up Required", "Follow Up Date",
        "Follow Up/Next Status", "Demo Required", "Demo Scheduled Date", "Demo_Status1",
        "Demo_Status2", "Finance Required", "Finance_Status1", "Finance_Status2",
        "Finance_Status3", "Exchange Needed", "Exchange_Status1", "Sales Closure",
        "Sales_Closure_Status1", "Not Interested Next Status", "Not Connected Next Status",
        "Blocker Reason", "Comments Or Remarks", "Lead Created", "Lead Created Month",
        "Last Modified", "Last Modified by",
    ])
    ws.append([
        101, "LD-9001", "Bulk Test Lead", "bulk@example.in", "+91-9900112233", "Karnataka",
        "Bengaluru", "Bengaluru", "560038", "Indiranagar Hub", "Aarav Sharma", "Website",
        "QUALIFIED", "River Indie", 2, "Vikram Malhotra", "Open", "Yes", "2026-12-06",
        "Call Back", "Yes", "2026-12-05", "Scheduled", "Pending", "Yes", "EMI Quote",
        "Docs Pending", "", "No", "", "Open", "", "", "", "", "40-col test", "2026-12-02",
        "Dec 2026", "2026-12-02", "Aarav Sharma",
    ])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    imp = client.post(
        "/api/leads/import-excel",
        files={"file": ("leads.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert imp.status_code == 200
    assert imp.json()["inserted"] == 1

    fetched = client.get("/api/customers?search=Bulk Test Lead").json()
    assert len(fetched) == 1
    assert fetched[0]["sl_no"] == 101
    assert fetched[0]["external_lead_id"] == "LD-9001"
    assert fetched[0]["pin_code"] == "560038"
    assert fetched[0]["vehicle_quantity"] == 2


def test_outbound_ai_call_and_webhook_verification():
    db = TestingSessionLocal()
    c = db.query(Customer).filter(Customer.customer_code == "EV-1004").first()
    db.close()

    # 1. Must require manual confirmation
    unconfirmed = client.post("/api/calling/initiate", json={"customer_id": c.id, "confirm_call": False})
    assert unconfirmed.status_code == 400

    # 2. Initiate simulated outbound call
    init_res = client.post(
        "/api/calling/initiate",
        json={"customer_id": c.id, "recipient_phone": "+919845011004", "confirm_call": True},
    )
    assert init_res.status_code == 200
    call = init_res.json()["call"]
    assert call["mode"] == "SIMULATED"
    assert call["status"] == "QUEUED"
    call_id = call["provider_call_id"]

    # 3. Duplicate active call prevention
    dup = client.post(
        "/api/calling/initiate",
        json={"customer_id": c.id, "recipient_phone": "+919845011004", "confirm_call": True},
    )
    assert dup.status_code == 400

    # 4. Bolna completion webhook -> extract -> CRM update -> priority -> follow-up -> verify
    wh = client.post(
        "/api/calling/webhook/bolna",
        json={
            "call_id": call_id,
            "status": "COMPLETED",
            "conversation_duration": 88,
            "transcript": "Yes, I want Ather 450X, budget 1.45 lakh, buying in 10 days with EMI and test ride.",
        },
    )
    assert wh.status_code == 200
    wh_body = wh.json()
    assert wh_body["call"]["status"] == "COMPLETED"
    assert wh_body["call"]["verification_status"] == "VERIFIED"
    assert wh_body["call"]["followup_task_id"] is not None

    # Verify CRM record updated
    updated_cust = client.get(f"/api/customers/{c.id}").json()
    assert updated_cust["preferred_model"] == "Ather 450X"
    assert updated_cust["budget"] == 145000.0
    assert updated_cust["lead_priority"] == "HIGH"


def test_new_caller_voice_intake_creates_crm_lead():
    r1 = client.post(
        "/api/voice/turn",
        json={
            "session_id": "new-caller-1",
            "customer_id": None,
            "user_message": "My name is Manvi, yes I am interested in Ola S1 Pro",
            "history": [],
        },
    )
    assert r1.status_code == 200
    body = r1.json()
    assert body["created_new_customer"] is True
    assert body["customer_name"] == "Manvi"
    assert body["extracted_fields"]["preferred_model"] == "Ola S1 Pro"

    cust = client.get(f"/api/customers/{body['customer_id']}").json()
    assert cust["full_name"] == "Manvi"
    assert cust["preferred_model"] == "Ola S1 Pro"
