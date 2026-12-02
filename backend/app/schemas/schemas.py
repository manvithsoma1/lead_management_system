from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class CustomerBase(BaseModel):
    sl_no: Optional[int] = None
    external_lead_id: Optional[str] = None
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=5, max_length=32)
    email: Optional[str] = None
    state: Optional[str] = None
    city: Optional[str] = None
    focused_city: Optional[str] = None
    pin_code: Optional[str] = None
    dealer: Optional[str] = None
    assigned_to: Optional[str] = None
    lead_source: str = "Website"
    preferred_model: Optional[str] = None
    vehicle_quantity: Optional[int] = 1
    lead_managers: Optional[str] = None
    lead_status: Optional[str] = None
    budget: Optional[float] = None
    purchase_timeline: Optional[str] = None
    followup_required: Optional[bool] = None
    followup_next_status: Optional[str] = None
    financing_required: Optional[bool] = None
    finance_status1: Optional[str] = None
    finance_status2: Optional[str] = None
    finance_status3: Optional[str] = None
    test_ride_required: Optional[bool] = None
    demo_scheduled_date: Optional[str] = None
    demo_status1: Optional[str] = None
    demo_status2: Optional[str] = None
    exchange_needed: Optional[bool] = None
    exchange_status1: Optional[str] = None
    sales_closure: Optional[str] = None
    sales_closure_status1: Optional[str] = None
    not_interested_next_status: Optional[str] = None
    not_connected_next_status: Optional[str] = None
    blocker_reason: Optional[str] = None
    interest_notes: Optional[str] = None
    lead_priority: str = "MEDIUM"
    lead_stage: str = "NEW"
    next_followup_date: Optional[str] = None
    lead_created_str: Optional[str] = None
    lead_created_month: Optional[str] = None
    last_modified_str: Optional[str] = None
    last_modified_by: Optional[str] = None
    consent_status: str = "OPTED_IN"


class CustomerCreate(CustomerBase):
    pass


class CustomerUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    lead_source: Optional[str] = None
    preferred_model: Optional[str] = None
    budget: Optional[float] = None
    purchase_timeline: Optional[str] = None
    financing_required: Optional[bool] = None
    test_ride_required: Optional[bool] = None
    interest_notes: Optional[str] = None
    lead_priority: Optional[str] = None
    priority_explanation: Optional[str] = None
    lead_stage: Optional[str] = None
    next_followup_date: Optional[str] = None
    consent_status: Optional[str] = None


class InteractionOut(BaseModel):
    id: int
    customer_id: int
    channel: str
    direction: str
    summary: str
    outcome: Optional[str] = None
    created_by: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CustomerOut(CustomerBase):
    id: int
    customer_code: str
    priority_explanation: Optional[str] = None
    last_interaction_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class CustomerDetailOut(CustomerOut):
    interactions: list[InteractionOut] = []


class FollowupCreate(BaseModel):
    customer_id: int
    task_description: str
    due_date: str
    priority: str = "MEDIUM"
    assigned_employee: str = "Aarav Sharma (EV Advisor)"


class FollowupUpdate(BaseModel):
    status: Optional[str] = None
    due_date: Optional[str] = None
    task_description: Optional[str] = None
    priority: Optional[str] = None
    assigned_employee: Optional[str] = None


class TestRideCreate(BaseModel):
    customer_id: int
    vehicle_model: str
    booking_date: str
    booking_time: str
    notes: Optional[str] = None


class TestRideUpdate(BaseModel):
    status: Optional[str] = None
    booking_date: Optional[str] = None
    booking_time: Optional[str] = None
    notes: Optional[str] = None


class FinanceCalcRequest(BaseModel):
    customer_id: int
    vehicle_model: str
    down_payment: float = 25000.0
    tenure_months: int = 36
    interest_rate: Optional[float] = None


class AgentAnalyzeRequest(BaseModel):
    customer_id: int
    enquiry_text: Optional[str] = None
    scenario_key: Optional[str] = None


class ApprovalDecisionRequest(BaseModel):
    reviewed_by: str = "Sales Manager"
    notes: Optional[str] = None


class VoiceTurnRequest(BaseModel):
    session_id: str
    customer_id: Optional[int] = None
    user_message: str
    history: list[dict[str, str]] = []


class VoiceCompleteRequest(BaseModel):
    session_id: str
    customer_id: Optional[int] = None
    transcript: list[dict[str, str]]


class SettingsUpdateRequest(BaseModel):
    finance_default_interest_rate: Optional[float] = None
    openai_model: Optional[str] = None


class LoginRequest(BaseModel):
    username: str
    password: str


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=64)
    password: str = Field(..., min_length=4, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    role: str = "EMPLOYEE"
    designation: str = "EV Sales Advisor"


class UserOut(BaseModel):
    id: int
    username: str
    full_name: str
    role: str
    designation: str
    is_active: bool

    model_config = {"from_attributes": True}


class VehicleCreateRequest(BaseModel):
    model_name: str = Field(..., min_length=2, max_length=120)
    variant: str = "Standard"
    category: str = "Electric Scooter"
    ex_showroom_price: float = Field(..., gt=0)
    range_km: int = 120
    battery_kwh: float = 3.5
    top_speed_kmph: int = 85
    charging_time_hrs: float = 4.5
    description: Optional[str] = None
    demo_available: bool = True


class OutboundCallInitiateRequest(BaseModel):
    customer_id: int
    recipient_phone: Optional[str] = None
    confirm_call: bool = False


class SimulatedCallCompleteRequest(BaseModel):
    duration_seconds: int = 94
    transcript: Optional[str] = None
