import csv
import io
import json
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.seed import seed_database
from app.database.session import get_db
from app.models.db_models import (
    ActionApproval,
    AgentExecutionLog,
    ConversationSummary,
    Customer,
    FinanceEnquiry,
    FollowupTask,
    Interaction,
    TestRideBooking,
    User,
    Vehicle,
    VehicleInventory,
)
from app.schemas.schemas import (
    AgentAnalyzeRequest,
    ApprovalDecisionRequest,
    CustomerCreate,
    CustomerDetailOut,
    CustomerOut,
    CustomerUpdate,
    FinanceCalcRequest,
    FollowupCreate,
    FollowupUpdate,
    LoginRequest,
    OutboundCallInitiateRequest,
    SettingsUpdateRequest,
    SimulatedCallCompleteRequest,
    TestRideCreate,
    TestRideUpdate,
    UserCreateRequest,
    UserOut,
    VehicleCreateRequest,
    VoiceCompleteRequest,
    VoiceTurnRequest,
)
from app.services.agent import ev_agent
from app.services.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    require_admin,
    verify_password,
)
from app.services.tools import agent_tools
from app.services.voice import bolna_calling_service, voice_service

router = APIRouter(prefix="/api")


@router.get("/health")
def health_check():
    settings = get_settings()
    return {
        "status": "ok",
        "llm_enabled": settings.llm_enabled,
        "mode": "LLM" if settings.llm_enabled else "FALLBACK",
    }


@router.get("/dashboard")
def get_dashboard(db: Session = Depends(get_db)):
    total_enquiries = db.query(Customer).count()
    high_leads = db.query(Customer).filter(Customer.lead_priority == "HIGH").count()
    medium_leads = db.query(Customer).filter(Customer.lead_priority == "MEDIUM").count()
    low_leads = db.query(Customer).filter(Customer.lead_priority == "LOW").count()

    followups_pending = db.query(FollowupTask).filter(FollowupTask.status.in_(["PENDING", "OVERDUE"])).count()
    followups_completed = db.query(FollowupTask).filter(FollowupTask.status == "COMPLETED").count()
    test_rides_scheduled = db.query(TestRideBooking).filter(TestRideBooking.status.in_(["REQUESTED", "CONFIRMED"])).count()
    finance_enquiries_count = db.query(FinanceEnquiry).count()
    pending_approvals = db.query(ActionApproval).filter(ActionApproval.status == "PENDING").count()

    priority_chart = [
        {"name": "HIGH", "count": high_leads},
        {"name": "MEDIUM", "count": medium_leads},
        {"name": "LOW", "count": low_leads},
    ]

    stage_rows = db.query(Customer.lead_stage, func.count(Customer.id)).group_by(Customer.lead_stage).all()
    status_chart = [{"name": s, "count": c} for s, c in stage_rows]

    source_rows = db.query(Customer.lead_source, func.count(Customer.id)).group_by(Customer.lead_source).all()
    source_chart = [{"name": s, "count": c} for s, c in source_rows]

    # Monthly enquiry trends derived from DB records + realistic historical context
    monthly_trends = [
        {"month": "Jul", "enquiries": 18, "conversions": 5},
        {"month": "Aug", "enquiries": 24, "conversions": 7},
        {"month": "Sep", "enquiries": 29, "conversions": 9},
        {"month": "Oct", "enquiries": 35, "conversions": 12},
        {"month": "Nov", "enquiries": 41, "conversions": 14},
        {"month": "Dec", "enquiries": total_enquiries, "conversions": db.query(Customer).filter(Customer.lead_stage == "CLOSED_WON").count()},
    ]

    logs = db.query(AgentExecutionLog).order_by(AgentExecutionLog.created_at.desc()).limit(20).all()
    tool_counts: dict[str, int] = {}
    recent_activities = []
    for log in logs:
        tools = json.loads(log.selected_tools or "[]")
        for t in tools:
            tool_counts[t] = tool_counts.get(t, 0) + 1
        if len(recent_activities) < 6:
            cust = db.query(Customer).filter(Customer.id == log.customer_id).first()
            recent_activities.append(
                {
                    "id": log.id,
                    "run_id": log.run_id,
                    "customer_name": cust.full_name if cust else f"Customer #{log.customer_id}",
                    "mode": log.mode,
                    "verification_status": log.verification_status,
                    "final_outcome": log.final_outcome,
                    "created_at": log.created_at.isoformat(),
                }
            )

    agent_action_stats = [{"tool": k, "count": v} for k, v in sorted(tool_counts.items(), key=lambda x: -x[1])[:8]]

    return {
        "kpis": {
            "total_enquiries": total_enquiries,
            "high_priority_leads": high_leads,
            "medium_priority_leads": medium_leads,
            "low_priority_leads": low_leads,
            "followups_pending": followups_pending,
            "followups_completed": followups_completed,
            "test_rides_scheduled": test_rides_scheduled,
            "finance_enquiries": finance_enquiries_count,
            "pending_approvals": pending_approvals,
        },
        "charts": {
            "leads_by_priority": priority_chart,
            "leads_by_status": status_chart,
            "lead_sources": source_chart,
            "monthly_trends": monthly_trends,
            "agent_actions": agent_action_stats,
        },
        "recent_activities": recent_activities,
    }


