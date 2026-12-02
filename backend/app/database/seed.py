import json
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from app.models.db_models import (
    ActionApproval,
    AgentExecutionLog,
    AgentMemory,
    Customer,
    FinanceEnquiry,
    FollowupTask,
    Interaction,
    TestRideBooking,
    User,
    Vehicle,
    VehicleInventory,
)
from app.services.auth import hash_password


def seed_database(db: Session) -> dict:
    """Idempotently seed realistic Indian EV dealership demonstration data."""
    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")
    tomorrow_str = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    yesterday_str = (now - timedelta(days=1)).strftime("%Y-%m-%d")
    next_week_str = (now + timedelta(days=7)).strftime("%Y-%m-%d")

    vehicles_data = [
        {
            "model_name": "Ather 450X",
            "variant": "3.7 kWh Pro Pack",
            "category": "Electric Scooter",
            "ex_showroom_price": 145000.0,
            "range_km": 150,
            "battery_kwh": 3.7,
            "top_speed_kmph": 90,
            "charging_time_hrs": 4.5,
            "description": "Performance electric scooter with Warp mode, Google Maps navigation, and fast Ather Grid charging.",
        },
        {
            "model_name": "Ola S1 Pro",
            "variant": "Gen 2 4 kWh",
            "category": "Electric Scooter",
            "ex_showroom_price": 134999.0,
            "range_km": 195,
            "battery_kwh": 4.0,
            "top_speed_kmph": 120,
            "charging_time_hrs": 6.5,
            "description": "Long-range city electric scooter with cruise control, MoveOS smart dashboard, and 34L boot space.",
        },
        {
            "model_name": "TVS iQube ST",
            "variant": "3.4 kWh",
            "category": "Electric Scooter",
            "ex_showroom_price": 138000.0,
            "range_km": 100,
            "battery_kwh": 3.4,
            "top_speed_kmph": 78,
            "charging_time_hrs": 4.0,
            "description": "Family-friendly connected electric scooter with comfortable ergonomics and reliable service network.",
        },
        {
            "model_name": "Bajaj Chetak Premium",
            "variant": "3.2 kWh TecPac",
            "category": "Electric Scooter",
            "ex_showroom_price": 147000.0,
            "range_km": 127,
            "battery_kwh": 3.2,
            "top_speed_kmph": 73,
            "charging_time_hrs": 4.5,
            "description": "Metal-body classic electric scooter with IP67 water resistance and hill-hold assist.",
        },
        {
            "model_name": "Tata Tiago.ev",
            "variant": "XZ+ Tech LUX LR",
            "category": "Electric Hatchback",
            "ex_showroom_price": 1149000.0,
            "range_km": 315,
            "battery_kwh": 24.0,
            "top_speed_kmph": 120,
            "charging_time_hrs": 3.6,
            "description": "Compact urban electric car with DC fast charging, multi-mode regen, and connected ZConnect app.",
        },
    ]

    vehicle_map: dict[str, Vehicle] = {}
    for v_data in vehicles_data:
        v = db.query(Vehicle).filter(Vehicle.model_name == v_data["model_name"]).first()
        if not v:
            v = Vehicle(**v_data)
            db.add(v)
            db.flush()
        vehicle_map[v.model_name] = v

    inventory_data = [
        ("Ather 450X", "DEMO-ATH-01", "Lunar Grey", "DEMO", "AVAILABLE", "Bengaluru Indiranagar Hub", ["10:00 AM", "11:30 AM", "03:00 PM", "05:00 PM"]),
        ("Ather 450X", "SALE-ATH-02", "Space Black", "SALE", "AVAILABLE", "Bengaluru Indiranagar Hub", []),
        ("Ola S1 Pro", "DEMO-OLA-01", "Stellar Blue", "DEMO", "AVAILABLE", "Bengaluru Indiranagar Hub", ["10:30 AM", "02:00 PM", "04:30 PM"]),
        ("TVS iQube ST", "DEMO-TVS-01", "Copper Bronze", "DEMO", "AVAILABLE", "Bengaluru Indiranagar Hub", ["11:00 AM", "01:00 PM", "04:00 PM"]),
        ("Bajaj Chetak Premium", "DEMO-CHTK-01", "Brooklyn Black", "DEMO", "MAINTENANCE", "Bengaluru Indiranagar Hub", []),
        ("Tata Tiago.ev", "DEMO-TIAGO-01", "Teal Blue", "DEMO", "BOOKED", "Bengaluru Indiranagar Hub", []),
        ("Tata Tiago.ev", "SALE-TIAGO-02", "Pristine White", "SALE", "AVAILABLE", "Bengaluru Indiranagar Hub", []),
    ]
    for model_name, code, color, unit_type, status, loc, slots in inventory_data:
        existing = db.query(VehicleInventory).filter(VehicleInventory.vin_or_unit_code == code).first()
        if not existing:
            db.add(
                VehicleInventory(
                    vehicle_id=vehicle_map[model_name].id,
                    vin_or_unit_code=code,
                    color=color,
                    unit_type=unit_type,
                    status=status,
                    showroom_location=loc,
                    available_slots=json.dumps(slots),
                )
            )

    customers_data = [
        # Scenario 1: High-intent customer
        {
            "customer_code": "EV-1001",
            "full_name": "Rohan Kulkarni",
            "phone": "+91-9845011001",
            "email": "rohan.kulkarni@example.in",
            "lead_source": "Showroom Visit",
            "preferred_model": "Ather 450X",
            "budget": 140000.0,
            "purchase_timeline": "7 days",
            "financing_required": True,
            "test_ride_required": True,
            "interest_notes": "Looking for daily Indiranagar-to-Whitefield commute. Needs EMI estimate and test ride tomorrow.",
            "lead_priority": "HIGH",
            "priority_explanation": "Immediate 7-day timeline, ₹1,40,000 budget aligned with Ather 450X/Ola S1 Pro, requested both financing and test ride.",
            "lead_stage": "QUALIFIED",
            "next_followup_date": today_str,
            "consent_status": "OPTED_IN",
        },
        # Scenario 2: Customer just exploring
        {
            "customer_code": "EV-1002",
            "full_name": "Ananya Iyer",
            "phone": "+91-9845011002",
            "email": "ananya.iyer@example.in",
            "lead_source": "Website",
            "preferred_model": "TVS iQube ST",
            "budget": None,
            "purchase_timeline": None,
            "financing_required": False,
            "test_ride_required": False,
            "interest_notes": "Comparing Ather 450X, Ola S1 Pro, and TVS iQube ST range and charging times. No fixed timeline.",
            "lead_priority": "LOW",
            "priority_explanation": "Exploratory stage without fixed budget or timeline; comparing multiple EV models.",
            "lead_stage": "NEW",
            "next_followup_date": next_week_str,
            "consent_status": "OPTED_IN",
        },
        # Scenario 3: Test-ride unavailable
        {
            "customer_code": "EV-1003",
            "full_name": "Vikramaditya Nair",
            "phone": "+91-9845011003",
            "email": "vikram.nair@example.in",
            "lead_source": "Phone Call",
            "preferred_model": "Bajaj Chetak Premium",
            "budget": 150000.0,
            "purchase_timeline": "15 days",
            "financing_required": False,
            "test_ride_required": True,
            "interest_notes": "Specifically requested a test ride of Bajaj Chetak Premium tomorrow at 11:00 AM.",
            "lead_priority": "HIGH",
            "priority_explanation": "Strong budget fit (₹1,50,000), 15-day purchase timeline, and active test-ride request.",
            "lead_stage": "TEST_RIDE",
            "next_followup_date": tomorrow_str,
            "consent_status": "OPTED_IN",
        },
        # Scenario 4: Incomplete customer information
        {
            "customer_code": "EV-1004",
            "full_name": "Sneha Deshmukh",
            "phone": "+91-9845011004",
            "email": "sneha.deshmukh@example.in",
            "lead_source": "Website",
            "preferred_model": "Ola S1 Pro",
            "budget": None,
            "purchase_timeline": None,
            "financing_required": None,
            "test_ride_required": None,
            "interest_notes": "Submitted web enquiry for Ola S1 Pro brochure. Missing budget, timeline, and financing preferences.",
            "lead_priority": "MEDIUM",
            "priority_explanation": "Specific model interest (Ola S1 Pro) but missing budget, timeline, and financing details.",
            "lead_stage": "NEW",
            "next_followup_date": tomorrow_str,
            "consent_status": "OPTED_IN",
        },
        # Scenario 5: Customer not interested
        {
            "customer_code": "EV-1005",
            "full_name": "Karthik Subramanian",
            "phone": "+91-9845011005",
            "email": "karthik.s@example.in",
            "lead_source": "Partner Referral",
            "preferred_model": "Ather 450X",
            "budget": 130000.0,
            "purchase_timeline": "Deferred",
            "financing_required": False,
            "test_ride_required": False,
            "interest_notes": "Customer stated they bought a petrol scooter elsewhere and asked not to be contacted again.",
            "lead_priority": "LOW",
            "priority_explanation": "Customer declined further communication and purchased an alternative vehicle.",
            "lead_stage": "DO_NOT_CONTACT",
            "next_followup_date": None,
            "consent_status": "DO_NOT_CONTACT",
        },
        {
            "customer_code": "EV-1006",
            "full_name": "Priya Menon",
            "phone": "+91-9845011006",
            "email": "priya.menon@example.in",
            "lead_source": "Showroom Visit",
            "preferred_model": "Tata Tiago.ev",
            "budget": 1200000.0,
            "purchase_timeline": "10 days",
            "financing_required": True,
            "test_ride_required": True,
            "interest_notes": "Family second car. Wants 60-month EMI plan and weekend test drive.",
            "lead_priority": "HIGH",
            "priority_explanation": "Budget ₹12,00,000 matches Tata Tiago.ev, 10-day timeline, financing and test ride needed.",
            "lead_stage": "FINANCE",
            "next_followup_date": today_str,
            "consent_status": "OPTED_IN",
        },
        {
            "customer_code": "EV-1007",
            "full_name": "Arjun Malhotra",
            "phone": "+91-9845011007",
            "email": "arjun.malhotra@example.in",
            "lead_source": "Website",
            "preferred_model": "Ola S1 Pro",
            "budget": 140000.0,
            "purchase_timeline": "30 days",
            "financing_required": True,
            "test_ride_required": True,
            "interest_notes": "Interested in Stellar Blue Ola S1 Pro. Comparing home charger installation.",
            "lead_priority": "MEDIUM",
            "priority_explanation": "30-day timeline with matching ₹1,40,000 budget and active test-ride interest.",
            "lead_stage": "CONTACTED",
            "next_followup_date": tomorrow_str,
            "consent_status": "OPTED_IN",
        },
        {
            "customer_code": "EV-1008",
            "full_name": "Meera Joshi",
            "phone": "+91-9845011008",
            "email": "meera.joshi@example.in",
            "lead_source": "WhatsApp",
            "preferred_model": "TVS iQube ST",
            "budget": 135000.0,
            "purchase_timeline": "14 days",
            "financing_required": False,
            "test_ride_required": True,
            "interest_notes": "Cash buyer looking for quick delivery before festival weekend.",
            "lead_priority": "HIGH",
            "priority_explanation": "Ready cash budget ₹1,35,000 and 14-day timeline.",
            "lead_stage": "TEST_RIDE",
            "next_followup_date": today_str,
            "consent_status": "OPTED_IN",
        },
        {
            "customer_code": "EV-1009",
            "full_name": "Siddharth Rao",
            "phone": "+91-9845011009",
            "email": "siddharth.rao@example.in",
            "lead_source": "Phone Call",
            "preferred_model": "Ather 450X",
            "budget": 150000.0,
            "purchase_timeline": "5 days",
            "financing_required": True,
            "test_ride_required": False,
            "interest_notes": "Already rode a friend's Ather 450X; needs loan quote with ₹30,000 down payment.",
            "lead_priority": "HIGH",
            "priority_explanation": "5-day urgent purchase timeline and clear down-payment plan.",
            "lead_stage": "FINANCE",
            "next_followup_date": today_str,
            "consent_status": "OPTED_IN",
        },
        {
            "customer_code": "EV-1010",
            "full_name": "Divya Krishnan",
            "phone": "+91-9845011010",
            "email": "divya.krishnan@example.in",
            "lead_source": "Website",
            "preferred_model": "Bajaj Chetak Premium",
            "budget": 145000.0,
            "purchase_timeline": "45 days",
            "financing_required": False,
            "test_ride_required": True,
            "interest_notes": "Likes metal body build. Plans to buy next month.",
            "lead_priority": "MEDIUM",
            "priority_explanation": "45-day timeline with matching budget.",
            "lead_stage": "CONTACTED",
            "next_followup_date": next_week_str,
            "consent_status": "OPTED_IN",
        },
        {
            "customer_code": "EV-1011",
            "full_name": "Nikhil Verma",
            "phone": "+91-9845011011",
            "email": "nikhil.verma@example.in",
            "lead_source": "Showroom Visit",
            "preferred_model": "Tata Tiago.ev",
            "budget": 1150000.0,
            "purchase_timeline": "60 days",
            "financing_required": True,
            "test_ride_required": False,
            "interest_notes": "Evaluating EV vs CNG for daily 60 km commute.",
            "lead_priority": "MEDIUM",
            "priority_explanation": "60-day timeline and active commute cost evaluation.",
            "lead_stage": "QUALIFIED",
            "next_followup_date": next_week_str,
            "consent_status": "OPTED_IN",
        },
        {
            "customer_code": "EV-1012",
            "full_name": "Pooja Chatterjee",
            "phone": "+91-9845011012",
            "email": "pooja.c@example.in",
            "lead_source": "Partner Referral",
            "preferred_model": "TVS iQube ST",
            "budget": 130000.0,
            "purchase_timeline": "90 days",
            "financing_required": True,
            "test_ride_required": False,
            "interest_notes": "Waiting for apartment society EV charging approval.",
            "lead_priority": "LOW",
            "priority_explanation": "Long 90-day timeline dependent on society charging approval.",
            "lead_stage": "NEW",
            "next_followup_date": next_week_str,
            "consent_status": "OPTED_IN",
        },
        {
            "customer_code": "EV-1013",
            "full_name": "Harshvardhan Patel",
            "phone": "+91-9845011013",
            "email": "harsh.patel@example.in",
            "lead_source": "Showroom Visit",
            "preferred_model": "Ather 450X",
            "budget": 148000.0,
            "purchase_timeline": "Completed",
            "financing_required": False,
            "test_ride_required": True,
            "interest_notes": "Booked Space Black Ather 450X after test ride.",
            "lead_priority": "HIGH",
            "priority_explanation": "Converted buyer; booking completed.",
            "lead_stage": "CLOSED_WON",
            "next_followup_date": None,
            "consent_status": "OPTED_IN",
        },
        {
            "customer_code": "EV-1014",
            "full_name": "Neha Gupta",
            "phone": "+91-9845011014",
            "email": "neha.gupta@example.in",
            "lead_source": "WhatsApp",
            "preferred_model": "Ola S1 Pro",
            "budget": 125000.0,
            "purchase_timeline": "20 days",
            "financing_required": True,
            "test_ride_required": True,
            "interest_notes": "Asked about exchange bonus on 2018 Honda Activa.",
            "lead_priority": "MEDIUM",
            "priority_explanation": "20-day timeline, slightly tight budget seeking exchange bonus.",
            "lead_stage": "CONTACTED",
            "next_followup_date": tomorrow_str,
            "consent_status": "OPTED_IN",
        },
        {
            "customer_code": "EV-1015",
            "full_name": "Aditya Sengupta",
            "phone": "+91-9845011015",
            "email": "aditya.s@example.in",
            "lead_source": "Website",
            "preferred_model": None,
            "budget": 100000.0,
            "purchase_timeline": "90+ days",
            "financing_required": False,
            "test_ride_required": False,
            "interest_notes": "Entry-level EV enquiry; budget below current showroom models.",
            "lead_priority": "LOW",
            "priority_explanation": "Low budget (₹1,00,000) and distant 90+ day timeline.",
            "lead_stage": "NEW",
            "next_followup_date": next_week_str,
            "consent_status": "OPTED_IN",
        },
    ]

    customer_map: dict[str, Customer] = {}
    for idx, c_data in enumerate(customers_data):
        existing = db.query(Customer).filter(Customer.customer_code == c_data["customer_code"]).first()
        if not existing:
            c = Customer(**c_data, last_interaction_at=now - timedelta(hours=idx * 6 + 2))
            db.add(c)
            db.flush()
            customer_map[c.customer_code] = c
        else:
            customer_map[existing.customer_code] = existing

    # Seed interactions if none exist
    if db.query(Interaction).count() == 0:
        interactions = [
            Interaction(customer_id=customer_map["EV-1001"].id, channel="SHOWROOM", direction="INBOUND", summary="Visited Indiranagar hub, enquired about Ather 450X on-road price and EMI.", outcome="INTERESTED", created_by="Aarav Sharma"),
            Interaction(customer_id=customer_map["EV-1002"].id, channel="WEBSITE", direction="INBOUND", summary="Downloaded EV comparison brochure for TVS iQube ST and Ather 450X.", outcome="EXPLORING", created_by="Web Form"),
            Interaction(customer_id=customer_map["EV-1003"].id, channel="PHONE", direction="INBOUND", summary="Called dealership requesting Bajaj Chetak Premium test ride for tomorrow.", outcome="TEST_RIDE_REQUESTED", created_by="Front Desk"),
            Interaction(customer_id=customer_map["EV-1005"].id, channel="PHONE", direction="OUTBOUND", summary="Customer informed they purchased a petrol scooter and requested Do Not Contact.", outcome="DO_NOT_CONTACT", created_by="EV Sales Intelligence Agent"),
            Interaction(customer_id=customer_map["EV-1006"].id, channel="SHOWROOM", direction="INBOUND", summary="Discussed Tata Tiago.ev 24 kWh battery warranty and 5-year financing.", outcome="FINANCE_INTEREST", created_by="Priya Nair"),
            Interaction(customer_id=customer_map["EV-1013"].id, channel="SHOWROOM", direction="INBOUND", summary="Completed test ride and paid booking amount for Ather 450X Space Black.", outcome="BOOKED", created_by="Aarav Sharma"),
        ]
        db.add_all(interactions)

    # Seed follow-up tasks if none exist
    if db.query(FollowupTask).count() == 0:
        tasks = [
            FollowupTask(customer_id=customer_map["EV-1001"].id, task_description="Share Ather 450X EMI breakdown and confirm tomorrow's test ride slot.", due_date=today_str, priority="HIGH", status="PENDING", assigned_employee="Aarav Sharma (EV Advisor)", idempotency_key="seed-fu-1001"),
            FollowupTask(customer_id=customer_map["EV-1006"].id, task_description="Collect PAN & salary slips for Tata Tiago.ev indicative finance quote.", due_date=today_str, priority="HIGH", status="PENDING", assigned_employee="Riya Kapoor (Finance Desk)", idempotency_key="seed-fu-1006"),
            FollowupTask(customer_id=customer_map["EV-1007"].id, task_description="Send Ola S1 Pro home charger installation checklist.", due_date=yesterday_str, priority="MEDIUM", status="OVERDUE", assigned_employee="Aarav Sharma (EV Advisor)", idempotency_key="seed-fu-1007"),
            FollowupTask(customer_id=customer_map["EV-1008"].id, task_description="Confirm TVS iQube ST Copper Bronze delivery timeline.", due_date=today_str, priority="HIGH", status="PENDING", assigned_employee="Aarav Sharma (EV Advisor)", idempotency_key="seed-fu-1008"),
            FollowupTask(customer_id=customer_map["EV-1013"].id, task_description="Post-booking welcome call and delivery checklist.", due_date=yesterday_str, priority="HIGH", status="COMPLETED", assigned_employee="Aarav Sharma (EV Advisor)", idempotency_key="seed-fu-1013"),
            FollowupTask(customer_id=customer_map["EV-1002"].id, task_description="Check in after 7 days to see if customer narrowed down EV choice.", due_date=next_week_str, priority="LOW", status="PENDING", assigned_employee="Aarav Sharma (EV Advisor)", idempotency_key="seed-fu-1002"),
        ]
        db.add_all(tasks)

    # Seed test rides if none exist
    if db.query(TestRideBooking).count() == 0:
        rides = [
            TestRideBooking(customer_id=customer_map["EV-1008"].id, vehicle_model="TVS iQube ST", booking_date=tomorrow_str, booking_time="11:00 AM", status="CONFIRMED", notes="Confirmed for Copper Bronze demo unit.", idempotency_key="seed-tr-1008"),
            TestRideBooking(customer_id=customer_map["EV-1013"].id, vehicle_model="Ather 450X", booking_date=yesterday_str, booking_time="03:00 PM", status="COMPLETED", notes="Customer loved Warp mode.", idempotency_key="seed-tr-1013"),
        ]
        db.add_all(rides)

    # Seed finance enquiries if none exist
    if db.query(FinanceEnquiry).count() == 0:
        finances = [
            FinanceEnquiry(
                customer_id=customer_map["EV-1009"].id,
                vehicle_model="Ather 450X",
                vehicle_price=145000.0,
                down_payment=30000.0,
                loan_amount=115000.0,
                tenure_months=36,
                interest_rate=9.5,
                estimated_emi=3684.0,
                missing_documents=json.dumps(["Aadhaar Card", "PAN Card", "Last 3 Months Bank Statement"]),
                status="ESTIMATE_SHARED",
                idempotency_key="seed-fin-1009",
            ),
            FinanceEnquiry(
                customer_id=customer_map["EV-1006"].id,
                vehicle_model="Tata Tiago.ev",
                vehicle_price=1149000.0,
                down_payment=200000.0,
                loan_amount=949000.0,
                tenure_months=60,
                interest_rate=9.25,
                estimated_emi=19815.0,
                missing_documents=json.dumps(["PAN Card", "Latest Form 16 / ITR"]),
                status="DOCS_PENDING",
                idempotency_key="seed-fin-1006",
            ),
        ]
        db.add_all(finances)

    # Seed initial agent execution log & approval if none exist
    if db.query(AgentExecutionLog).count() == 0:
        db.add(
            AgentExecutionLog(
                run_id="seed-run-1009",
                customer_id=customer_map["EV-1009"].id,
                mode="FALLBACK",
                observation_summary="Observed high-intent enquiry from Siddharth Rao for Ather 450X with 5-day timeline and ₹30,000 down payment.",
                customer_context=json.dumps({"budget": 150000, "timeline": "5 days", "financing_required": True}),
                decision_explanation="Customer is ready to buy within 5 days and needs financing. Prioritised HIGH, calculated indicative EMI, and queued WhatsApp summary for human approval.",
                selected_tools=json.dumps(["get_customer_details", "calculate_lead_priority", "calculate_emi", "verify_action_status"]),
                tool_arguments=json.dumps([{"customer_id": customer_map["EV-1009"].id}]),
                execution_results=json.dumps([{"tool": "calculate_emi", "status": "SUCCESS", "estimated_emi": 3684.0}]),
                verification_status="VERIFIED",
                final_outcome="Lead prioritised HIGH, indicative EMI ₹3,684/mo recorded, external WhatsApp quote awaiting human approval.",
            )
        )

    if db.query(ActionApproval).count() == 0:
        db.add(
            ActionApproval(
                customer_id=customer_map["EV-1009"].id,
                run_id="seed-run-1009",
                action_type="WHATSAPP_MESSAGE",
                payload=json.dumps({
                    "recipient": "+91-9845011009",
                    "message": "Hi Siddharth, your indicative EMI estimate for Ather 450X (₹30,000 down payment, 36 months @ 9.5%) is ~₹3,684/month. Reply to proceed with document verification.",
                }),
                reason="External WhatsApp communication requires human sales advisor approval before sending.",
                status="PENDING",
            )
        )

    if db.query(AgentMemory).count() == 0:
        db.add(
            AgentMemory(
                customer_id=customer_map["EV-1009"].id,
                memory_key="preferred_finance_plan",
                memory_value="₹30,000 down payment, 36-month tenure, already completed informal test ride.",
            )
        )

    # Seed Admin & Employee accounts
    default_users = [
        ("admin", "admin123", "Vikram Malhotra", "ADMIN", "Dealership Principal / Admin"),
        ("employee", "emp123", "Aarav Sharma", "EMPLOYEE", "EV Sales Advisor"),
        ("riya", "emp123", "Riya Kapoor", "EMPLOYEE", "Finance & Test-Ride Advisor"),
    ]
    for uname, pwd, fname, role, desig in default_users:
        if not db.query(User).filter(User.username == uname).first():
            db.add(
                User(
                    username=uname,
                    password_hash=hash_password(pwd),
                    full_name=fname,
                    role=role,
                    designation=desig,
                    is_active=True,
                )
            )

    db.commit()
    return {
        "customers": db.query(Customer).count(),
        "vehicles": db.query(Vehicle).count(),
        "inventory": db.query(VehicleInventory).count(),
        "followups": db.query(FollowupTask).count(),
    }
