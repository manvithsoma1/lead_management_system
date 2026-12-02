import json
import re
import time
from datetime import datetime, timezone
from typing import Any, Optional
from openai import OpenAI
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.db_models import ConversationSummary, Customer, Interaction
from app.services.tools import agent_tools


def _extract_structured_from_text(
    text: str,
    existing: Optional[Customer] = None,
    last_assistant_msg: str = "",
) -> dict[str, Any]:
    """Extract structured EV sales fields (name, interest, model, budget, timeline, EMI, test ride) from user text."""
    low = text.lower().strip()
    extracted: dict[str, Any] = {}

    # Name extraction
    name_match = re.search(r"(?:my name is|i am|i'm|this is|call me)\s+([a-zA-Z][a-zA-Z\s]{1,40})", text, re.IGNORECASE)
    if name_match:
        candidate = re.split(r"\b(?:and|from|looking|interested|want|need|budget)\b", name_match.group(1), flags=re.IGNORECASE)[0].strip(" .,!")
        if candidate and len(candidate) >= 2:
            extracted["full_name"] = candidate.title()
    elif "full name" in last_assistant_msg.lower() or "your name" in last_assistant_msg.lower():
        clean = re.sub(r"[^a-zA-Z\s]", "", text).strip()
        if 2 <= len(clean) <= 40 and len(clean.split()) <= 4:
            extracted["full_name"] = clean.title()

    # Phone extraction if spoken
    phone_match = re.search(r"(\+?91[\s-]?)?([6-9]\d{9})", re.sub(r"\s+", "", text))
    if phone_match:
        extracted["phone"] = f"+91-{phone_match.group(2)}"

    # Interest / consent extraction
    if any(k in low for k in ["not interested", "no thanks", "stop calling", "do not contact", "don't call", "bought another", "bought petrol"]):
        extracted["interested"] = False
        extracted["consent_status"] = "DO_NOT_CONTACT"
        extracted["lead_stage"] = "DO_NOT_CONTACT"
    elif any(k in low for k in ["yes", "interested", "looking to buy", "want to buy", "planning to buy", "sure"]):
        extracted["interested"] = True
        extracted["consent_status"] = "OPTED_IN"

    for model_kw, canonical in [
        ("ather", "Ather 450X"),
        ("ola", "Ola S1 Pro"),
        ("iqube", "TVS iQube ST"),
        ("tvs", "TVS iQube ST"),
        ("chetak", "Bajaj Chetak Premium"),
        ("bajaj", "Bajaj Chetak Premium"),
        ("tiago", "Tata Tiago.ev"),
        ("tata", "Tata Tiago.ev"),
    ]:
        if model_kw in low:
            extracted["preferred_model"] = canonical
            break

    # Budget extraction (e.g. 1.4 lakh, 1,40,000, 140000, 12 lakh)
    lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lac|lakhs)", low)
    if lakh_match:
        extracted["budget"] = float(lakh_match.group(1)) * 100000.0
    else:
        num_match = re.search(r"(?:₹|rs\.?|inr|budget\s*(?:is|of)?)\s*(\d[\d,]{4,})", low)
        if num_match:
            extracted["budget"] = float(num_match.group(1).replace(",", ""))

    # Timeline extraction
    tl_match = re.search(r"(\d+\s*(?:day|days|week|weeks|month|months))", low)
    if tl_match:
        extracted["purchase_timeline"] = tl_match.group(1)
    elif "this week" in low or "immediately" in low or "urgent" in low:
        extracted["purchase_timeline"] = "7 days"
    elif "next month" in low:
        extracted["purchase_timeline"] = "30 days"

    if any(k in low for k in ["emi", "loan", "finance", "financing"]):
        extracted["financing_required"] = True
    elif "cash" in low or "no loan" in low or "no finance" in low:
        extracted["financing_required"] = False

    if any(k in low for k in ["test ride", "test drive", "ride it", "try it"]):
        extracted["test_ride_required"] = True

    return extracted


