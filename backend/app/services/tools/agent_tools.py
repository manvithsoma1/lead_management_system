import json
import math
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from sqlalchemy.orm import Session
from app.config import get_settings
from app.models.db_models import (
    ActionApproval,
    AgentMemory,
    ConversationSummary,
    Customer,
    FinanceEnquiry,
    FollowupTask,
    Interaction,
    TestRideBooking,
    Vehicle,
    VehicleInventory,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def get_customer_details(db: Session, customer_id: int) -> dict[str, Any]:
    """Fetch structured customer profile from SQLite."""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return {"ok": False, "error": f"Customer {customer_id} not found."}
    return {
        "ok": True,
        "customer": {
            "id": customer.id,
            "customer_code": customer.customer_code,
            "full_name": customer.full_name,
            "phone": customer.phone,
            "email": customer.email,
            "lead_source": customer.lead_source,
            "preferred_model": customer.preferred_model,
            "budget": customer.budget,
            "purchase_timeline": customer.purchase_timeline,
            "financing_required": customer.financing_required,
            "test_ride_required": customer.test_ride_required,
            "interest_notes": customer.interest_notes,
            "lead_priority": customer.lead_priority,
            "priority_explanation": customer.priority_explanation,
            "lead_stage": customer.lead_stage,
            "next_followup_date": customer.next_followup_date,
            "consent_status": customer.consent_status,
        },
    }


def get_customer_history(db: Session, customer_id: int) -> dict[str, Any]:
    """Fetch recent interactions, followups, test rides, finance enquiries, and agent memory."""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return {"ok": False, "error": f"Customer {customer_id} not found."}

    interactions = (
        db.query(Interaction)
        .filter(Interaction.customer_id == customer_id)
        .order_by(Interaction.created_at.desc())
        .limit(10)
        .all()
    )
    followups = (
        db.query(FollowupTask)
        .filter(FollowupTask.customer_id == customer_id)
        .order_by(FollowupTask.created_at.desc())
        .limit(5)
        .all()
    )
    test_rides = (
        db.query(TestRideBooking)
        .filter(TestRideBooking.customer_id == customer_id)
        .order_by(TestRideBooking.created_at.desc())
        .limit(5)
        .all()
    )
    memories = db.query(AgentMemory).filter(AgentMemory.customer_id == customer_id).all()

    return {
        "ok": True,
        "customer_id": customer_id,
        "interactions": [
            {
                "id": i.id,
                "channel": i.channel,
                "direction": i.direction,
                "summary": i.summary,
                "outcome": i.outcome,
                "created_at": i.created_at.isoformat(),
            }
            for i in interactions
        ],
        "followups": [
            {"id": f.id, "task_description": f.task_description, "due_date": f.due_date, "status": f.status}
            for f in followups
        ],
        "test_rides": [
            {"id": t.id, "vehicle_model": t.vehicle_model, "booking_date": t.booking_date, "booking_time": t.booking_time, "status": t.status}
            for t in test_rides
        ],
        "memories": {m.memory_key: m.memory_value for m in memories},
    }


def check_vehicle_availability(db: Session, model: str, variant: Optional[str] = None) -> dict[str, Any]:
    """Check vehicle specs, demo unit availability, and available test-ride slots."""
    query = db.query(Vehicle).filter(Vehicle.model_name.ilike(f"%{model.strip()}%"))
    if variant:
        query = query.filter(Vehicle.variant.ilike(f"%{variant.strip()}%"))
    vehicle = query.first()
    if not vehicle:
        all_models = [v.model_name for v in db.query(Vehicle).all()]
        return {"ok": False, "error": f"Vehicle model '{model}' not found.", "available_models": all_models}

    demo_units = (
        db.query(VehicleInventory)
        .filter(VehicleInventory.vehicle_id == vehicle.id, VehicleInventory.unit_type == "DEMO")
        .all()
    )
    sale_units = (
        db.query(VehicleInventory)
        .filter(VehicleInventory.vehicle_id == vehicle.id, VehicleInventory.unit_type == "SALE")
        .all()
    )

    available_demo = [u for u in demo_units if u.status == "AVAILABLE"]
    slots: list[str] = []
    for u in available_demo:
        if u.available_slots:
            slots.extend(json.loads(u.available_slots))

    # Suggest alternatives if demo is unavailable
    alternatives = []
    if not available_demo:
        other_demos = (
            db.query(VehicleInventory, Vehicle)
            .join(Vehicle, Vehicle.id == VehicleInventory.vehicle_id)
            .filter(VehicleInventory.unit_type == "DEMO", VehicleInventory.status == "AVAILABLE")
            .all()
        )
        for inv, v in other_demos:
            alternatives.append(
                {
                    "model_name": v.model_name,
                    "ex_showroom_price": v.ex_showroom_price,
                    "slots": json.loads(inv.available_slots) if inv.available_slots else [],
                }
            )

    return {
        "ok": True,
        "model_name": vehicle.model_name,
        "variant": vehicle.variant,
        "ex_showroom_price": vehicle.ex_showroom_price,
        "range_km": vehicle.range_km,
        "demo_available": len(available_demo) > 0,
        "demo_status_details": [{"unit": u.vin_or_unit_code, "status": u.status, "color": u.color} for u in demo_units],
        "available_slots": sorted(set(slots)),
        "sale_units_available": sum(1 for u in sale_units if u.status == "AVAILABLE"),
        "alternative_demo_vehicles": alternatives,
    }


def _parse_timeline_days(timeline: Optional[str]) -> Optional[int]:
    if not timeline:
        return None
    low = timeline.lower()
    if "completed" in low:
        return 0
    if "immediate" in low or "today" in low or "this week" in low:
        return 7
    m = re.search(r"(\d+)", low)
    if m:
        num = int(m.group(1))
        if "month" in low:
            return num * 30
        if "week" in low:
            return num * 7
        return num
    return None


def calculate_lead_priority(db: Session, customer_id: int) -> dict[str, Any]:
    """Transparent, explainable lead scoring with deterministic validation."""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return {"ok": False, "error": f"Customer {customer_id} not found."}

    if customer.consent_status == "DO_NOT_CONTACT" or customer.lead_stage == "DO_NOT_CONTACT":
        customer.lead_priority = "LOW"
        customer.priority_explanation = "Customer opted out of further communication (DO_NOT_CONTACT)."
        db.commit()
        return {
            "ok": True,
            "customer_id": customer_id,
            "lead_priority": "LOW",
            "score": 0,
            "explanation": customer.priority_explanation,
            "action_id": f"customer:{customer.id}",
        }

    score = 0
    reasons = []

    days = _parse_timeline_days(customer.purchase_timeline)
    if days is not None:
        if days <= 15:
            score += 40
            reasons.append(f"Urgent purchase timeline ({customer.purchase_timeline})")
        elif days <= 45:
            score += 20
            reasons.append(f"Near-term timeline ({customer.purchase_timeline})")
        else:
            score += 5
            reasons.append(f"Longer timeline ({customer.purchase_timeline})")
    else:
        reasons.append("Purchase timeline not yet specified")

    if customer.budget and customer.budget >= 120000:
        score += 25
        reasons.append(f"Budget ready (₹{int(customer.budget):,})")
    elif customer.budget:
        score += 10
        reasons.append(f"Entry budget indicated (₹{int(customer.budget):,})")
    else:
        reasons.append("Budget not yet specified")

    if customer.preferred_model:
        score += 15
        reasons.append(f"Clear model preference ({customer.preferred_model})")

    if customer.test_ride_required:
        score += 10
        reasons.append("Test ride requested")

    if customer.financing_required:
        score += 10
        reasons.append("Financing enquiry active")

    if score >= 65:
        priority = "HIGH"
    elif score >= 35:
        priority = "MEDIUM"
    else:
        priority = "LOW"

    explanation = f"Score {score}/100 → {priority}: " + "; ".join(reasons) + "."
    customer.lead_priority = priority
    customer.priority_explanation = explanation
    db.commit()

    return {
        "ok": True,
        "customer_id": customer_id,
        "lead_priority": priority,
        "score": score,
        "explanation": explanation,
        "action_id": f"customer:{customer.id}",
    }


def create_followup_task(
    db: Session,
    customer_id: int,
    task_description: str,
    due_date: str,
    priority: str = "MEDIUM",
    assigned_employee: str = "Aarav Sharma (EV Advisor)",
) -> dict[str, Any]:
    """Create an internal follow-up task with consent check and idempotency."""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return {"ok": False, "error": f"Customer {customer_id} not found."}

    if customer.consent_status == "DO_NOT_CONTACT":
        return {"ok": False, "error": "Cannot create promotional follow-up: customer consent_status is DO_NOT_CONTACT."}

    idem_key = f"fu:{customer_id}:{due_date}:{task_description[:48].lower().strip()}"
    existing = db.query(FollowupTask).filter(FollowupTask.idempotency_key == idem_key).first()
    if existing:
        return {
            "ok": True,
            "idempotent_hit": True,
            "task_id": existing.id,
            "status": existing.status,
            "due_date": existing.due_date,
            "action_id": f"followup:{existing.id}",
        }

    task = FollowupTask(
        customer_id=customer_id,
        task_description=task_description,
        due_date=due_date,
        priority=priority.upper() if priority else "MEDIUM",
        status="PENDING",
        assigned_employee=assigned_employee,
        idempotency_key=idem_key,
    )
    db.add(task)
    customer.next_followup_date = due_date
    db.commit()
    db.refresh(task)

    return {
        "ok": True,
        "idempotent_hit": False,
        "task_id": task.id,
        "status": task.status,
        "due_date": task.due_date,
        "action_id": f"followup:{task.id}",
    }


def schedule_test_ride(
    db: Session,
    customer_id: int,
    model: str,
    date: str,
    time: str,
) -> dict[str, Any]:
    """Schedule a test-ride request after checking demo availability and preventing duplicates."""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return {"ok": False, "error": f"Customer {customer_id} not found."}

    if customer.consent_status == "DO_NOT_CONTACT":
        return {"ok": False, "error": "Customer opted out (DO_NOT_CONTACT)."}

    avail = check_vehicle_availability(db, model)
    if not avail.get("ok"):
        return avail

    canonical_model = avail["model_name"]
    idem_key = f"tr:{customer_id}:{canonical_model}:{date}:{time}"
    existing = db.query(TestRideBooking).filter(TestRideBooking.idempotency_key == idem_key).first()
    if existing:
        return {
            "ok": True,
            "idempotent_hit": True,
            "booking_id": existing.id,
            "status": existing.status,
            "vehicle_model": existing.vehicle_model,
            "booking_date": existing.booking_date,
            "booking_time": existing.booking_time,
            "action_id": f"test_ride:{existing.id}",
        }

    if not avail["demo_available"]:
        return {
            "ok": False,
            "error": f"No demo unit currently available for {canonical_model}.",
            "alternative_demo_vehicles": avail["alternative_demo_vehicles"],
            "suggested_next_date": (_now() + timedelta(days=2)).strftime("%Y-%m-%d"),
        }

    # Prevent double booking of the same slot for the same model
    slot_taken = (
        db.query(TestRideBooking)
        .filter(
            TestRideBooking.vehicle_model == canonical_model,
            TestRideBooking.booking_date == date,
            TestRideBooking.booking_time == time,
            TestRideBooking.status.in_(["REQUESTED", "CONFIRMED"]),
        )
        .first()
    )
    if slot_taken:
        remaining = [s for s in avail["available_slots"] if s != time]
        return {
            "ok": False,
            "error": f"Slot {time} on {date} for {canonical_model} is already booked.",
            "alternative_slots": remaining,
        }

    booking = TestRideBooking(
        customer_id=customer_id,
        vehicle_model=canonical_model,
        booking_date=date,
        booking_time=time,
        status="REQUESTED",
        notes="Test-ride request logged by EV Sales Intelligence Agent. Awaiting binding confirmation.",
        idempotency_key=idem_key,
    )
    db.add(booking)
    if customer.lead_stage in ("NEW", "CONTACTED", "QUALIFIED"):
        customer.lead_stage = "TEST_RIDE"
    db.commit()
    db.refresh(booking)

    return {
        "ok": True,
        "idempotent_hit": False,
        "booking_id": booking.id,
        "status": booking.status,
        "vehicle_model": booking.vehicle_model,
        "booking_date": booking.booking_date,
        "booking_time": booking.booking_time,
        "action_id": f"test_ride:{booking.id}",
    }


def update_crm_record(db: Session, customer_id: int, updates: dict[str, Any]) -> dict[str, Any]:
    """Safely update allowed CRM fields on a customer record."""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return {"ok": False, "error": f"Customer {customer_id} not found."}

    allowed_fields = {
        "preferred_model",
        "budget",
        "purchase_timeline",
        "financing_required",
        "test_ride_required",
        "interest_notes",
        "lead_priority",
        "priority_explanation",
        "lead_stage",
        "next_followup_date",
        "consent_status",
    }
    applied: dict[str, Any] = {}
    for key, val in updates.items():
        if key in allowed_fields:
            setattr(customer, key, val)
            applied[key] = val

    if updates.get("consent_status") == "DO_NOT_CONTACT":
        customer.lead_stage = "DO_NOT_CONTACT"
        customer.lead_priority = "LOW"
        customer.next_followup_date = None
        # Cancel any pending followups
        pending_tasks = (
            db.query(FollowupTask)
            .filter(FollowupTask.customer_id == customer_id, FollowupTask.status.in_(["PENDING", "OVERDUE"]))
            .all()
        )
        for t in pending_tasks:
            t.status = "CANCELLED"

    customer.last_interaction_at = _now()
    db.commit()
    db.refresh(customer)

    return {
        "ok": True,
        "customer_id": customer.id,
        "updated_fields": applied,
        "consent_status": customer.consent_status,
        "lead_stage": customer.lead_stage,
        "action_id": f"customer:{customer.id}",
    }


def calculate_emi(
    db: Session,
    customer_id: int,
    vehicle_model: str,
    down_payment: float = 25000.0,
    tenure_months: int = 36,
    interest_rate: Optional[float] = None,
) -> dict[str, Any]:
    """Calculate indicative monthly EMI and record a finance enquiry estimate."""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return {"ok": False, "error": f"Customer {customer_id} not found."}

    vehicle = db.query(Vehicle).filter(Vehicle.model_name.ilike(f"%{vehicle_model.strip()}%")).first()
    if not vehicle:
        return {"ok": False, "error": f"Vehicle '{vehicle_model}' not found for EMI calculation."}

    settings = get_settings()
    rate = interest_rate if interest_rate is not None else settings.finance_default_interest_rate
    price = vehicle.ex_showroom_price
    dp = max(0.0, min(down_payment, price * 0.8))
    principal = max(0.0, price - dp)
    monthly_rate = (rate / 12.0) / 100.0
    if monthly_rate == 0:
        emi = principal / max(1, tenure_months)
    else:
        factor = math.pow(1 + monthly_rate, tenure_months)
        emi = principal * monthly_rate * factor / (factor - 1)
    emi_rounded = round(emi, 0)

    missing_docs = ["Aadhaar Card", "PAN Card", "Last 3 Months Bank Statement"]
    idem_key = f"fin:{customer_id}:{vehicle.model_name}:{int(dp)}:{tenure_months}"
    existing = db.query(FinanceEnquiry).filter(FinanceEnquiry.idempotency_key == idem_key).first()
    if not existing:
        existing = FinanceEnquiry(
            customer_id=customer_id,
            vehicle_model=vehicle.model_name,
            vehicle_price=price,
            down_payment=dp,
            loan_amount=principal,
            tenure_months=tenure_months,
            interest_rate=rate,
            estimated_emi=emi_rounded,
            missing_documents=json.dumps(missing_docs),
            status="ESTIMATE_SHARED",
            idempotency_key=idem_key,
        )
        db.add(existing)
        db.commit()
        db.refresh(existing)

    return {
        "ok": True,
        "disclaimer": "Indicative estimate only; subject to bank/NBFC credit approval.",
        "finance_enquiry_id": existing.id,
        "vehicle_model": vehicle.model_name,
        "ex_showroom_price": price,
        "down_payment": dp,
        "loan_amount": principal,
        "tenure_months": tenure_months,
        "interest_rate_percent": rate,
        "estimated_monthly_emi": emi_rounded,
        "missing_documents": missing_docs,
        "action_id": f"finance:{existing.id}",
    }


def escalate_to_sales_manager(
    db: Session,
    customer_id: int,
    reason: str,
    action_type: str = "WHATSAPP_MESSAGE",
    payload: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Queue a restricted external action or escalation for human manager approval."""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return {"ok": False, "error": f"Customer {customer_id} not found."}

    approval = ActionApproval(
        customer_id=customer_id,
        action_type=action_type,
        payload=json.dumps(payload or {"note": reason}),
        reason=reason,
        status="PENDING",
    )
    db.add(approval)
    db.commit()
    db.refresh(approval)

    return {
        "ok": True,
        "approval_id": approval.id,
        "status": approval.status,
        "action_type": action_type,
        "requires_human_approval": True,
        "action_id": f"approval:{approval.id}",
    }


def verify_action_status(db: Session, action_id: str) -> dict[str, Any]:
    """Verify that a database action actually persisted and inspect its current state."""
    if ":" not in action_id:
        return {"ok": False, "verified": False, "error": f"Invalid action_id format '{action_id}'. Expected 'entity:id'."}

    entity, raw_id = action_id.split(":", 1)
    if not raw_id.isdigit():
        return {"ok": False, "verified": False, "error": f"Non-numeric ID in '{action_id}'."}
    obj_id = int(raw_id)

    model_map = {
        "customer": Customer,
        "followup": FollowupTask,
        "test_ride": TestRideBooking,
        "finance": FinanceEnquiry,
        "approval": ActionApproval,
    }
    cls = model_map.get(entity)
    if not cls:
        return {"ok": False, "verified": False, "error": f"Unknown entity type '{entity}'."}

    record = db.query(cls).filter(cls.id == obj_id).first()
    if not record:
        return {"ok": False, "verified": False, "error": f"{entity} #{obj_id} not found in database."}

    status = getattr(record, "status", getattr(record, "lead_stage", "ACTIVE"))
    return {
        "ok": True,
        "verified": True,
        "action_id": action_id,
        "entity": entity,
        "record_id": obj_id,
        "persisted_status": status,
    }
