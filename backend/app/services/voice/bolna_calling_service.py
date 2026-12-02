import hashlib
import hmac
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.db_models import ConversationSummary, Customer, Interaction, OutboundCallLog
from app.services.tools import agent_tools
from app.services.voice.voice_service import _extract_structured_from_text

BOLNA_API_BASE = "https://api.bolna.ai"


def _normalize_phone(phone: str) -> str:
    """Normalize phone number to E.164-like digits with +91 default for 10-digit Indian numbers."""
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 10:
        return f"+91{digits}"
    if digits.startswith("91") and len(digits) == 12:
        return f"+{digits}"
    return f"+{digits}" if digits else ""


def get_calling_config_status() -> dict[str, Any]:
    s = get_settings()
    return {
        "live_calling_enabled": s.live_calling_enabled,
        "mode": "LIVE_BOLNA_EXOTEL" if s.live_calling_enabled else "SIMULATED",
        "demo_allowed_phone_number": s.demo_allowed_phone_number or "(Not configured — required for live calls)",
        "public_webhook_url": s.public_webhook_url or "",
        "bolna_configured": bool(s.bolna_api_key.strip() and s.bolna_agent_id.strip()),
        "exotel_configured": bool(s.exotel_api_key.strip() and s.exotel_api_token.strip() and s.exotel_account_sid.strip()),
    }


def validate_webhook_signature(raw_body: bytes, signature_header: Optional[str], auth_header: Optional[str]) -> bool:
    """Validate Bolna webhook signature or Bearer secret when BOLNA_WEBHOOK_SECRET is configured."""
    secret = get_settings().bolna_webhook_secret.strip()
    if not secret:
        return True
    if signature_header:
        expected = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        if hmac.compare_digest(signature_header.strip(), expected):
            return True
    if auth_header and auth_header.startswith("Bearer "):
        token = auth_header.split(" ", 1)[1].strip()
        if hmac.compare_digest(token, secret):
            return True
    return False