def process_voice_turn(
    db: Session,
    session_id: str,
    customer_id: Optional[int],
    user_message: str,
    history: list[dict[str, str]],
) -> dict[str, Any]:
    """Process one conversational voice/text turn, extract info, create/update CRM, and choose next question dynamically."""
    last_assistant = ""
    for m in reversed(history):
        if m.get("role") == "assistant":
            last_assistant = m.get("content", "")
            break

    customer: Optional[Customer] = None
    if customer_id and customer_id > 0:
        customer = db.query(Customer).filter(Customer.id == customer_id).first()
        if not customer:
            return {"ok": False, "error": f"Customer {customer_id} not found."}

    extracted = _extract_structured_from_text(user_message, customer, last_assistant)
    created_new = False

    # Create a new CRM customer if this is a fresh inbound/demo web caller
    if customer is None:
        new_name = extracted.get("full_name") or "Voice Caller"
        count = db.query(Customer).count() + 1
        code = f"EV-{1001 + count}"
        while db.query(Customer).filter(Customer.customer_code == code).first():
            count += 1
            code = f"EV-{1001 + count}"
        phone_val = extracted.get("phone") or f"+91-VOICE-{int(time.time() * 1000) % 10000000}"
        customer = Customer(
            customer_code=code,
            full_name=new_name,
            phone=phone_val,
            lead_source="Web Voice Call",
            preferred_model=extracted.get("preferred_model"),
            budget=extracted.get("budget"),
            purchase_timeline=extracted.get("purchase_timeline"),
            financing_required=extracted.get("financing_required"),
            test_ride_required=extracted.get("test_ride_required"),
            lead_stage=extracted.get("lead_stage", "NEW"),
            consent_status=extracted.get("consent_status", "OPTED_IN"),
            interest_notes=f"Voice intake: {user_message[:200]}",
            last_interaction_at=datetime.now(timezone.utc),
        )
        db.add(customer)
        db.commit()
        db.refresh(customer)
        customer_id = customer.id
        created_new = True
    else:
        if extracted.get("full_name") and customer.full_name.startswith("Voice Caller"):
            customer.full_name = extracted["full_name"]
            db.commit()
        crm_updates = {k: v for k, v in extracted.items() if k not in ("full_name", "phone", "interested")}
        if crm_updates:
            agent_tools.update_crm_record(db, customer.id, crm_updates)
            db.refresh(customer)

    settings = get_settings()
    if settings.llm_enabled:
        try:
            client = OpenAI(api_key=settings.active_api_key, base_url=settings.active_base_url)
            known = {
                "full_name": None if customer.full_name.startswith("Voice Caller") else customer.full_name,
                "interested": False if customer.consent_status == "DO_NOT_CONTACT" else (True if (extracted.get("interested") or customer.preferred_model) else None),
                "preferred_model": customer.preferred_model,
                "budget": customer.budget,
                "purchase_timeline": customer.purchase_timeline,
                "financing_required": customer.financing_required,
                "test_ride_required": customer.test_ride_required,
                "consent_status": customer.consent_status,
            }
            sys_prompt = (
                "You are the EV Sales Intelligence AI Voice Assistant for an Indian EV dealership. "
                "Collect basic details naturally in 1-2 short spoken sentences: "
                "(1) customer's full name if unknown, (2) whether they are interested in buying an EV, "
                "(3) preferred EV model name (e.g. Ather 450X, Ola S1 Pro, TVS iQube ST, Tata Tiago.ev), "
                "(4) budget & timeline, (5) EMI or test ride preference. "
                "NEVER ask a question that is already answered in known_customer_fields. "
                "If consent_status is DO_NOT_CONTACT, politely acknowledge and end the conversation. "
                f"known_customer_fields={json.dumps(known)}"
            )
            msgs = [{"role": "system", "content": sys_prompt}] + history[-8:] + [{"role": "user", "content": user_message}]
            resp = client.chat.completions.create(model=settings.active_model, messages=msgs, temperature=0.4)
            reply = resp.choices[0].message.content or "Thank you! Could you share your preferred EV model?"
            return {
                "ok": True,
                "mode": "LLM",
                "customer_id": customer.id,
                "customer_name": customer.full_name,
                "created_new_customer": created_new,
                "assistant_reply": reply,
                "extracted_fields": extracted,
                "should_end": customer.consent_status == "DO_NOT_CONTACT",
            }
        except Exception:
            pass

    # Fallback dynamic question selection based on missing fields (never repeats answered questions)
    if customer.consent_status == "DO_NOT_CONTACT":
        reply = f"Understood, {customer.full_name}. I have updated your preferences so you will not receive further promotional follow-ups. Have a great day!"
        return {
            "ok": True,
            "mode": "FALLBACK",
            "customer_id": customer.id,
            "customer_name": customer.full_name,
            "created_new_customer": created_new,
            "assistant_reply": reply,
            "extracted_fields": extracted,
            "should_end": True,
        }

    if not history:
        intro = "Hello, I am the EV Sales Intelligence AI Assistant. "
    else:
        intro = ""

    if customer.full_name.startswith("Voice Caller"):
        reply = f"{intro}May I know your full name, please?"
    elif not customer.preferred_model:
        reply = f"{intro}Nice to meet you, {customer.full_name}! Are you interested in buying an electric vehicle, and which model are you looking at (for example Ather 450X, Ola S1 Pro, TVS iQube ST, or Tata Tiago.ev)?"
    elif not customer.budget:
        reply = f"{intro}Got it, {customer.preferred_model} is a great choice. What approximate budget do you have in mind?"
    elif not customer.purchase_timeline:
        reply = f"{intro}Thanks! How soon are you planning to purchase your EV?"
    elif customer.financing_required is None:
        reply = f"{intro}Would you like an indicative EMI financing plan, or are you planning an outright purchase?"
    elif customer.test_ride_required is None:
        reply = f"{intro}Would you like me to check demo availability and schedule a test ride for {customer.preferred_model}?"
    else:
        reply = (
            f"Thank you, {customer.full_name}. I have saved your details to our CRM: {customer.preferred_model}, "
            f"budget ₹{int(customer.budget):,}, timeline {customer.purchase_timeline}. "
            "You can click End Call & Save Summary to CRM whenever you're ready."
        )

    return {
        "ok": True,
        "mode": "FALLBACK",
        "customer_id": customer.id,
        "customer_name": customer.full_name,
        "created_new_customer": created_new,
        "assistant_reply": reply,
        "extracted_fields": extracted,
        "should_end": False,
    }


