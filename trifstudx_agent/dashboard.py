# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Teacher / Admin Dashboard — standalone FastAPI app on port 8080.

Provides:
  GET  /                          → HTML glassmorphism dashboard SPA
  GET  /admin/security            → Security Log HTML canvas
  GET  /admin/analytics           → Analytics HTML canvas
  GET  /admin/upload              → Upload HTML canvas
  GET  /api/sessions              → JSON list of all ADK sessions
  GET  /api/pending               → JSON list of sessions paused at a RequestInput
  POST /api/action/{sid}          → resume a paused session (approve/revise/reject)
  POST /api/upload                → ingest a document into the MCP vector store
"""

from __future__ import annotations

import asyncio
import csv
import io
import logging
import os
import time
from typing import Any

import httpx
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

ADK_BASE = os.getenv("ADK_BASE_URL", "http://127.0.0.1:8001")
APP_NAME = "trifstudx_agent"
DEFAULT_USER = "default-user"

# ---------------------------------------------------------------------------
# FastAPI app setup
# ---------------------------------------------------------------------------

app = FastAPI(title="Trifstudx — Teacher Dashboard", version="1.0.0")

# Setup CORS for Student UI (Vite) and development servers
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:7860", "http://127.0.0.1:7860", "http://localhost:5173", "http://127.0.0.1:5173", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Setup Jinja2 templates directory
templates_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
templates = Jinja2Templates(directory=templates_path)


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------

class ActionRequest(BaseModel):
    """Payload sent by the teacher to resume a paused session."""
    interrupt_id: str
    decision: str = "approve"   # "approve" | "revise" | "reject" | "safe" | "malicious"
    note: str = ""


class ConfigUpdateRequest(BaseModel):
    """Payload sent by the teacher to update dynamic configurations."""
    model_name: str
    weakness_threshold: float
    quiz_length: int
    plan_length: int


# ---------------------------------------------------------------------------
# ADK HTTP Helper routines
# ---------------------------------------------------------------------------

async def _adk_get(path: str) -> Any:
    """Performs a GET request to the ADK backend API."""
    url = f"{ADK_BASE}{path}"
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return resp.json()


async def _adk_post(path: str, payload: dict[str, Any]) -> Any:
    """Performs a POST request with a JSON payload to the ADK backend API."""
    url = f"{ADK_BASE}{path}"
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(url, json=payload)
        resp.raise_for_status()
        return resp.json()


def _enrich_session_events(session: dict[str, Any]) -> dict[str, Any]:
    """Extracts requested_inputs from the event trace function calls and populates ev['actions']['requested_inputs']."""
    events = session.get("events") or []
    for ev in events:
        req = {}
        content = ev.get("content") or {}
        parts = content.get("parts") or []
        for part in parts:
            fc = part.get("functionCall") or {}
            if fc.get("name") == "adk_request_input":
                args = fc.get("args") or {}
                interrupt_id = args.get("interruptId") or fc.get("id") or ""
                message = args.get("message") or ""
                if interrupt_id:
                    req[interrupt_id] = message
        
        if "actions" not in ev or ev["actions"] is None:
            ev["actions"] = {}
        ev["actions"]["requested_inputs"] = req

        # Populate top-level node_name by parsing nodeInfo.path
        node_info = ev.get("nodeInfo") or {}
        path = node_info.get("path") or ""
        node_name = ""
        if path:
            last_segment = path.split("/")[-1]
            node_name = last_segment.split("@")[0]
        ev["node_name"] = node_name
    return session


async def _get_enriched_sessions() -> list[dict[str, Any]]:
    """Fetches all sessions from the ADK server, then fetches full details (including events) for each in parallel."""
    try:
        sessions_raw = await _adk_get(f"/apps/{APP_NAME}/users/{DEFAULT_USER}/sessions")
        if isinstance(sessions_raw, dict):
            sessions_raw = sessions_raw.get("sessions", [])
    except Exception as exc:
        logger.warning("ADK sessions unavailable: %s", exc)
        return []

    async def fetch_full(s: dict[str, Any]) -> dict[str, Any]:
        sid = s.get("id")
        if not sid:
            return s
        try:
            detail = await _adk_get(f"/apps/{APP_NAME}/users/{DEFAULT_USER}/sessions/{sid}")
            return _enrich_session_events(detail)
        except Exception as exc:
            logger.warning("Failed to fetch full details for session %s: %s", sid, exc)
            return s

    enriched = await asyncio.gather(*(fetch_full(s) for s in sessions_raw))
    return enriched


# ---------------------------------------------------------------------------
# Template page rendering routes
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def command_center_root(request: Request):
    """Serve the main Command Center dashboard."""
    return templates.TemplateResponse(request=request, name="command_center.html")


@app.get("/admin/security", response_class=HTMLResponse)
async def security_log_page(request: Request):
    """Serve the security log dashboard page."""
    return templates.TemplateResponse(request=request, name="security.html")


@app.get("/admin/analytics", response_class=HTMLResponse)
async def analytics_page(request: Request):
    """Serve the analytics reporting page."""
    return templates.TemplateResponse(request=request, name="analytics.html")


@app.get("/admin/upload", response_class=HTMLResponse)
async def admin_upload_page(request: Request):
    """Serve the admin document upload and vector catalog manager."""
    return templates.TemplateResponse(request=request, name="upload.html")


# ---------------------------------------------------------------------------
# Core dashboard API endpoints
# ---------------------------------------------------------------------------

@app.get("/api/sessions")
async def list_sessions() -> JSONResponse:
    """Retrieves and enriches all active session records from the ADK backend.

    Enriched schema:
      [{session_id, alias, status, last_activity, score_pct, weaknesses_count, plan_status}]
    """
    try:
      sessions = await _get_enriched_sessions()
      
      enriched = []
      for s in sessions:
          sid = s.get("id", "")
          state = s.get("state") or {}
          events = s.get("events") or []

          # Determine status
          status = "Active"
          is_paused = False
          is_completed = any(e.get("node_name") == "study_plan_deliver" for e in events)
          
          # Walk events in reverse to check pending interrupts
          for ev in reversed(events):
              actions = ev.get("actions") or {}
              requested = actions.get("requested_inputs") or {}
              if requested:
                  is_paused = True
                  first_key = next(iter(requested.keys()))
                  if "security" in first_key.lower():
                      status = "Flagged"
                  else:
                      status = "Pending"
                  break

          if not is_paused:
              status = "Completed" if is_completed else "Active"

          # Extract score pct
          history = state.get("historical_quizzes") or []
          latest_quiz = history[-1] if history else {}
          score_pct = latest_quiz.get("score_pct", 0.0)

          # Extract weakness count
          weak_report = state.get("latest_weakness_report") or {}
          weak_count = len(weak_report.get("weaknesses") or [])

          # Plan status
          plan_status = "Not Started"
          if is_completed:
              plan_status = "Approved"
          elif is_paused and status == "Pending":
              plan_status = "Pending"
          elif state.get("revision_note"):
              plan_status = "Under Revision"

          enriched.append({
              **s,
              "session_id": sid,
              "alias": f"Student #{sid[:8]}",
              "status": status,
              "last_activity": s.get("last_update_time", ""),
              "score_pct": score_pct,
              "weaknesses_count": weak_count,
              "plan_status": plan_status,
              "last_update": s.get("last_update_time", ""),
              "event_count": len(events)
          })
      return JSONResponse(content=enriched)
    except Exception as exc:
        logger.warning("Failed to enrich sessions: %s", exc)
        return JSONResponse(content=[], status_code=200)


@app.get("/api/sessions/{session_id}")
@app.get("/api/session/{session_id}")
async def get_session(session_id: str) -> JSONResponse:
    """Retrieves details of a single session."""
    try:
        session = await _adk_get(
            f"/apps/{APP_NAME}/users/{DEFAULT_USER}/sessions/{session_id}"
        )
        return JSONResponse(content=_enrich_session_events(session))
    except Exception as exc:
        logger.error("Failed to fetch session %s: %s", session_id, exc)
        raise HTTPException(status_code=502, detail=str(exc))


@app.post("/api/sessions")
async def create_session() -> JSONResponse:
    """Creates a new study session in the ADK backend."""
    print(f"\033[96m📊 [DASHBOARD API] POST /api/sessions | Initializing a new study session in ADK backend...\033[0m", flush=True)
    try:
        session = await _adk_post(
            f"/apps/{APP_NAME}/users/{DEFAULT_USER}/sessions",
            {}
        )
        sid = session.get("id", "unknown")
        print(f"\033[92m📊 [DASHBOARD API] POST /api/sessions | Session initialized successfully. ID: {sid}\033[0m", flush=True)
        return JSONResponse(content=session)
    except Exception as exc:
        logger.error("Failed to create ADK session: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc))


@app.post("/api/run_sse")
async def run_sse_proxy(request: Request) -> StreamingResponse:
    """Proxies streaming runner calls locally."""
    try:
        body = await request.json()
        async def event_generator():
            async with httpx.AsyncClient(timeout=None) as client:
                async with client.stream(
                    "POST",
                    f"{ADK_BASE}/run_sse",
                    json=body
                ) as response:
                    async for chunk in response.aiter_bytes():
                        yield chunk
        return StreamingResponse(event_generator(), media_type="text/event-stream")
    except Exception as exc:
        logger.error("Failed to proxy run_sse: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/pending")
async def list_pending() -> JSONResponse:
    """Scans and extracts pending Human-In-The-Loop review requests."""
    sessions_raw = await _get_enriched_sessions()

    pending = []
    for s in sessions_raw:
        sid = s.get("id", "")
        events = s.get("events", [])
        if not events:
            continue

        for ev in reversed(events):
            actions = ev.get("actions") or {}
            requested_inputs = actions.get("requested_inputs") or {}
            if not requested_inputs:
                continue

            interrupt_id, message = next(iter(requested_inputs.items()))
            kind = "study_plan_approval"
            if "security" in interrupt_id.lower() or "escalat" in interrupt_id.lower():
                kind = "security_escalation"

            pending.append({
                "session_id": sid,
                "interrupt_id": interrupt_id,
                "kind": kind,
                "summary": (message or "")[:400],
                "state": s.get("state", {}),
            })
            break # only the latest interrupt per session

    return JSONResponse(content=pending)


@app.post("/api/action/{session_id}")
async def take_action(session_id: str, body: ActionRequest) -> JSONResponse:
    """Submits the teacher's decision to resume paused execution."""
    print(f"\033[93m📊 [DASHBOARD API] POST /api/action/{session_id} | Decision: '{body.decision}' | Interrupt: {body.interrupt_id} | Note: '{body.note}'\033[0m", flush=True)
    # Determine the payload format expected by the node
    if body.interrupt_id.startswith("security"):
        # True is approved (marked safe), False is rejected (raises ValueError)
        approved = body.decision in ("approve", "safe", "true")
        response_content: Any = {"approved": approved}
    elif body.interrupt_id.startswith("study_plan"):
        response_content = {"decision": body.decision, "note": body.note}
    else:
        # Quiz answer (ans_X). Pass selection letter wrapped in a dict
        response_content = {"response": body.decision}

    resume_payload = {
        "app_name": APP_NAME,
        "user_id": DEFAULT_USER,
        "session_id": session_id,
        "new_message": {
            "role": "user",
            "parts": [
                {
                    "function_response": {
                        "id": body.interrupt_id,
                        "name": "adk_request_input",
                        "response": response_content,
                    }
                }
            ],
        },
        "streaming": False,
    }

    try:
        result = await _adk_post("/run", resume_payload)
        print(f"\033[92m📊 [DASHBOARD API] POST /api/action/{session_id} | Session resumed successfully in ADK backend.\033[0m", flush=True)
        return JSONResponse(content={"status": "resumed", "result": result})
    except Exception as exc:
        logger.error("Failed to resume session %s: %s", session_id, exc)
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/analytics")
async def get_analytics_dashboard(limit: int = 50) -> JSONResponse:
    """Aggregates active study metrics, weakness subtopics, and activity events."""
    sessions = await _get_enriched_sessions()

    active_sessions = len(sessions)
    pending_approvals = 0
    security_flags = 0
    plans_approved = 0
    score_sums = 0.0
    score_counts = 0
    
    weakness_counts = {}
    activity_feed = []

    for s in sessions:
        sid = s.get("id", "")
        state = s.get("state") or {}
        events = s.get("events") or []

        # Find status and interrupts
        is_paused = False
        topic = state.get("topic", "General study")
        
        for ev in reversed(events):
            actions = ev.get("actions") or {}
            requested = actions.get("requested_inputs") or {}
            if requested:
                is_paused = True
                first_key = next(iter(requested.keys()))
                if "security" in first_key.lower():
                    security_flags += 1
                else:
                    pending_approvals += 1
                break

        is_delivered = any(e.get("node_name") == "study_plan_deliver" for e in events)
        if is_delivered:
            plans_approved += 1

        # Calculate scores
        history = state.get("historical_quizzes") or []
        if history:
            latest = history[-1]
            score_sums += latest.get("score_pct", 0.0)
            score_counts += 1
            
            activity_feed.append({
                "type": "quiz",
                "description": f"Student #{sid[:8]} completed quiz on '{topic}' with score {latest.get('score_pct')}%",
                "timestamp": latest.get("timestamp") or "Today"
            })
        else:
            activity_feed.append({
                "type": "quiz",
                "description": f"Student #{sid[:8]} started new quiz on '{topic}'",
                "timestamp": "Today"
            })

        if is_paused:
            activity_feed.append({
                "type": "security" if security_flags > 0 else "plan",
                "description": f"Review checkpoint triggered for Student #{sid[:8]}",
                "timestamp": "Pending"
            })

        # Count weakness entries
        report = state.get("latest_weakness_report") or {}
        for w in report.get("weaknesses") or []:
            sub = w.get("topic", "General")
            weakness_counts[sub] = weakness_counts.get(sub, 0) + 1

    # Weakness topics array
    weakness_topics = [{"topic": k, "count": v} for k, v in weakness_counts.items()]
    weakness_topics.sort(key=lambda x: x["count"], reverse=True)

    # Sort activity feed
    activity_feed.reverse()

    kpis = {
        "active_sessions": active_sessions,
        "pending_approvals": pending_approvals,
        "security_flags": security_flags,
        "plans_approved": plans_approved,
        "avg_score": (score_sums / score_counts) if score_counts > 0 else 75.0
    }

    return JSONResponse(content={
        "kpis": kpis,
        "weakness_topics": weakness_topics[:5],
        "activity_feed": activity_feed[:limit]
    })


