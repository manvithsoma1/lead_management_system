from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship
from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    customer_code = Column(String(32), unique=True, nullable=False, index=True)
    sl_no = Column(Integer, nullable=True)
    external_lead_id = Column(String(64), nullable=True)
    full_name = Column(String(120), nullable=False)
    phone = Column(String(32), nullable=False, unique=True)
    email = Column(String(120), nullable=True)
    state = Column(String(64), nullable=True)
    city = Column(String(64), nullable=True)
    focused_city = Column(String(64), nullable=True)
    pin_code = Column(String(16), nullable=True)
    dealer = Column(String(120), nullable=True)
    assigned_to = Column(String(120), nullable=True)
    lead_source = Column(String(64), nullable=False, default="Website")
    preferred_model = Column(String(120), nullable=True)
    vehicle_quantity = Column(Integer, nullable=True, default=1)
    lead_managers = Column(String(120), nullable=True)
    lead_status = Column(String(64), nullable=True)
    budget = Column(Float, nullable=True)
    purchase_timeline = Column(String(64), nullable=True)
    followup_required = Column(Boolean, nullable=True)
    followup_next_status = Column(String(120), nullable=True)
    financing_required = Column(Boolean, nullable=True)
    finance_status1 = Column(String(120), nullable=True)
    finance_status2 = Column(String(120), nullable=True)
    finance_status3 = Column(String(120), nullable=True)
    test_ride_required = Column(Boolean, nullable=True)
    demo_scheduled_date = Column(String(32), nullable=True)
    demo_status1 = Column(String(120), nullable=True)
    demo_status2 = Column(String(120), nullable=True)
    exchange_needed = Column(Boolean, nullable=True)
    exchange_status1 = Column(String(120), nullable=True)
    sales_closure = Column(String(64), nullable=True)
    sales_closure_status1 = Column(String(120), nullable=True)
    not_interested_next_status = Column(String(120), nullable=True)
    not_connected_next_status = Column(String(120), nullable=True)
    blocker_reason = Column(Text, nullable=True)
    interest_notes = Column(Text, nullable=True)
    lead_priority = Column(String(16), nullable=False, default="MEDIUM")  # HIGH, MEDIUM, LOW
    priority_explanation = Column(Text, nullable=True)
    lead_stage = Column(String(64), nullable=False, default="NEW")
    last_interaction_at = Column(DateTime(timezone=True), nullable=True)
    next_followup_date = Column(String(32), nullable=True)
    lead_created_str = Column(String(64), nullable=True)
    lead_created_month = Column(String(32), nullable=True)
    last_modified_str = Column(String(64), nullable=True)
    last_modified_by = Column(String(120), nullable=True)
    consent_status = Column(String(32), nullable=False, default="OPTED_IN")  # OPTED_IN, DO_NOT_CONTACT
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    interactions = relationship("Interaction", back_populates="customer", cascade="all, delete-orphan")
    followups = relationship("FollowupTask", back_populates="customer", cascade="all, delete-orphan")
    test_rides = relationship("TestRideBooking", back_populates="customer", cascade="all, delete-orphan")
    finance_enquiries = relationship("FinanceEnquiry", back_populates="customer", cascade="all, delete-orphan")
    conversation_summaries = relationship("ConversationSummary", back_populates="customer", cascade="all, delete-orphan")
    execution_logs = relationship("AgentExecutionLog", back_populates="customer", cascade="all, delete-orphan")
    memories = relationship("AgentMemory", back_populates="customer", cascade="all, delete-orphan")
    approvals = relationship("ActionApproval", back_populates="customer", cascade="all, delete-orphan")


class Vehicle(Base):
    __tablename__ = "vehicles"

    id = Column(Integer, primary_key=True, index=True)
    model_name = Column(String(120), nullable=False, unique=True)
    variant = Column(String(120), nullable=False)
    category = Column(String(64), nullable=False, default="Electric Scooter")
    ex_showroom_price = Column(Float, nullable=False)
    range_km = Column(Integer, nullable=False)
    battery_kwh = Column(Float, nullable=False)
    top_speed_kmph = Column(Integer, nullable=False)
    charging_time_hrs = Column(Float, nullable=False)
    description = Column(Text, nullable=True)

    inventory_items = relationship("VehicleInventory", back_populates="vehicle", cascade="all, delete-orphan")


class VehicleInventory(Base):
    __tablename__ = "vehicle_inventory"

    id = Column(Integer, primary_key=True, index=True)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id"), nullable=False)
    vin_or_unit_code = Column(String(64), unique=True, nullable=False)
    color = Column(String(64), nullable=False)
    unit_type = Column(String(32), nullable=False, default="DEMO")  # DEMO, SALE
    status = Column(String(32), nullable=False, default="AVAILABLE")  # AVAILABLE, BOOKED, MAINTENANCE
    showroom_location = Column(String(120), nullable=False, default="Bengaluru Indiranagar Hub")
    available_slots = Column(Text, nullable=True)  # JSON list of time slots

    vehicle = relationship("Vehicle", back_populates="inventory_items")


