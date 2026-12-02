# EV Sales Intelligence & Autonomous Voice Engagement Agent

Academic Project — **Agentic AI and Autonomous Intelligence Systems**

## 1. Project Overview
An autonomous Agentic AI CRM and Voice Engagement platform designed for Indian Electric Vehicle (EV) dealerships. Rather than relying on static IF-ELSE workflows, the **EV Sales Intelligence Agent** observes customer context, reasons about purchase intent, dynamically selects backend tools, executes real SQLite database operations, verifies every action, and adapts when demo vehicles or slots are unavailable.

## 2. Real-World Problem Statement
EV dealerships receive enquiries across showrooms, websites, WhatsApp, and phone calls. Manual lead scoring, delayed follow-ups, uncoordinated test rides, and scattered finance enquiries lead to lost sales and inconsistent CRM records.

## 3. Project Objectives
- Demonstrate a complete autonomous agent loop: **Observe → Understand → Reason → Decide → Execute → Verify → Adapt**.
- Support native OpenAI-compatible function/tool calling with a clearly labelled deterministic **Fallback Mode** when no external API key is provided.
- Provide browser-based **Voice Engagement** (Web Speech API + Speech Synthesis) with typed fallback and automatic CRM extraction.
- Enforce human-in-the-loop approval for restricted external communications (WhatsApp, email, outbound calls, binding bookings, financial commitments) and strict `DO_NOT_CONTACT` consent compliance.

## 4. Technology Stack
- **Frontend**: React 18, Vite, Tailwind CSS, Recharts, Lucide React
- **Backend**: Python 3.12, FastAPI, SQLAlchemy, Pydantic, SQLite
- **AI**: OpenAI-compatible Chat Completions API with native tool calling (plus Fallback Mode)
- **Voice**: Browser Web Speech API (`SpeechRecognition`) & `SpeechSynthesis` with typed fallback

## 5. System Architecture & Agent Workflow
```
React CRM UI (9 Modules) ──▶ FastAPI REST API (/api/*) ──▶ EV Sales Intelligence Agent
                                                                │
                   ┌────────────────────────────────────────────┴───────────────────────────────────────────┐
                   ▼                                                                                        ▼
       OpenAI-Compatible LLM (or Fallback Mode)                                              10 Backend Tools + SQLite (11 Tables)
                   │                                                                                        │
                   └──────────────────────────▶ Verify Action Status & Human Approval Queue ◀───────────────┘
```

## 6. Database Structure (SQLite)
11 tables: `customers`, `vehicles`, `vehicle_inventory`, `interactions`, `conversation_summaries`, `followup_tasks`, `test_ride_bookings`, `finance_enquiries`, `agent_execution_logs`, `agent_memory`, `action_approvals`.

## 7. Installation & Configuration
### Environment Variables
Copy `.env.example` to `.env` and optionally set `OPENAI_API_KEY`:
```env
OPENAI_API_KEY=
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
DATABASE_URL=sqlite:///./ev_sales.db
FINANCE_DEFAULT_INTEREST_RATE=9.5
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

### Backend Setup & Run
```powershell
py -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -r backend\requirements.txt
cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### Frontend Setup & Run
```powershell
npm install --prefix frontend
npm run dev --prefix frontend
```
Open `http://localhost:5173` in Chrome/Edge.

### Run Automated Tests
```powershell
backend\.venv\Scripts\pytest.exe backend\tests\test_agent_and_tools.py -v
```

## 8. Five Demonstration Scenarios (AI Agent Centre)
1. **High-Intent Customer** (`EV-1001`, Rohan Kulkarni): ₹1,40,000 budget, 7-day timeline, finance + test ride → HIGH priority, EMI estimate, test ride request, follow-up, WhatsApp approval queued, verified.
2. **Customer Just Exploring** (`EV-1002`, Ananya Iyer): No fixed budget/timeline → LOW/MEDIUM priority, discovery follow-up without urgent spam.
3. **Test-Ride Unavailable** (`EV-1003`, Vikramaditya Nair): Bajaj Chetak Premium demo in maintenance → Agent detects failure, adapts, suggests alternative date/models.
4. **Incomplete Information** (`EV-1004`, Sneha Deshmukh): Missing budget/timeline → Agent avoids inventing details and schedules discovery.
5. **Customer Not Interested** (`EV-1005`, Karthik Subramanian): `DO_NOT_CONTACT` → Cancels pending follow-ups, updates consent, verifies CRM.

## 9. Free-Tier Cloud Deployment (Render — Zero Credit Card)
This repository includes a `render.yaml` Blueprint that deploys both the FastAPI backend and the built React frontend as a single free-tier Web Service:

1. Push this project to a GitHub repository (`.env` is gitignored so your keys stay private).
2. Sign in to [Render](https://render.com) → **New +** → **Blueprint** (or **Web Service**) and connect your GitHub repo.
3. Render automatically reads `render.yaml` (`plan: free`). When prompted, paste your `GEMINI_API_KEY` (and optional `BOLNA_*` / `EXOTEL_*` keys).
4. Once deployed, open `https://<your-service>.onrender.com` — HTTPS is enabled automatically, so browser Web Speech API microphone access and Bolna webhooks (`https://<your-service>.onrender.com/api/calling/webhook/bolna`) work out of the box.

## 10. Limitations & Future Enhancements
- Uses browser Web Speech API for voice rather than live PSTN/SIP telephony (planned future integration).
- External WhatsApp/email dispatches are simulated after manager approval.