@app.get("/api/security/events")
async def get_security_log_events(page: int = 1, limit: int = 50, type: str = "", status: str = "") -> JSONResponse:
    """Compiles a list of security audit records across all active sessions."""
    sessions = await _get_enriched_sessions()

    security_events = []
    
    for s in sessions:
        sid = s.get("id", "")
        state = s.get("state") or {}
        events = s.get("events") or []

        # 1. Look for Presidio redacted PII categories
        redacted = state.get("redacted_categories") or []
        if redacted:
            security_events.append({
                "id": f"pii_{sid}",
                "timestamp": s.get("last_update_time") or "Today",
                "type": "PII",
                "session_alias": f"Student #{sid[:8]}",
                "entities": redacted,
                "resolution": "Cleared",
                "resolved_by": "System Presidio",
                "flagged_text": f"Scrubbed sensitive PII ({', '.join(redacted)}) from free text input."
            })

        # 2. Look for prompt injections
        for ev in reversed(events):
            actions = ev.get("actions") or {}
            requested = actions.get("requested_inputs") or {}
            if "security_escalation" in requested:
                res = "Pending"
                # Check if it was resolved in later events
                has_safe = any("[Security Audit: Input reviewed and marked SAFE]" in str(e.get("content")) for e in events)
                has_viol = any("[Security violation detected]" in str(e.get("content")) for e in events)
                
                if has_safe:
                    res = "Cleared"
                elif has_viol:
                    res = "Discarded"

                security_events.append({
                    "id": f"inj_{sid}",
                    "timestamp": ev.get("create_time") or "Today",
                    "type": "Injection",
                    "session_alias": f"Student #{sid[:8]}",
                    "entities": ["Injection Alert"],
                    "resolution": res,
                    "resolved_by": "Moderator" if res != "Pending" else None,
                    "flagged_text": requested["security_escalation"]
                })
                break

    # Apply filters
    filtered = security_events
    if type:
        filtered = [x for x in filtered if x["type"].lower() == type.lower()]
    if status:
        if status.lower() == "pending":
            filtered = [x for x in filtered if x["resolution"].lower() == "pending"]
        else:
            filtered = [x for x in filtered if x["resolution"].lower() != "pending"]

    return JSONResponse(content=filtered[(page-1)*limit:page*limit])