def initiate_outbound_call(
    db: Session,
    customer_id: int,
    recipient_phone: Optional[str],
    confirm_call: bool,
) -> dict[str, Any]:
    """Initiate a single verified-demo outbound AI phone call via Bolna AI + Exotel (or clearly labelled SIMULATED mode)."""
    if not confirm_call:
        return {"ok": False, "error": "Manual confirmation (confirm_call=true) is required before initiating an outbound call."}

    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return {"ok": False, "error": f"Customer {customer_id} not found."}

    if customer.consent_status == "DO_NOT_CONTACT":
        return {"ok": False, "error": "Blocked: Customer consent_status is DO_NOT_CONTACT."}

    settings = get_settings()
    target_phone = _normalize_phone(recipient_phone or settings.demo_allowed_phone_number or customer.phone)
    allowed_demo = _normalize_phone(settings.demo_allowed_phone_number)

    # Safety: in live mode, strictly enforce DEMO_ALLOWED_PHONE_NUMBER; in simulated mode, also enforce if configured
    if settings.live_calling_enabled:
        if not allowed_demo or target_phone != allowed_demo:
            return {
                "ok": False,
                "error": f"Safety restriction: Live outbound calls are strictly limited to DEMO_ALLOWED_PHONE_NUMBER ({allowed_demo or 'unset'}).",
            }
    elif allowed_demo and target_phone != allowed_demo:
        return {
            "ok": False,
            "error": f"Safety restriction: Demo calls are restricted to DEMO_ALLOWED_PHONE_NUMBER ({allowed_demo}).",
        }

    # Prevent duplicate active calls for the same customer
    active_call = (
        db.query(OutboundCallLog)
        .filter(
            OutboundCallLog.customer_id == customer_id,
            OutboundCallLog.status.in_(["QUEUED", "RINGING", "IN_PROGRESS"]),
        )
        .first()
    )
    if active_call:
        return {
            "ok": False,
            "error": f"Duplicate call prevented: active call {active_call.provider_call_id} is already {active_call.status}.",
            "call": _serialize_call(active_call, customer.full_name),
        }

    # Conversation context passed to Bolna AI agent so it introduces itself as an AI assistant & asks dynamic questions
    user_data = {
        "customer_id": customer.id,
        "customer_name": customer.full_name,
        "ai_disclosure": "Introduce yourself transparently as the EV Sales Intelligence AI Assistant.",
        "known_preferred_model": customer.preferred_model or "",
        "known_budget": customer.budget or "",
        "known_timeline": customer.purchase_timeline or "",
        "objectives": [
            "EV purchase interest",
            "Preferred vehicle",
            "Budget",
            "Purchase timeline",
            "EMI requirement",
            "Test-ride interest",
        ],
    }

    if settings.live_calling_enabled:
        try:
            payload: dict[str, Any] = {
                "agent_id": settings.bolna_agent_id.strip(),
                "recipient_phone_number": target_phone,
                "user_data": user_data,
            }
            if settings.exotel_phone_number.strip():
                payload["from_phone_number"] = _normalize_phone(settings.exotel_phone_number)
            with httpx.Client(timeout=15.0) as http:
                resp = http.post(
                    f"{BOLNA_API_BASE}/call",
                    headers={
                        "Authorization": f"Bearer {settings.bolna_api_key.strip()}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
            data = resp.json() if resp.content else {}
            if resp.status_code >= 400:
                return {"ok": False, "error": f"Bolna API error ({resp.status_code}): {data}"}

            provider_call_id = data.get("call_id") or data.get("execution_id") or f"bolna-{uuid.uuid4().hex[:10]}"
            status = str(data.get("status") or "QUEUED").upper()
            mode = "LIVE_BOLNA_EXOTEL"
        except Exception as exc:
            return {"ok": False, "error": f"Failed to reach Bolna AI / Exotel: {exc}"}
    else:
        provider_call_id = f"sim-call-{uuid.uuid4().hex[:10]}"
        status = "QUEUED"
        mode = "SIMULATED"

    log = OutboundCallLog(
        customer_id=customer_id,
        provider_call_id=provider_call_id,
        mode=mode,
        recipient_phone=target_phone,
        status=status,
        summary=f"[{mode}] Outbound AI call initiated to {target_phone}.",
        verification_status="PENDING",
        idempotency_key=f"call:{customer_id}:{provider_call_id}",
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    return {"ok": True, "call": _serialize_call(log, customer.full_name)}


def process_call_webhook(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    """Process Bolna AI / Exotel completion webhook, update CRM, recalculate priority, create follow-up, and verify."""
    call_id = payload.get("call_id") or payload.get("id") or payload.get("execution_id")
    if not call_id:
        return {"ok": False, "error": "Missing call_id / execution_id in webhook payload."}

    log = db.query(OutboundCallLog).filter(OutboundCallLog.provider_call_id == call_id).first()
    if not log:
        return {"ok": False, "error": f"Call log '{call_id}' not found."}

    customer = db.query(Customer).filter(Customer.id == log.customer_id).first()
    if not customer:
        return {"ok": False, "error": f"Customer {log.customer_id} not found."}

    status = str(payload.get("status") or "COMPLETED").upper()
    if status in ("DONE", "CALL_COMPLETED", "FINISHED"):
        status = "COMPLETED"

    duration = payload.get("conversation_duration") or payload.get("duration_seconds") or payload.get("duration") or 0
    transcript_raw = payload.get("transcript") or ""
    if isinstance(transcript_raw, list):
        transcript_text = "\n".join(
            f"{t.get('role', 'speaker')}: {t.get('content', '')}" for t in transcript_raw if isinstance(t, dict)
        )
        transcript_json = json.dumps(transcript_raw)
    else:
        transcript_text = str(transcript_raw)
        transcript_json = json.dumps([{"role": "transcript", "content": transcript_text}])

    provider_extracted = payload.get("extracted_data") or {}
    text_extracted = _extract_structured_from_text(transcript_text, customer)
    merged_extracted = {**text_extracted, **{k: v for k, v in provider_extracted.items() if v is not None}}

    # Map standard EV fields cleanly
    crm_updates: dict[str, Any] = {}
    for k in ("preferred_model", "budget", "purchase_timeline", "financing_required", "test_ride_required", "consent_status", "lead_stage"):
        if k in merged_extracted and merged_extracted[k] is not None:
            crm_updates[k] = merged_extracted[k]

    verified_ids: list[str] = []
    if crm_updates:
        u_res = agent_tools.update_crm_record(db, customer.id, crm_updates)
        if u_res.get("action_id"):
            verified_ids.append(u_res["action_id"])

    prio_res = agent_tools.calculate_lead_priority(db, customer.id)
    if prio_res.get("action_id"):
        verified_ids.append(prio_res["action_id"])
    db.refresh(customer)

    # Create appropriate follow-up if customer did not opt out
    followup_id = None
    if status == "COMPLETED" and customer.consent_status != "DO_NOT_CONTACT":
        tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
        desc = (
            f"Post-AI-Call follow-up ({customer.lead_priority}): "
            f"Model={customer.preferred_model or 'TBD'}, "
            f"EMI={'Yes' if customer.financing_required else 'No'}, "
            f"TestRide={'Requested' if customer.test_ride_required else 'TBD'}."
        )
        fu_res = agent_tools.create_followup_task(db, customer.id, desc, tomorrow, customer.lead_priority)
        if fu_res.get("ok"):
            followup_id = fu_res.get("task_id")
            if fu_res.get("action_id"):
                verified_ids.append(fu_res["action_id"])

    # Verify every database update
    all_verified = True
    for aid in dict.fromkeys(verified_ids):
        v = agent_tools.verify_action_status(db, aid)
        if not v.get("verified"):
            all_verified = False

    summary_text = (
        payload.get("summary")
        or f"[{log.mode}] Outbound AI phone call ({duration}s) with {customer.full_name}. "
        f"Priority: {customer.lead_priority}, Model: {customer.preferred_model or 'Unspecified'}."
    )

    log.status = status
    log.duration_seconds = int(duration) if duration else 0
    log.transcript = transcript_json
    log.summary = summary_text
    log.extracted_data = json.dumps(merged_extracted)
    log.followup_task_id = followup_id
    log.verification_status = "VERIFIED" if (all_verified and verified_ids) else "PARTIAL"

    # Log interaction & conversation summary
    db.add(
        Interaction(
            customer_id=customer.id,
            channel="PHONE_AI",
            direction="OUTBOUND",
            summary=summary_text,
            outcome=f"{status} ({log.verification_status})",
            created_by=f"Bolna AI + Exotel ({log.mode})",
        )
    )
    if not db.query(ConversationSummary).filter(ConversationSummary.session_id == call_id).first():
        db.add(
            ConversationSummary(
                customer_id=customer.id,
                session_id=call_id,
                transcript=transcript_json,
                extracted_data=json.dumps(merged_extracted),
                summary_text=summary_text,
                next_best_action=f"Follow-up task #{followup_id}" if followup_id else "Consent/Status updated",
            )
        )
    db.commit()
    db.refresh(log)

    return {
        "ok": True,
        "call": _serialize_call(log, customer.full_name),
        "verified_actions": verified_ids,
    }


def _serialize_call(log: OutboundCallLog, customer_name: str) -> dict[str, Any]:
    return {
        "id": log.id,
        "customer_id": log.customer_id,
        "customer_name": customer_name,
        "provider_call_id": log.provider_call_id,
        "mode": log.mode,
        "recipient_phone": log.recipient_phone,
        "status": log.status,
        "duration_seconds": log.duration_seconds,
        "summary": log.summary,
        "transcript": json.loads(log.transcript) if log.transcript else [],
        "extracted_data": json.loads(log.extracted_data) if log.extracted_data else {},
        "followup_task_id": log.followup_task_id,
        "verification_status": log.verification_status,
        "created_at": log.created_at.isoformat(),
    }


def list_outbound_calls(db: Session, limit: int = 20) -> list[dict[str, Any]]:
    rows = db.query(OutboundCallLog).order_by(OutboundCallLog.created_at.desc()).limit(limit).all()
    out = []
    for r in rows:
        cust = db.query(Customer).filter(Customer.id == r.customer_id).first()
        out.append(_serialize_call(r, cust.full_name if cust else f"Customer #{r.customer_id}"))
    return out
