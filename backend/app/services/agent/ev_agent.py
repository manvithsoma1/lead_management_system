import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from openai import OpenAI
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.db_models import AgentExecutionLog, AgentMemory, Customer, Interaction
from app.services.tools import agent_tools

# In-memory pause state for live demonstration controls in AI Agent Centre
_AGENT_CONTROL_STATE: dict[str, Any] = {
    "status": "IDLE",  # IDLE, RUNNING, PAUSED
    "paused_run": None,
}

TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_customer_details",
            "description": "Retrieve full CRM profile for a customer.",
            "parameters": {
                "type": "object",
                "properties": {"customer_id": {"type": "integer"}},
                "required": ["customer_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_customer_history",
            "description": "Retrieve customer interaction history, follow-ups, test rides, and agent memory.",
            "parameters": {
                "type": "object",
                "properties": {"customer_id": {"type": "integer"}},
                "required": ["customer_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_vehicle_availability",
            "description": "Check EV model specs, demo unit availability, and test-ride time slots.",
            "parameters": {
                "type": "object",
                "properties": {
                    "model": {"type": "string"},
                    "variant": {"type": "string"},
                },
                "required": ["model"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_lead_priority",
            "description": "Calculate and persist explainable HIGH/MEDIUM/LOW lead priority.",
            "parameters": {
                "type": "object",
                "properties": {"customer_id": {"type": "integer"}},
                "required": ["customer_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_followup_task",
            "description": "Create an internal follow-up task for the sales team.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "integer"},
                    "task_description": {"type": "string"},
                    "due_date": {"type": "string", "description": "YYYY-MM-DD"},
                    "priority": {"type": "string", "enum": ["HIGH", "MEDIUM", "LOW"]},
                },
                "required": ["customer_id", "task_description", "due_date"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "schedule_test_ride",
            "description": "Request a test-ride booking for a customer after checking availability.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "integer"},
                    "model": {"type": "string"},
                    "date": {"type": "string", "description": "YYYY-MM-DD"},
                    "time": {"type": "string", "description": "e.g. 11:00 AM"},
                },
                "required": ["customer_id", "model", "date", "time"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_crm_record",
            "description": "Update customer CRM fields such as preferred_model, budget, purchase_timeline, lead_stage, consent_status.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "integer"},
                    "updates": {"type": "object"},
                },
                "required": ["customer_id", "updates"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "calculate_emi",
            "description": "Calculate indicative monthly EMI and log a finance enquiry estimate.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "integer"},
                    "vehicle_model": {"type": "string"},
                    "down_payment": {"type": "number"},
                    "tenure_months": {"type": "integer"},
                },
                "required": ["customer_id", "vehicle_model"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "escalate_to_sales_manager",
            "description": "Queue a restricted external action (WhatsApp, email, outbound call, binding booking) for human approval.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_id": {"type": "integer"},
                    "reason": {"type": "string"},
                    "action_type": {"type": "string"},
                    "payload": {"type": "object"},
                },
                "required": ["customer_id", "reason", "action_type"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "verify_action_status",
            "description": "Verify that a previously executed database action succeeded using its action_id (e.g. 'followup:12').",
            "parameters": {
                "type": "object",
                "properties": {"action_id": {"type": "string"}},
                "required": ["action_id"],
            },
        },
    },
]

TOOL_DISPATCH = {
    "get_customer_details": agent_tools.get_customer_details,
    "get_customer_history": agent_tools.get_customer_history,
    "check_vehicle_availability": agent_tools.check_vehicle_availability,
    "calculate_lead_priority": agent_tools.calculate_lead_priority,
    "create_followup_task": agent_tools.create_followup_task,
    "schedule_test_ride": agent_tools.schedule_test_ride,
    "update_crm_record": agent_tools.update_crm_record,
    "calculate_emi": agent_tools.calculate_emi,
    "escalate_to_sales_manager": agent_tools.escalate_to_sales_manager,
    "verify_action_status": agent_tools.verify_action_status,
}


def get_agent_control_state() -> dict[str, Any]:
    return dict(_AGENT_CONTROL_STATE)


def pause_agent() -> dict[str, Any]:
    _AGENT_CONTROL_STATE["status"] = "PAUSED"
    return get_agent_control_state()


def resume_agent(db: Session) -> dict[str, Any]:
    _AGENT_CONTROL_STATE["status"] = "RUNNING"
    paused = _AGENT_CONTROL_STATE.get("paused_run")
    if paused:
        _AGENT_CONTROL_STATE["paused_run"] = None
        return run_agent_analysis(db, paused["customer_id"], paused.get("enquiry_text"))
    _AGENT_CONTROL_STATE["status"] = "IDLE"
    return {"status": "IDLE", "message": "Agent resumed; no pending paused run."}


def _execute_tool(db: Session, name: str, args: dict[str, Any]) -> dict[str, Any]:
    fn = TOOL_DISPATCH.get(name)
    if not fn:
        return {"ok": False, "error": f"Unknown tool: {name}"}
    try:
        return fn(db, **args)
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _save_memory(db: Session, customer_id: int, key: str, value: str) -> None:
    mem = (
        db.query(AgentMemory)
        .filter(AgentMemory.customer_id == customer_id, AgentMemory.memory_key == key)
        .first()
    )
    if mem:
        mem.memory_value = value
    else:
        db.add(AgentMemory(customer_id=customer_id, memory_key=key, memory_value=value))
    db.commit()


def _parse_llm_json(content: str) -> Optional[dict[str, Any]]:
    """Extract JSON object from LLM output, stripping markdown code fences if present."""
    if not content:
        return None
    cleaned = content.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    match = re.search(r"\{[\s\S]*\}", cleaned)
    if match:
        try:
            obj = json.loads(match.group(0))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return None


def _run_llm_agent(db: Session, customer: Customer, enquiry_text: Optional[str]) -> dict[str, Any]:
    settings = get_settings()
    client = OpenAI(api_key=settings.active_api_key, base_url=settings.active_base_url)

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")

    system_prompt = (
        "You are the EV Sales Intelligence Agent for an Indian EV dealership.\n"
        f"Today is {today}; tomorrow is {tomorrow}.\n"
        "Follow the autonomous cycle: Observe -> Understand -> Reason -> Decide -> Execute -> Verify -> Adapt.\n"
        "Rules:\n"
        "1. Always inspect customer details and history first.\n"
        "2. Always call calculate_lead_priority to ensure priority and explanation are up to date.\n"
        "3. Respect DO_NOT_CONTACT consent strictly: if customer declined contact, update CRM consent_status=DO_NOT_CONTACT, do NOT create promotional follow-ups, and verify.\n"
        "4. If test ride is requested, check_vehicle_availability first. If demo unavailable, suggest alternatives and create a follow-up.\n"
        "5. If financing is needed, call calculate_emi.\n"
        "6. Always call verify_action_status on created/updated action_ids before finishing.\n"
        "7. External WhatsApp/email messages must be queued via escalate_to_sales_manager for human approval.\n"
        "8. Return ONLY a raw JSON object (no markdown fences) with 3 detailed string fields:\n"
        '   - "observation_summary": 2-3 clear sentences summarizing customer profile, budget, timeline, model preference, and interaction history.\n'
        '   - "decision_explanation": 3-4 clear sentences explaining lead priority reasoning, why each tool was chosen, EMI/test-ride/availability findings, and any human approvals queued.\n'
        '   - "final_outcome": 1-2 clear sentences summarizing all verified CRM updates, tasks, bookings, and next steps.'
    )

    user_msg = (
        f"Analyse customer_id={customer.id} ({customer.full_name}). "
        f"Enquiry/context: {enquiry_text or customer.interest_notes or 'Routine lead evaluation.'}"
    )

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_msg},
    ]

    selected_tools: list[str] = []
    tool_arguments: list[dict[str, Any]] = []
    execution_results: list[dict[str, Any]] = []
    verified_count = 0

    for _ in range(8):
        if _AGENT_CONTROL_STATE["status"] == "PAUSED":
            _AGENT_CONTROL_STATE["paused_run"] = {"customer_id": customer.id, "enquiry_text": enquiry_text}
            return {
                "paused": True,
                "selected_tools": selected_tools,
                "tool_arguments": tool_arguments,
                "execution_results": execution_results,
            }

        resp = client.chat.completions.create(
            model=settings.active_model,
            messages=messages,
            tools=TOOL_SCHEMAS,
            tool_choice="auto",
            temperature=0.2,
        )
        msg = resp.choices[0].message
        if msg.tool_calls:
            messages.append(msg.model_dump(exclude_none=True))
            for tc in msg.tool_calls:
                t_name = tc.function.name
                t_args = json.loads(tc.function.arguments or "{}")
                selected_tools.append(t_name)
                tool_arguments.append({"tool": t_name, "args": t_args})
                res = _execute_tool(db, t_name, t_args)
                execution_results.append({"tool": t_name, "result": res})
                if t_name == "verify_action_status" and res.get("verified"):
                    verified_count += 1
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(res),
                    }
                )
        else:
            content = msg.content or ""
            parsed = _parse_llm_json(content) or {
                "observation_summary": f"Observed {customer.full_name} ({customer.preferred_model or 'EV enquiry'}, priority {customer.lead_priority}).",
                "decision_explanation": re.sub(r"```(?:json)?|```", "", content).strip() or "Executed autonomous tool sequence.",
                "final_outcome": f"Autonomous evaluation completed for {customer.full_name}.",
            }
            return {
                "paused": False,
                "mode": "LLM",
                "observation_summary": parsed.get("observation_summary", f"Observed {customer.full_name}."),
                "decision_explanation": parsed.get("decision_explanation", content),
                "final_outcome": parsed.get("final_outcome", "Completed."),
                "selected_tools": selected_tools,
                "tool_arguments": tool_arguments,
                "execution_results": execution_results,
                "verification_status": "VERIFIED" if verified_count > 0 else "PARTIAL",
            }

    return {
        "paused": False,
        "mode": "LLM",
        "observation_summary": f"Multi-step LLM analysis for {customer.full_name}.",
        "decision_explanation": "Executed dynamic tool sequence within step budget.",
        "final_outcome": "Completed.",
        "selected_tools": selected_tools,
        "tool_arguments": tool_arguments,
        "execution_results": execution_results,
        "verification_status": "VERIFIED" if verified_count > 0 else "PARTIAL",
    }


def _run_fallback_agent(db: Session, customer: Customer, enquiry_text: Optional[str]) -> dict[str, Any]:
    """Clearly labelled deterministic Fallback Mode when no external LLM key is configured."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")
    next_week = (datetime.now(timezone.utc) + timedelta(days=7)).strftime("%Y-%m-%d")

    selected_tools: list[str] = []
    tool_arguments: list[dict[str, Any]] = []
    execution_results: list[dict[str, Any]] = []
    action_ids_to_verify: list[str] = []

    def call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
        selected_tools.append(name)
        tool_arguments.append({"tool": name, "args": args})
        res = _execute_tool(db, name, args)
        execution_results.append({"tool": name, "result": res})
        if res.get("action_id"):
            action_ids_to_verify.append(res["action_id"])
        return res

    # Step 1: Observe
    details = call_tool("get_customer_details", {"customer_id": customer.id})
    history = call_tool("get_customer_history", {"customer_id": customer.id})
    c = details.get("customer", {})
    combined_text = f"{enquiry_text or ''} {c.get('interest_notes') or ''}".lower()

    # Scenario 5: Do Not Contact / Not Interested
    if (
        c.get("consent_status") == "DO_NOT_CONTACT"
        or "not interested" in combined_text
        or "do not contact" in combined_text
        or "bought a petrol" in combined_text
        or "stop calling" in combined_text
    ):
        call_tool(
            "update_crm_record",
            {
                "customer_id": customer.id,
                "updates": {
                    "consent_status": "DO_NOT_CONTACT",
                    "lead_stage": "DO_NOT_CONTACT",
                    "lead_priority": "LOW",
                },
            },
        )
        call_tool("calculate_lead_priority", {"customer_id": customer.id})
        decision = "Customer declined further contact. Recorded DO_NOT_CONTACT consent, cancelled pending follow-ups, and skipped promotional tasks."
        outcome = "CRM consent updated to DO_NOT_CONTACT and verified."
    else:
        # Step 2 & 3: Calculate priority
        prio_res = call_tool("calculate_lead_priority", {"customer_id": customer.id})
        priority = prio_res.get("lead_priority", "MEDIUM")
        model_name = c.get("preferred_model") or "Ather 450X"

        # Scenario 4: Missing info check
        missing = []
        if not c.get("budget"):
            missing.append("budget")
        if not c.get("purchase_timeline"):
            missing.append("purchase_timeline")

        if missing:
            call_tool(
                "create_followup_task",
                {
                    "customer_id": customer.id,
                    "task_description": f"Clarify missing customer details ({', '.join(missing)}) for {model_name} via Voice AI or advisor call.",
                    "due_date": tomorrow,
                    "priority": priority,
                },
            )
            decision = f"Detected missing customer information ({', '.join(missing)}). Did not invent details; scheduled discovery follow-up."
            outcome = f"Discovery follow-up created for missing fields: {', '.join(missing)}."
        else:
            # Check vehicle availability if model or test ride relevant
            avail = call_tool("check_vehicle_availability", {"model": model_name})

            # Test ride coordination (handles Scenario 1 and Scenario 3)
            if c.get("test_ride_required"):
                preferred_slot = "11:00 AM"
                tr_res = call_tool(
                    "schedule_test_ride",
                    {
                        "customer_id": customer.id,
                        "model": model_name,
                        "date": tomorrow,
                        "time": preferred_slot,
                    },
                )
                if not tr_res.get("ok"):
                    # Adapt on failure (Scenario 3)
                    alt_models = [a["model_name"] for a in tr_res.get("alternative_demo_vehicles", [])]
                    alt_date = tr_res.get("suggested_next_date", tomorrow)
                    call_tool(
                        "create_followup_task",
                        {
                            "customer_id": customer.id,
                            "task_description": f"{model_name} demo unavailable. Suggest alternative date ({alt_date}) or alternative EVs: {', '.join(alt_models[:2])}.",
                            "due_date": today,
                            "priority": "HIGH",
                        },
                    )
                    decision = f"Requested {model_name} test ride failed because demo unit is unavailable. Adapted plan by proposing {alt_date} or alternative demo models ({', '.join(alt_models[:2])})."
                else:
                    decision = f"Verified {model_name} demo availability and logged test-ride request for {tomorrow} at {preferred_slot}."
            else:
                decision = f"Evaluated {model_name} enquiry as {priority} priority."

            # Finance assistance (Scenario 1)
            if c.get("financing_required"):
                emi_res = call_tool(
                    "calculate_emi",
                    {
                        "customer_id": customer.id,
                        "vehicle_model": model_name,
                        "down_payment": 25000.0,
                        "tenure_months": 36,
                    },
                )
                call_tool(
                    "escalate_to_sales_manager",
                    {
                        "customer_id": customer.id,
                        "reason": f"Send indicative EMI quote (₹{int(emi_res.get('estimated_monthly_emi', 0))}/mo) via WhatsApp.",
                        "action_type": "WHATSAPP_MESSAGE",
                        "payload": {
                            "recipient": c.get("phone"),
                            "message": f"Hi {c.get('full_name')}, indicative EMI for {model_name} is ~₹{int(emi_res.get('estimated_monthly_emi', 0))}/month (estimate only).",
                        },
                    },
                )

            # Follow-up task
            due = today if priority == "HIGH" else next_week
            call_tool(
                "create_followup_task",
                {
                    "customer_id": customer.id,
                    "task_description": f"Follow up with {c.get('full_name')} on {model_name} ({priority} priority).",
                    "due_date": due,
                    "priority": priority,
                },
            )
            outcome = f"Completed autonomous evaluation ({priority} priority) for {c.get('full_name')}."

    # Step 6: Verify all created/updated actions
    verified_all = True
    for aid in dict.fromkeys(action_ids_to_verify):
        v_res = call_tool("verify_action_status", {"action_id": aid})
        if not v_res.get("verified"):
            verified_all = False

    settings = get_settings()
    prefix = "[Fallback Mode - API Error]" if settings.llm_enabled else "[Fallback Mode - No Live LLM Key]"
    return {
        "paused": False,
        "mode": "FALLBACK",
        "observation_summary": f"{prefix} Observed {c.get('full_name')} ({c.get('preferred_model') or 'No model'}), budget={c.get('budget')}, timeline={c.get('purchase_timeline')}, consent={c.get('consent_status')}.",
        "decision_explanation": decision,
        "final_outcome": outcome,
        "selected_tools": selected_tools,
        "tool_arguments": tool_arguments,
        "execution_results": execution_results,
        "verification_status": "VERIFIED" if verified_all and action_ids_to_verify else "PARTIAL",
    }


def run_agent_analysis(db: Session, customer_id: int, enquiry_text: Optional[str] = None) -> dict[str, Any]:
    """Execute the full autonomous EV Sales Intelligence Agent loop and persist execution log."""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        return {"ok": False, "error": f"Customer {customer_id} not found."}

    if _AGENT_CONTROL_STATE["status"] == "PAUSED":
        _AGENT_CONTROL_STATE["paused_run"] = {"customer_id": customer_id, "enquiry_text": enquiry_text}
        return {"ok": True, "status": "PAUSED", "message": "Agent is paused. Click Resume to execute queued analysis."}

    _AGENT_CONTROL_STATE["status"] = "RUNNING"
    settings = get_settings()
    run_id = f"run-{uuid.uuid4().hex[:8]}"

    if settings.llm_enabled:
        try:
            result = _run_llm_agent(db, customer, enquiry_text)
        except Exception as exc:
            result = _run_fallback_agent(db, customer, enquiry_text)
            result["decision_explanation"] += f" (LLM fallback triggered: {exc})"
    else:
        result = _run_fallback_agent(db, customer, enquiry_text)

    if result.get("paused"):
        return {"ok": True, "status": "PAUSED", "run_id": run_id, **result}

    _AGENT_CONTROL_STATE["status"] = "IDLE"

    log = AgentExecutionLog(
        run_id=run_id,
        customer_id=customer.id,
        mode=result["mode"],
        observation_summary=result["observation_summary"],
        customer_context=json.dumps(
            {
                "preferred_model": customer.preferred_model,
                "budget": customer.budget,
                "purchase_timeline": customer.purchase_timeline,
                "lead_priority": customer.lead_priority,
                "consent_status": customer.consent_status,
            }
        ),
        decision_explanation=result["decision_explanation"],
        selected_tools=json.dumps(result["selected_tools"]),
        tool_arguments=json.dumps(result["tool_arguments"]),
        execution_results=json.dumps(result["execution_results"]),
        verification_status=result["verification_status"],
        final_outcome=result["final_outcome"],
    )
    db.add(log)
    db.add(
        Interaction(
            customer_id=customer.id,
            channel="AI_AGENT",
            direction="INTERNAL",
            summary=result["final_outcome"],
            outcome=result["verification_status"],
            created_by="EV Sales Intelligence Agent",
        )
    )
    _save_memory(db, customer.id, "last_agent_outcome", result["final_outcome"])
    db.commit()
    db.refresh(log)

    return {
        "ok": True,
        "status": "COMPLETED",
        "run_id": run_id,
        "log_id": log.id,
        **result,
    }