@app.get("/api/export/security")
async def export_security_log_csv() -> StreamingResponse:
    """Exports compiled security events as a CSV download."""
    # Build list of logs
    sessions = await _get_enriched_sessions()

    csv_data = io.StringIO()
    writer = csv.writer(csv_data)
    writer.writerow(["Timestamp", "Session ID", "Event Type", "Identified Entities", "Resolution", "Audited By"])

    for s in sessions:
        sid = s.get("id", "")
        state = s.get("state") or {}
        
        redacted = state.get("redacted_categories") or []
        if redacted:
            writer.writerow(["Today", sid, "PII", ", ".join(redacted), "Resolved/Redacted", "System Presidio"])

    csv_data.seek(0)
    return StreamingResponse(
        io.BytesIO(csv_data.getvalue().encode("utf-8")),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=security_log.csv"}
    )


@app.post("/api/export/pdf/{session_id}")
async def export_study_plan_pdf(session_id: str) -> StreamingResponse:
    """Generates a downloadable PDF version of the study plan."""
    try:
        session = await _adk_get(
            f"/apps/{APP_NAME}/users/{DEFAULT_USER}/sessions/{session_id}"
        )
        state = session.get("state") or {}
        events = session.get("events") or []

        # Find plan
        plan = None
        for i in reversed(range(len(events))):
            if events[i].get("output") and events[i]["output"].get("days"):
                plan = events[i]["output"]
                break

        if not plan:
            raise HTTPException(status_code=404, detail="Study plan not found.")

        plan_data = dict(plan)
        plan_data["session_id"] = session_id
        if "topic" not in plan_data:
            plan_data["topic"] = state.get("topic", "Study roadmap")
        
        history = state.get("historical_quizzes") or []
        if history and "quiz_score_pct" not in plan_data:
            plan_data["quiz_score_pct"] = history[-1].get("score_pct", 0)
            if "question_results" not in plan_data:
                plan_data["question_results"] = history[-1].get("questions", [])
            
        report = state.get("latest_weakness_report") or {}
        if report and "weaknesses" not in plan_data:
            plan_data["weaknesses"] = report.get("weaknesses", [])

        from trifstudx_agent.pdf_export import generate_study_plan_pdf
        pdf_bytes = generate_study_plan_pdf(plan_data)
        
        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=study_plan_{session_id}.pdf"}
        )
    except Exception as exc:
        logger.error("PDF generation failed: %s", exc)
        raise HTTPException(status_code=500, detail="Failed to compile PDF roadmap")