@router.get("/customers", response_model=list[CustomerOut])
def list_customers(
    search: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    stage: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(Customer)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (Customer.full_name.ilike(like))
            | (Customer.phone.ilike(like))
            | (Customer.customer_code.ilike(like))
            | (Customer.preferred_model.ilike(like))
        )
    if priority and priority != "ALL":
        q = q.filter(Customer.lead_priority == priority.upper())
    if stage and stage != "ALL":
        q = q.filter(Customer.lead_stage == stage.upper())
    return q.order_by(Customer.id.asc()).all()


@router.post("/customers", response_model=CustomerOut, status_code=201)
def create_customer(payload: CustomerCreate, db: Session = Depends(get_db)):
    existing_phone = db.query(Customer).filter(Customer.phone == payload.phone).first()
    if existing_phone:
        raise HTTPException(status_code=400, detail="Customer with this phone number already exists.")
    count = db.query(Customer).count()
    code = f"EV-{1001 + count}"
    while db.query(Customer).filter(Customer.customer_code == code).first():
        count += 1
        code = f"EV-{1001 + count}"

    customer = Customer(
        customer_code=code,
        **payload.model_dump(),
        last_interaction_at=datetime.now(timezone.utc),
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    agent_tools.calculate_lead_priority(db, customer.id)
    db.refresh(customer)
    return customer


@router.get("/customers/{customer_id}", response_model=CustomerDetailOut)
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found.")
    return customer


@router.put("/customers/{customer_id}", response_model=CustomerOut)
def update_customer(customer_id: int, payload: CustomerUpdate, db: Session = Depends(get_db)):
    updates = payload.model_dump(exclude_unset=True)
    res = agent_tools.update_crm_record(db, customer_id, updates)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return db.query(Customer).filter(Customer.id == customer_id).first()


# --- Autonomous Agent Endpoints ---
@router.get("/agent/status")
def agent_status(db: Session = Depends(get_db)):
    settings = get_settings()
    ctrl = ev_agent.get_agent_control_state()
    latest_log = db.query(AgentExecutionLog).order_by(AgentExecutionLog.created_at.desc()).first()
    return {
        "control_state": ctrl["status"],
        "llm_enabled": settings.llm_enabled,
        "has_gemini_key": bool(settings.gemini_api_key.strip()),
        "has_openai_key": bool(settings.openai_api_key.strip()),
        "base_url": settings.active_base_url,
        "mode": "LLM" if settings.llm_enabled else "FALLBACK",
        "model": settings.active_model,
        "latest_log_id": latest_log.id if latest_log else None,
    }


@router.post("/agent/analyze")
def agent_analyze(payload: AgentAnalyzeRequest, db: Session = Depends(get_db)):
    res = ev_agent.run_agent_analysis(db, payload.customer_id, payload.enquiry_text)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


@router.post("/agent/pause")
def agent_pause():
    return ev_agent.pause_agent()


@router.post("/agent/resume")
def agent_resume(db: Session = Depends(get_db)):
    return ev_agent.resume_agent(db)


@router.get("/agent/scenarios")
def get_scenarios(db: Session = Depends(get_db)):
    codes = ["EV-1001", "EV-1002", "EV-1003", "EV-1004", "EV-1005"]
    customers = db.query(Customer).filter(Customer.customer_code.in_(codes)).all()
    by_code = {c.customer_code: c for c in customers}
    scenarios = [
        {
            "key": "high_intent",
            "title": "Scenario 1: High-Intent Customer",
            "description": "Budget ₹1,40,000, 7-day timeline, finance + test ride requested.",
            "customer_id": by_code["EV-1001"].id if "EV-1001" in by_code else None,
            "enquiry_text": "Ready to buy Ather 450X within 7 days. Need EMI quote and test ride tomorrow.",
        },
        {
            "key": "exploring",
            "title": "Scenario 2: Customer Just Exploring",
            "description": "No fixed budget or timeline; comparing multiple EV models.",
            "customer_id": by_code["EV-1002"].id if "EV-1002" in by_code else None,
            "enquiry_text": "Just comparing TVS iQube ST and Ather 450X range, no fixed purchase date yet.",
        },
        {
            "key": "test_ride_unavailable",
            "title": "Scenario 3: Test-Ride Unavailable",
            "description": "Requests Bajaj Chetak Premium test ride when demo unit is in maintenance.",
            "customer_id": by_code["EV-1003"].id if "EV-1003" in by_code else None,
            "enquiry_text": "Please schedule my Bajaj Chetak Premium test ride for tomorrow at 11:00 AM.",
        },
        {
            "key": "incomplete_info",
            "title": "Scenario 4: Incomplete Customer Information",
            "description": "Missing budget and purchase timeline; agent avoids inventing data.",
            "customer_id": by_code["EV-1004"].id if "EV-1004" in by_code else None,
            "enquiry_text": "Customer downloaded Ola S1 Pro brochure with no budget or timeline.",
        },
        {
            "key": "not_interested",
            "title": "Scenario 5: Customer Not Interested",
            "description": "Customer declines contact; agent stops follow-ups and updates consent.",
            "customer_id": by_code["EV-1005"].id if "EV-1005" in by_code else None,
            "enquiry_text": "Customer says they are not interested and requested Do Not Contact.",
        },
    ]
    return scenarios


@router.get("/agent/logs")
def get_agent_logs(limit: int = 30, db: Session = Depends(get_db)):
    logs = db.query(AgentExecutionLog).order_by(AgentExecutionLog.created_at.desc()).limit(limit).all()
    out = []
    for l in logs:
        cust = db.query(Customer).filter(Customer.id == l.customer_id).first()
        out.append(
            {
                "id": l.id,
                "run_id": l.run_id,
                "customer_id": l.customer_id,
                "customer_name": cust.full_name if cust else f"Customer #{l.customer_id}",
                "mode": l.mode,
                "observation_summary": l.observation_summary,
                "customer_context": json.loads(l.customer_context or "{}"),
                "decision_explanation": l.decision_explanation,
                "selected_tools": json.loads(l.selected_tools or "[]"),
                "tool_arguments": json.loads(l.tool_arguments or "[]"),
                "execution_results": json.loads(l.execution_results or "[]"),
                "verification_status": l.verification_status,
                "final_outcome": l.final_outcome,
                "created_at": l.created_at.isoformat(),
            }
        )
    return out


# --- Approvals ---
@router.get("/approvals")
def list_approvals(db: Session = Depends(get_db)):
    rows = db.query(ActionApproval).order_by(ActionApproval.created_at.desc()).all()
    out = []
    for r in rows:
        cust = db.query(Customer).filter(Customer.id == r.customer_id).first()
        out.append(
            {
                "id": r.id,
                "customer_id": r.customer_id,
                "customer_name": cust.full_name if cust else f"Customer #{r.customer_id}",
                "action_type": r.action_type,
                "payload": json.loads(r.payload or "{}"),
                "reason": r.reason,
                "status": r.status,
                "reviewed_by": r.reviewed_by,
                "reviewed_at": r.reviewed_at.isoformat() if r.reviewed_at else None,
                "created_at": r.created_at.isoformat(),
            }
        )
    return out


@router.post("/approvals/{approval_id}/approve")
def approve_action(approval_id: int, body: ApprovalDecisionRequest, db: Session = Depends(get_db)):
    row = db.query(ActionApproval).filter(ActionApproval.id == approval_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Approval record not found.")
    row.status = "APPROVED"
    row.reviewed_by = body.reviewed_by
    row.reviewed_at = datetime.now(timezone.utc)
    db.add(
        Interaction(
            customer_id=row.customer_id,
            channel="WHATSAPP" if "WHATSAPP" in row.action_type else "EMAIL",
            direction="OUTBOUND",
            summary=f"Approved & simulated {row.action_type}: {row.reason}",
            outcome="SENT_SIMULATED",
            created_by=body.reviewed_by,
        )
    )
    db.commit()
    return {"ok": True, "id": row.id, "status": row.status}


@router.post("/approvals/{approval_id}/reject")
def reject_action(approval_id: int, body: ApprovalDecisionRequest, db: Session = Depends(get_db)):
    row = db.query(ActionApproval).filter(ActionApproval.id == approval_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Approval record not found.")
    row.status = "REJECTED"
    row.reviewed_by = body.reviewed_by
    row.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    return {"ok": True, "id": row.id, "status": row.status}


# --- Voice Engagement ---
@router.post("/voice/turn")
def voice_turn(payload: VoiceTurnRequest, db: Session = Depends(get_db)):
    res = voice_service.process_voice_turn(
        db,
        payload.session_id,
        payload.customer_id,
        payload.user_message,
        payload.history,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


@router.post("/voice/complete")
def voice_complete(payload: VoiceCompleteRequest, db: Session = Depends(get_db)):
    res = voice_service.complete_voice_session(db, payload.session_id, payload.customer_id, payload.transcript)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


@router.get("/voice/summaries")
def list_voice_summaries(db: Session = Depends(get_db)):
    rows = db.query(ConversationSummary).order_by(ConversationSummary.created_at.desc()).limit(20).all()
    out = []
    for r in rows:
        cust = db.query(Customer).filter(Customer.id == r.customer_id).first()
        out.append(
            {
                "id": r.id,
                "customer_id": r.customer_id,
                "customer_name": cust.full_name if cust else f"Customer #{r.customer_id}",
                "session_id": r.session_id,
                "summary_text": r.summary_text,
                "next_best_action": r.next_best_action,
                "extracted_data": json.loads(r.extracted_data or "{}"),
                "created_at": r.created_at.isoformat(),
            }
        )
    return out


# --- Follow-up Tasks ---
@router.get("/followups")
def list_followups(db: Session = Depends(get_db)):
    rows = db.query(FollowupTask).order_by(FollowupTask.due_date.asc()).all()
    out = []
    for r in rows:
        cust = db.query(Customer).filter(Customer.id == r.customer_id).first()
        out.append(
            {
                "id": r.id,
                "customer_id": r.customer_id,
                "customer_name": cust.full_name if cust else f"Customer #{r.customer_id}",
                "task_description": r.task_description,
                "due_date": r.due_date,
                "priority": r.priority,
                "status": r.status,
                "assigned_employee": r.assigned_employee,
            }
        )
    return out


@router.post("/followups", status_code=201)
def create_followup(payload: FollowupCreate, db: Session = Depends(get_db)):
    res = agent_tools.create_followup_task(
        db,
        payload.customer_id,
        payload.task_description,
        payload.due_date,
        payload.priority,
        payload.assigned_employee,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


@router.patch("/followups/{task_id}")
def update_followup(task_id: int, payload: FollowupUpdate, db: Session = Depends(get_db)):
    task = db.query(FollowupTask).filter(FollowupTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Follow-up task not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(task, k, v)
    db.commit()
    return {"ok": True, "id": task.id, "status": task.status}


# --- Test Rides & Vehicles ---
@router.get("/vehicles")
def list_vehicles(db: Session = Depends(get_db)):
    vehicles = db.query(Vehicle).all()
    out = []
    for v in vehicles:
        inv = db.query(VehicleInventory).filter(VehicleInventory.vehicle_id == v.id).all()
        out.append(
            {
                "id": v.id,
                "model_name": v.model_name,
                "variant": v.variant,
                "category": v.category,
                "ex_showroom_price": v.ex_showroom_price,
                "range_km": v.range_km,
                "battery_kwh": v.battery_kwh,
                "top_speed_kmph": v.top_speed_kmph,
                "charging_time_hrs": v.charging_time_hrs,
                "demo_units": [
                    {
                        "code": u.vin_or_unit_code,
                        "color": u.color,
                        "status": u.status,
                        "slots": json.loads(u.available_slots or "[]"),
                    }
                    for u in inv
                    if u.unit_type == "DEMO"
                ],
            }
        )
    return out


@router.get("/test-rides")
def list_test_rides(db: Session = Depends(get_db)):
    rows = db.query(TestRideBooking).order_by(TestRideBooking.created_at.desc()).all()
    out = []
    for r in rows:
        cust = db.query(Customer).filter(Customer.id == r.customer_id).first()
        out.append(
            {
                "id": r.id,
                "customer_id": r.customer_id,
                "customer_name": cust.full_name if cust else f"Customer #{r.customer_id}",
                "vehicle_model": r.vehicle_model,
                "booking_date": r.booking_date,
                "booking_time": r.booking_time,
                "status": r.status,
                "notes": r.notes,
            }
        )
    return out


@router.post("/test-rides", status_code=201)
def create_test_ride(payload: TestRideCreate, db: Session = Depends(get_db)):
    res = agent_tools.schedule_test_ride(
        db,
        payload.customer_id,
        payload.vehicle_model,
        payload.booking_date,
        payload.booking_time,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res)
    return res


@router.patch("/test-rides/{booking_id}")
def update_test_ride(booking_id: int, payload: TestRideUpdate, db: Session = Depends(get_db)):
    row = db.query(TestRideBooking).filter(TestRideBooking.id == booking_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Test ride booking not found.")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(row, k, v)
    db.commit()
    return {"ok": True, "id": row.id, "status": row.status}


# --- Finance ---
@router.get("/finance")
def list_finance_enquiries(db: Session = Depends(get_db)):
    rows = db.query(FinanceEnquiry).order_by(FinanceEnquiry.created_at.desc()).all()
    out = []
    for r in rows:
        cust = db.query(Customer).filter(Customer.id == r.customer_id).first()
        out.append(
            {
                "id": r.id,
                "customer_id": r.customer_id,
                "customer_name": cust.full_name if cust else f"Customer #{r.customer_id}",
                "vehicle_model": r.vehicle_model,
                "vehicle_price": r.vehicle_price,
                "down_payment": r.down_payment,
                "loan_amount": r.loan_amount,
                "tenure_months": r.tenure_months,
                "interest_rate": r.interest_rate,
                "estimated_emi": r.estimated_emi,
                "missing_documents": json.loads(r.missing_documents or "[]"),
                "status": r.status,
            }
        )
    return out


@router.post("/finance/calculate")
def calc_finance(payload: FinanceCalcRequest, db: Session = Depends(get_db)):
    res = agent_tools.calculate_emi(
        db,
        payload.customer_id,
        payload.vehicle_model,
        payload.down_payment,
        payload.tenure_months,
        payload.interest_rate,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


# --- Settings & Seed ---
@router.get("/settings")
def read_settings():
    s = get_settings()
    return {
        "llm_enabled": s.llm_enabled,
        "openai_base_url": s.active_base_url,
        "openai_model": s.active_model,
        "finance_default_interest_rate": s.finance_default_interest_rate,
    }


@router.put("/settings")
def update_settings(payload: SettingsUpdateRequest):
    s = get_settings()
    if payload.finance_default_interest_rate is not None:
        s.finance_default_interest_rate = payload.finance_default_interest_rate
    if payload.openai_model is not None:
        s.openai_model = payload.openai_model
    return {
        "ok": True,
        "finance_default_interest_rate": s.finance_default_interest_rate,
        "openai_model": s.openai_model,
    }


@router.post("/seed")
def reseed(db: Session = Depends(get_db)):
    return {"ok": True, "seeded": seed_database(db)}


# --- Authentication & Admin / Employee User Management ---
@router.post("/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username.strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is disabled.")
    token = create_access_token(user)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": UserOut.model_validate(user),
    }


@router.get("/auth/me", response_model=UserOut)
def auth_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("/admin/users", response_model=list[UserOut])
def list_users(_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return db.query(User).order_by(User.id.asc()).all()


@router.post("/admin/users", response_model=UserOut, status_code=201)
def create_user(payload: UserCreateRequest, _admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == payload.username.strip()).first():
        raise HTTPException(status_code=400, detail="Username already exists.")
    user = User(
        username=payload.username.strip(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role=payload.role.upper() if payload.role.upper() in ("ADMIN", "EMPLOYEE") else "EMPLOYEE",
        designation=payload.designation.strip(),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.patch("/admin/users/{user_id}/toggle", response_model=UserOut)
def toggle_user_active(user_id: int, _admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    user.is_active = not user.is_active
    db.commit()
    db.refresh(user)
    return user


# --- Add New Company EV Vehicle ---
@router.post("/vehicles", status_code=201)
def create_vehicle(payload: VehicleCreateRequest, db: Session = Depends(get_db)):
    existing = db.query(Vehicle).filter(Vehicle.model_name.ilike(payload.model_name.strip())).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Vehicle '{payload.model_name}' already exists.")
    v = Vehicle(
        model_name=payload.model_name.strip(),
        variant=payload.variant.strip(),
        category=payload.category.strip(),
        ex_showroom_price=payload.ex_showroom_price,
        range_km=payload.range_km,
        battery_kwh=payload.battery_kwh,
        top_speed_kmph=payload.top_speed_kmph,
        charging_time_hrs=payload.charging_time_hrs,
        description=payload.description or f"{payload.model_name} ({payload.variant})",
    )
    db.add(v)
    db.flush()

    unit_prefix = "".join(ch for ch in payload.model_name.upper() if ch.isalnum())[:6]
    db.add(
        VehicleInventory(
            vehicle_id=v.id,
            vin_or_unit_code=f"DEMO-{unit_prefix}-{v.id}",
            color="Showroom Standard",
            unit_type="DEMO",
            status="AVAILABLE" if payload.demo_available else "MAINTENANCE",
            showroom_location="Bengaluru Indiranagar Hub",
            available_slots=json.dumps(["10:00 AM", "11:30 AM", "03:00 PM", "05:00 PM"] if payload.demo_available else []),
        )
    )
    db.commit()
    db.refresh(v)
    return {
        "ok": True,
        "id": v.id,
        "model_name": v.model_name,
        "variant": v.variant,
        "ex_showroom_price": v.ex_showroom_price,
    }


# --- Excel / CSV Bulk Lead Punching ---
@router.get("/leads/import-template")
def download_import_template():
    wb = Workbook()
    ws = wb.active
    ws.title = "EV_Leads_Template"
    headers = [
        "sl no",
        "id",
        "Name",
        "Email",
        "Mobile",
        "State",
        "City",
        "Focused City",
        "pin_code",
        "Dealer",
        "Assigned To",
        "Lead Source",
        "Lead Stage",
        "model_info",
        "Vehicle Quantity",
        "Lead Managers",
        "Status",
        "Follow Up Required",
        "Follow Up Date",
        "Follow Up/Next Status",
        "Demo Required",
        "Demo Scheduled Date",
        "Demo_Status1",
        "Demo_Status2",
        "Finance Required",
        "Finance_Status1",
        "Finance_Status2",
        "Finance_Status3",
        "Exchange Needed",
        "Exchange_Status1",
        "Sales Closure",
        "Sales_Closure_Status1",
        "Not Interested Next Status",
        "Not Connected Next Status",
        "Blocker Reason",
        "Comments Or Remarks",
        "Lead Created",
        "Lead Created Month",
        "Last Modified",
        "Last Modified by",
    ]
    ws.append(headers)
    ws.append([
        1,
        "LD-2026-001",
        "Rahul Deshpande",
        "rahul.d@example.in",
        "+91-9876543210",
        "Karnataka",
        "Bengaluru",
        "Bengaluru",
        "560038",
        "Indiranagar EV Hub",
        "Aarav Sharma",
        "Website",
        "QUALIFIED",
        "Ather 450X",
        1,
        "Vikram Malhotra",
        "Open",
        "Yes",
        "2026-12-05",
        "Call Back",
        "Yes",
        "2026-12-04",
        "Scheduled",
        "Pending Ride",
        "Yes",
        "EMI Requested",
        "Docs Pending",
        "9.5% Quote",
        "No",
        "",
        "In Progress",
        "",
        "",
        "",
        "",
        "Interested in Warp mode and 36-month EMI.",
        "2026-12-02",
        "December 2026",
        "2026-12-02",
        "Aarav Sharma",
    ])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=ev_leads_template.xlsx"},
    )


def _parse_bool(val) -> Optional[bool]:
    if val is None or str(val).strip() == "":
        return None
    s = str(val).strip().lower()
    if s in ("true", "1", "yes", "y"):
        return True
    if s in ("false", "0", "no", "n"):
        return False
    return None


def _norm_key(k: str) -> str:
    return "".join(ch for ch in (k or "").strip().lower() if ch.isalnum())


def _get_col(row: dict, *aliases: str) -> Optional[str]:
    for a in aliases:
        na = _norm_key(a)
        if na in row and row[na] is not None and str(row[na]).strip() != "":
            return str(row[na]).strip()
    return None


@router.post("/leads/import-excel")
async def import_customers_excel(file: UploadFile = File(...), db: Session = Depends(get_db)):
    filename = (file.filename or "").lower()
    raw = await file.read()

    rows_dicts: list[dict] = []
    if filename.endswith(".csv"):
        text = raw.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        for r in reader:
            rows_dicts.append({_norm_key(k): v for k, v in r.items() if k})
    elif filename.endswith(".xlsx"):
        wb = load_workbook(io.BytesIO(raw), data_only=True)
        ws = wb.active
        all_rows = list(ws.iter_rows(values_only=True))
        if not all_rows:
            raise HTTPException(status_code=400, detail="Excel sheet is empty.")
        headers = [_norm_key(str(h or "")) for h in all_rows[0]]
        for row in all_rows[1:]:
            if not any(row):
                continue
            rows_dicts.append({headers[i]: row[i] for i in range(min(len(headers), len(row))) if headers[i]})
    else:
        raise HTTPException(status_code=400, detail="Please upload a .xlsx or .csv file.")

    inserted = 0
    skipped_duplicates = 0
    errors: list[str] = []

    base_count = db.query(Customer).count()
    for idx, row in enumerate(rows_dicts, start=2):
        full_name = _get_col(row, "Name", "full_name")
        phone = _get_col(row, "Mobile", "phone", "mobile_no")
        if not full_name or not phone:
            errors.append(f"Row {idx}: missing Name/full_name or Mobile/phone.")
            continue

        if db.query(Customer).filter(Customer.phone == phone).first():
            skipped_duplicates += 1
            continue

        raw_budget = _get_col(row, "budget")
        budget_val = None
        if raw_budget:
            try:
                budget_val = float(raw_budget.replace(",", "").replace("₹", "").strip())
            except ValueError:
                budget_val = None

        raw_sl = _get_col(row, "sl no", "sl_no", "slno")
        sl_no = int(float(raw_sl)) if raw_sl and raw_sl.replace(".", "", 1).isdigit() else None

        raw_qty = _get_col(row, "Vehicle Quantity", "vehicle_quantity", "qty")
        qty = int(float(raw_qty)) if raw_qty and raw_qty.replace(".", "", 1).isdigit() else 1

        model_name = _get_col(row, "model_info", "preferred_model", "model")
        if model_name and not db.query(Vehicle).filter(Vehicle.model_name.ilike(model_name)).first():
            new_v = Vehicle(
                model_name=model_name,
                variant="Standard",
                category="Electric Vehicle",
                ex_showroom_price=budget_val or 140000.0,
                range_km=120,
                battery_kwh=3.5,
                top_speed_kmph=85,
                charging_time_hrs=4.5,
                description=f"Auto-registered from Excel import ({model_name})",
            )
            db.add(new_v)
            db.flush()

        base_count += 1
        code = f"EV-{1001 + base_count}"
        while db.query(Customer).filter(Customer.customer_code == code).first():
            base_count += 1
            code = f"EV-{1001 + base_count}"

        not_int = _get_col(row, "Not Interested Next Status")
        consent = "DO_NOT_CONTACT" if not_int and "do not" in not_int.lower() else "OPTED_IN"

        cust = Customer(
            customer_code=code,
            sl_no=sl_no,
            external_lead_id=_get_col(row, "id", "external_lead_id"),
            full_name=full_name,
            phone=phone,
            email=_get_col(row, "Email", "email"),
            state=_get_col(row, "State", "state"),
            city=_get_col(row, "City", "city"),
            focused_city=_get_col(row, "Focused City", "focused_city"),
            pin_code=_get_col(row, "pin_code", "pincode", "pin"),
            dealer=_get_col(row, "Dealer", "dealer"),
            assigned_to=_get_col(row, "Assigned To", "assigned_to"),
            lead_source=_get_col(row, "Lead Source", "lead_source") or "Excel Import",
            lead_stage=(_get_col(row, "Lead Stage", "lead_stage") or "NEW").upper(),
            preferred_model=model_name,
            vehicle_quantity=qty,
            lead_managers=_get_col(row, "Lead Managers", "lead_managers"),
            lead_status=_get_col(row, "Status", "lead_status"),
            budget=budget_val,
            purchase_timeline=_get_col(row, "purchase_timeline"),
            followup_required=_parse_bool(_get_col(row, "Follow Up Required", "followup_required")),
            next_followup_date=_get_col(row, "Follow Up Date", "next_followup_date"),
            followup_next_status=_get_col(row, "Follow Up/Next Status", "followup_next_status"),
            test_ride_required=_parse_bool(_get_col(row, "Demo Required", "test_ride_required")),
            demo_scheduled_date=_get_col(row, "Demo Scheduled Date", "demo_scheduled_date"),
            demo_status1=_get_col(row, "Demo_Status1", "demo_status1"),
            demo_status2=_get_col(row, "Demo_Status2", "demo_status2"),
            financing_required=_parse_bool(_get_col(row, "Finance Required", "financing_required")),
            finance_status1=_get_col(row, "Finance_Status1", "finance_status1"),
            finance_status2=_get_col(row, "Finance_Status2", "finance_status2"),
            finance_status3=_get_col(row, "Finance_Status3", "finance_status3"),
            exchange_needed=_parse_bool(_get_col(row, "Exchange Needed", "exchange_needed")),
            exchange_status1=_get_col(row, "Exchange_Status1", "exchange_status1"),
            sales_closure=_get_col(row, "Sales Closure", "sales_closure"),
            sales_closure_status1=_get_col(row, "Sales_Closure_Status1", "sales_closure_status1"),
            not_interested_next_status=not_int,
            not_connected_next_status=_get_col(row, "Not Connected Next Status", "not_connected_next_status"),
            blocker_reason=_get_col(row, "Blocker Reason", "blocker_reason"),
            interest_notes=_get_col(row, "Comments Or Remarks", "interest_notes", "remarks"),
            lead_created_str=_get_col(row, "Lead Created", "lead_created_str"),
            lead_created_month=_get_col(row, "Lead Created Month", "lead_created_month"),
            last_modified_str=_get_col(row, "Last Modified", "last_modified_str"),
            last_modified_by=_get_col(row, "Last Modified by", "last_modified_by"),
            consent_status=consent,
            last_interaction_at=datetime.now(timezone.utc),
        )
        db.add(cust)
        db.flush()
        agent_tools.calculate_lead_priority(db, cust.id)
        inserted += 1

    db.commit()
    return {
        "ok": True,
        "inserted": inserted,
        "skipped_duplicates": skipped_duplicates,
        "errors": errors,
    }


# --- Outbound AI Phone Calling (Bolna AI + Exotel) ---
@router.get("/calling/config")
def get_calling_config():
    return bolna_calling_service.get_calling_config_status()


@router.get("/calling/calls")
def get_outbound_calls(limit: int = 20, db: Session = Depends(get_db)):
    return bolna_calling_service.list_outbound_calls(db, limit=limit)


@router.post("/calling/initiate")
def initiate_ai_call(payload: OutboundCallInitiateRequest, db: Session = Depends(get_db)):
    res = bolna_calling_service.initiate_outbound_call(
        db,
        customer_id=payload.customer_id,
        recipient_phone=payload.recipient_phone,
        confirm_call=payload.confirm_call,
    )
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res.get("error"))
    return res


@router.post("/calling/webhook/bolna")
async def bolna_call_webhook(
    request: Request,
    x_bolna_signature: Optional[str] = Header(None),
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    if not bolna_calling_service.validate_webhook_signature(raw_body, x_bolna_signature, authorization):
        raise HTTPException(status_code=401, detail="Invalid webhook signature.")
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON webhook payload.")

    res = bolna_calling_service.process_call_webhook(db, payload)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res


@router.post("/calling/simulate-complete/{provider_call_id}")
def simulate_call_completion(
    provider_call_id: str,
    payload: SimulatedCallCompleteRequest,
    db: Session = Depends(get_db),
):
    sample_transcript = payload.transcript or (
        "AI Assistant: Hello! I am the EV Sales Intelligence AI Assistant calling from the EV dealership. "
        "Are you interested in purchasing an electric vehicle?\n"
        "Customer: Yes, I am looking at Ather 450X. My budget is around 1.45 lakh and I plan to buy in 10 days. "
        "I will need EMI financing and would like to book a test ride."
    )
    webhook_payload = {
        "call_id": provider_call_id,
        "status": "COMPLETED",
        "conversation_duration": payload.duration_seconds,
        "transcript": sample_transcript,
    }
    res = bolna_calling_service.process_call_webhook(db, webhook_payload)
    if not res.get("ok"):
        raise HTTPException(status_code=404, detail=res.get("error"))
    return res