def complete_voice_session(
    db: Session,
    session_id: str,
    customer_id: int,
    transcript: list[dict[str, str]],
) -> dict[str, Any]:
    """Save completed voice conversation summary and recalculate lead priority."""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return {"ok": False, "error": f"Customer {customer_id} not found."}

    prio = agent_tools.calculate_lead_priority(db, customer_id)
    summary_text = (
        f"Voice AI conversation ({len(transcript)} turns) with {customer.full_name}. "
        f"Model: {customer.preferred_model or 'Unspecified'}, Budget: {customer.budget or 'Unspecified'}, "
        f"Timeline: {customer.purchase_timeline or 'Unspecified'}, Priority: {prio.get('lead_priority')}."
    )
    next_action = (
        "Respect DO_NOT_CONTACT"
        if customer.consent_status == "DO_NOT_CONTACT"
        else "Run AI Agent Centre analysis for follow-up/test-ride/EMI"
    )

    existing = db.query(ConversationSummary).filter(ConversationSummary.session_id == session_id).first()
    if not existing:
        existing = ConversationSummary(
            customer_id=customer_id,
            session_id=session_id,
            transcript=json.dumps(transcript),
            extracted_data=json.dumps(
                {
                    "preferred_model": customer.preferred_model,
                    "budget": customer.budget,
                    "purchase_timeline": customer.purchase_timeline,
                    "financing_required": customer.financing_required,
                    "test_ride_required": customer.test_ride_required,
                    "consent_status": customer.consent_status,
                }
            ),
            summary_text=summary_text,
            next_best_action=next_action,
        )
        db.add(existing)
        db.add(
            Interaction(
                customer_id=customer_id,
                channel="VOICE_AI",
                direction="INBOUND",
                summary=summary_text,
                outcome=prio.get("lead_priority", "COMPLETED"),
                created_by="EV Sales Intelligence Voice AI",
            )
        )
        db.commit()
        db.refresh(existing)

    return {
        "ok": True,
        "summary_id": existing.id,
        "summary_text": summary_text,
        "next_best_action": next_action,
        "lead_priority": prio.get("lead_priority"),
    }