@app.post("/api/upload")
async def upload_document(file: UploadFile = File(None), text_content: str = Form(None)) -> JSONResponse:
    """Ingests files into vector store via the vector sub-app."""
    async with httpx.AsyncClient(timeout=60) as client:
        if file is not None and file.filename:
            print(f"\033[92m📊 [DASHBOARD API] POST /api/upload | Ingesting File: '{file.filename}' to MCP vector store...\033[0m", flush=True)
            content = await file.read()
            resp = await client.post(
                f"{ADK_BASE}/mcp_server/upload",
                files={"file": (file.filename, content, file.content_type)},
            )
        elif text_content is not None:
            print(f"\033[92m📊 [DASHBOARD API] POST /api/upload | Ingesting Raw Text Content to MCP vector store...\033[0m", flush=True)
            resp = await client.post(
                f"{ADK_BASE}/mcp_server/upload",
                data={"text_content": text_content},
            )
        else:
            print(f"\033[91m📊 [DASHBOARD API] POST /api/upload | Failed: No file or text provided\033[0m", flush=True)
            return JSONResponse(content={"error": "Must provide file or text"}, status_code=400)
    print(f"\033[92m📊 [DASHBOARD API] POST /api/upload | Ingestion request completed with status: {resp.status_code}\033[0m", flush=True)
    return JSONResponse(content=resp.json(), status_code=resp.status_code)