class Interaction(Base):
    __tablename__ = "interactions"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    channel = Column(String(32), nullable=False)  # VOICE_AI, PHONE, SHOWROOM, WEBSITE, WHATSAPP, EMAIL
    direction = Column(String(16), nullable=False, default="INBOUND")
    summary = Column(Text, nullable=False)
    outcome = Column(String(64), nullable=True)
    created_by = Column(String(64), nullable=False, default="EV Sales Intelligence Agent")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="interactions")


class ConversationSummary(Base):
    __tablename__ = "conversation_summaries"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    session_id = Column(String(64), unique=True, nullable=False)
    transcript = Column(Text, nullable=False)  # JSON list of turns
    extracted_data = Column(Text, nullable=True)  # JSON dict of extracted fields
    summary_text = Column(Text, nullable=False)
    next_best_action = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="conversation_summaries")


class FollowupTask(Base):
    __tablename__ = "followup_tasks"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    task_description = Column(Text, nullable=False)
    due_date = Column(String(32), nullable=False)
    priority = Column(String(16), nullable=False, default="MEDIUM")
    status = Column(String(32), nullable=False, default="PENDING")  # PENDING, COMPLETED, OVERDUE, CANCELLED
    assigned_employee = Column(String(80), nullable=False, default="Aarav Sharma (EV Advisor)")
    idempotency_key = Column(String(128), unique=True, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="followups")


class TestRideBooking(Base):
    __tablename__ = "test_ride_bookings"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    vehicle_model = Column(String(120), nullable=False)
    booking_date = Column(String(32), nullable=False)
    booking_time = Column(String(32), nullable=False)
    status = Column(String(32), nullable=False, default="REQUESTED")  # REQUESTED, CONFIRMED, COMPLETED, CANCELLED, RESCHEDULE_SUGGESTED
    notes = Column(Text, nullable=True)
    idempotency_key = Column(String(128), unique=True, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="test_rides")


class FinanceEnquiry(Base):
    __tablename__ = "finance_enquiries"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    vehicle_model = Column(String(120), nullable=False)
    vehicle_price = Column(Float, nullable=False)
    down_payment = Column(Float, nullable=False)
    loan_amount = Column(Float, nullable=False)
    tenure_months = Column(Integer, nullable=False, default=36)
    interest_rate = Column(Float, nullable=False, default=9.5)
    estimated_emi = Column(Float, nullable=False)
    missing_documents = Column(Text, nullable=True)  # JSON list
    status = Column(String(32), nullable=False, default="ESTIMATE_SHARED")  # ESTIMATE_SHARED, DOCS_PENDING, SUBMITTED
    idempotency_key = Column(String(128), unique=True, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="finance_enquiries")


class AgentExecutionLog(Base):
    __tablename__ = "agent_execution_logs"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(String(64), nullable=False, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    mode = Column(String(32), nullable=False, default="LLM")  # LLM or FALLBACK
    observation_summary = Column(Text, nullable=False)
    customer_context = Column(Text, nullable=False)
    decision_explanation = Column(Text, nullable=False)
    selected_tools = Column(Text, nullable=False)  # JSON list
    tool_arguments = Column(Text, nullable=False)  # JSON dict/list
    execution_results = Column(Text, nullable=False)  # JSON list
    verification_status = Column(String(32), nullable=False, default="VERIFIED")  # VERIFIED, PARTIAL, FAILED, PAUSED
    final_outcome = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="execution_logs")


class AgentMemory(Base):
    __tablename__ = "agent_memory"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    memory_key = Column(String(64), nullable=False)
    memory_value = Column(Text, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="memories")


class ActionApproval(Base):
    __tablename__ = "action_approvals"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    run_id = Column(String(64), nullable=True)
    action_type = Column(String(64), nullable=False)  # WHATSAPP_MESSAGE, EXTERNAL_EMAIL, OUTBOUND_CALL, BINDING_BOOKING, FINANCIAL_COMMITMENT
    payload = Column(Text, nullable=False)  # JSON payload
    reason = Column(Text, nullable=False)
    status = Column(String(32), nullable=False, default="PENDING")  # PENDING, APPROVED, REJECTED
    reviewed_by = Column(String(80), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    customer = relationship("Customer", back_populates="approvals")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    password_hash = Column(String(256), nullable=False)
    full_name = Column(String(120), nullable=False)
    role = Column(String(16), nullable=False, default="EMPLOYEE")  # ADMIN or EMPLOYEE
    designation = Column(String(80), nullable=False, default="EV Sales Advisor")
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class OutboundCallLog(Base):
    __tablename__ = "outbound_call_logs"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    provider_call_id = Column(String(128), unique=True, nullable=False, index=True)
    mode = Column(String(32), nullable=False, default="SIMULATED")  # LIVE_BOLNA_EXOTEL or SIMULATED
    recipient_phone = Column(String(32), nullable=False)
    status = Column(String(32), nullable=False, default="QUEUED")  # QUEUED, RINGING, IN_PROGRESS, COMPLETED, FAILED
    duration_seconds = Column(Integer, nullable=True)
    transcript = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)
    extracted_data = Column(Text, nullable=True)  # JSON dict
    followup_task_id = Column(Integer, nullable=True)
    verification_status = Column(String(32), nullable=False, default="PENDING")  # PENDING, VERIFIED, FAILED
    error_message = Column(Text, nullable=True)
    idempotency_key = Column(String(128), unique=True, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    customer = relationship("Customer")