@app.get("/api/config")
async def get_config() -> JSONResponse:
    """Retrieves the current agent configuration parameters."""
    from trifstudx_agent.config import load_config
    return JSONResponse(content=load_config())


@app.post("/api/config")
async def update_config(body: ConfigUpdateRequest) -> JSONResponse:
    """Updates the agent configuration parameters and forces config reload."""
    print(f"\033[93m📊 [DASHBOARD API] POST /api/config | Updating settings: model={body.model_name}, weakness_threshold={body.weakness_threshold}, quiz_len={body.quiz_length}, plan_len={body.plan_length}\033[0m", flush=True)
    from trifstudx_agent.config import CONFIG_FILE, load_config
    import json
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "MODEL_NAME": body.model_name,
                "WEAKNESS_THRESHOLD": body.weakness_threshold,
                "QUIZ_LENGTH": body.quiz_length,
                "PLAN_LENGTH": body.plan_length
            }, f, indent=2)
        
        import importlib
        import trifstudx_agent.config
        importlib.reload(trifstudx_agent.config)
        print(f"\033[92m📊 [DASHBOARD API] POST /api/config | Configuration updated successfully.\033[0m", flush=True)
        return JSONResponse(content={"status": "success", "config": load_config()})
    except Exception as e:
        logger.error("Failed to update config: %s", e)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/document/topics")
async def get_document_topics() -> JSONResponse:
    """Uses Groq to extract the core study topics from the uploaded document chunks."""
    import json
    idx_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "mcp_server",
        "index.json"
    )
    if not os.path.exists(idx_path):
        return JSONResponse(content={"topics": []})
    
    try:
        with open(idx_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, list) or not data:
                return JSONResponse(content={"topics": []})
            
            # Combine first few chunks
            chunks_text = []
            char_count = 0
            for item in data:
                text = item.get("text", "") if isinstance(item, dict) else str(item)
                if text:
                    chunks_text.append(text)
                    char_count += len(text)
                    if char_count > 10000:
                        break
            
            if not chunks_text:
                return JSONResponse(content={"topics": []})
            
            combined_text = "\n\n".join(chunks_text)
            
            from groq import Groq
            from trifstudx_agent.config import load_config
            
            api_key = os.environ.get("GROQ_API_KEY")
            if not api_key:
                return JSONResponse(content={"topics": []})
                
            cfg = load_config()
            model_name = cfg.get("MODEL_NAME", "llama3-70b-8192")
            
            client = Groq(api_key=api_key)
            prompt = (
                "Identify 3 to 5 core study topics or themes covered in the following text. "
                "Return them strictly as a JSON array of strings under the key 'topics'.\n\n"
                f"Text:\n{combined_text}"
            )
            
            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": "You are a helpful teaching assistant. Return your answer strictly as JSON matching: {\"topics\": [\"Topic 1\", \"Topic 2\", ...]}"},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            res_data = json.loads(response.choices[0].message.content)
            return JSONResponse(content={"topics": res_data.get("topics", [])})
            
    except Exception as e:
        logger.error("Failed to extract document topics: %s", e)
        return JSONResponse(content={"topics": []})


@app.get("/api/document/analysis")
async def get_document_analysis() -> JSONResponse:
    """Uses Groq to analyze the uploaded document chunks and returns a structured analysis report."""
    import json
    idx_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "mcp_server",
        "index.json"
    )
    if not os.path.exists(idx_path):
        return JSONResponse(content={"status": "empty", "analysis": "No documents have been uploaded or indexed yet. Please upload a study material first."})
    
    try:
        with open(idx_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, list) or not data:
                return JSONResponse(content={"status": "empty", "analysis": "No documents have been uploaded or indexed yet. Please upload a study material first."})
            
            # Combine text chunks up to a safe limit
            chunks_text = []
            char_count = 0
            for item in data:
                text = item.get("text", "") if isinstance(item, dict) else str(item)
                if text:
                    chunks_text.append(text)
                    char_count += len(text)
                    if char_count > 15000:  # limit to ~15k characters
                        break
            
            if not chunks_text:
                return JSONResponse(content={"status": "empty", "analysis": "No text content found in the uploaded documents."})
            
            combined_text = "\n\n---\n\n".join(chunks_text)
            
            # Call Groq
            from groq import Groq
            from trifstudx_agent.config import load_config
            
            api_key = os.environ.get("GROQ_API_KEY")
            if not api_key:
                return JSONResponse(content={"status": "error", "analysis": "GROQ_API_KEY environment variable is not configured."})
            
            cfg = load_config()
            model_name = cfg.get("MODEL_NAME", "llama3-70b-8192")
            
            client = Groq(api_key=api_key)
            prompt = (
                "You are an expert academic tutor. Below is the text content from the chunks of an uploaded study document:\n\n"
                f"{combined_text}\n\n"
                "Please provide a comprehensive, highly-structured, and detailed educational analysis of this document. "
                "Outline the core themes, main technical concepts, structure, and high-yield study focus areas. Use clean Markdown formatting."
            )
            
            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": "You are a helpful study advisor. Provide detailed, well-formatted educational analyses of documents in Markdown."},
                    {"role": "user", "content": prompt}
                ]
            )
            
            analysis_text = response.choices[0].message.content
            return JSONResponse(content={"status": "success", "analysis": analysis_text})
            
    except Exception as e:
        logger.error("Failed to generate document analysis: %s", e)
        return JSONResponse(content={"status": "error", "analysis": f"Failed to generate analysis: {str(e)}"}, status_code=500)


@app.get("/api/chunks")
async def get_chunks(query: str = "") -> JSONResponse:
    """Searches the vector store chunks database."""
    import json
    idx_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "mcp_server",
        "index.json"
    )
    if not os.path.exists(idx_path):
        return JSONResponse(content={"total_chunks": 0, "filtered_chunks": 0, "chunks": []})
    try:
        with open(idx_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            chunks = []
            if not isinstance(data, list):
                data = []
            for item in data:
                if isinstance(item, str):
                    text = item
                else:
                    text = item.get("text", "")
                if not query or query.lower() in text.lower():
                    chunks.append({
                        "text": text,
                        "length": len(text),
                        "words": len(text.split())
                    })
            return JSONResponse(content={
                "total_chunks": len(data),
                "filtered_chunks": len(chunks),
                "chunks": chunks[:100]
              })
    except Exception as e:
        logger.error("Failed to load RAG index chunks: %s", e)
        return JSONResponse(content={"error": str(e)}, status_code=500)


@app.get("/health")
async def health_check() -> dict[str, Any]:
    """Returns application health status."""
    return {"status": "ok", "ts": time.time()}


# Main execution
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
