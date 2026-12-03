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

import warnings
warnings.filterwarnings("ignore", category=UserWarning)

import contextlib
import logging
import os
from collections.abc import AsyncIterator
from typing import Any

from a2a.server.tasks import InMemoryTaskStore
from dotenv import load_dotenv
from fastapi import FastAPI
from google.adk.cli.fast_api import get_fast_api_app
from google.adk.runners import Runner

from trifstudx_agent.app_utils import services
from trifstudx_agent.app_utils.a2a import attach_a2a_routes
from trifstudx_agent.app_utils.telemetry import setup_telemetry
from trifstudx_agent.app_utils.typing import Feedback

load_dotenv()
setup_telemetry()

logging.basicConfig(level=logging.INFO)
class StandardLogger:
    """Standard structured logger for application events."""

    def log_struct(self, data: dict[str, Any], severity: str = "INFO") -> None:
        """Logs a structured dictionary as a formatted string.

        Args:
            data: The key-value telemetry data to log.
            severity: The severity level string (e.g. INFO, WARNING).
        """
        logging.info(f"[{severity}] {data}")

logger: StandardLogger = StandardLogger()
allow_origins: list[str] | None = (
    os.getenv("ALLOW_ORIGINS", "").split(",") if os.getenv("ALLOW_ORIGINS") else None
)

AGENT_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Manages FastAPI lifespan context, initializing the ADK runner and A2A routes.

    Args:
        app: The FastAPI application instance.
    """
    from trifstudx_agent.agent import app as adk_app
    from trifstudx_agent.agent import root_agent

    runner = Runner(
        app=adk_app,
        session_service=services.get_session_service(),
        artifact_service=services.get_artifact_service(),
        auto_create_session=True,
    )
    app.state.runner = runner
    app.state.agent_app_name = adk_app.name
    await attach_a2a_routes(
        app,
        agent=root_agent,
        runner=runner,
        task_store=InMemoryTaskStore(),
        rpc_path=f"/a2a/{adk_app.name}",
    )
    yield


from google.adk.cli.utils.agent_loader import AgentLoader

class SafeAgentLoader(AgentLoader):
    def list_agents(self) -> list[str]:
        return ["trifstudx_agent"]

app: FastAPI = get_fast_api_app(
    agents_dir=AGENT_DIR,
    agent_loader=SafeAgentLoader(AGENT_DIR),
    web=True,
    artifact_service_uri=services.ARTIFACT_SERVICE_URI,
    allow_origins=allow_origins,
    session_service_uri=services.SESSION_SERVICE_URI,
    otel_to_cloud=False,
    lifespan=lifespan,
)
app.title = "trifstudx-agent"
app.description = "API for interacting with the Agent trifstudx-agent"

# Mount the MCP document ingestion API sub-app
from mcp_server.server import mcp_api
app.mount("/mcp_server", mcp_api)


@app.post("/feedback")
def collect_feedback(feedback: Feedback) -> dict[str, str]:
    """Collect and log session feedback.

    Args:
        feedback: The Feedback data object containing scores and text notes.

    Returns:
        A dictionary containing the status result.
    """
    logger.log_struct(feedback.model_dump(), severity="INFO")
    return {"status": "success"}


@app.get("/api/session/{session_id}/export-pdf")
async def export_study_plan_pdf(session_id: str) -> Any:
    """Stream a downloadable PDF of the session's study plan.

    Fetches the study plan JSON stored in ADK session state under the key
    ``latest_study_plan``, renders it server-side with ReportLab, and
    returns it as an ``application/pdf`` attachment.

    Args:
        session_id: The ADK session identifier.

    Returns:
        A StreamingResponse containing the PDF bytes.

    Raises:
        HTTPException 404: if the session or study plan cannot be found.
        HTTPException 500: if PDF generation fails.
    """
    import io as _io

    from fastapi import HTTPException
    from fastapi.responses import StreamingResponse

    from trifstudx_agent.pdf_export import generate_study_plan_pdf

    # Retrieve session from the ADK session service
    try:
        session_service = services.get_session_service()
        agent_app_name = app.state.agent_app_name
        session = await session_service.get_session(
            app_name=agent_app_name,
            user_id="",          # ADK in-memory store ignores user_id
            session_id=session_id,
        )
    except Exception as exc:
        logger.log_struct(
            {"event": "export_pdf_session_error", "session_id": session_id,
             "error": str(exc)},
            severity="WARNING",
        )
        session = None

    plan_data: dict | None = None

    if session is not None:
        state = getattr(session, "state", {}) or {}
        plan_data = state.get("latest_study_plan")

    # Fallback: try reading directly from the REST session endpoint that
    # the frontend already uses (events[].output.days)
    if plan_data is None:
        logger.log_struct(
            {"event": "export_pdf_no_plan", "session_id": session_id},
            severity="WARNING",
        )
        raise HTTPException(
            status_code=404,
            detail="Study plan not found for this session. "
                   "Please generate a study plan first.",
        )

    # Inject session_id for the cover page metadata
    plan_data = dict(plan_data)
    plan_data.setdefault("session_id", session_id)

    try:
        pdf_bytes = generate_study_plan_pdf(plan_data)
    except Exception as exc:
        logger.log_struct(
            {"event": "export_pdf_render_error", "session_id": session_id,
             "error": str(exc)},
            severity="ERROR",
        )
        raise HTTPException(
            status_code=500,
            detail=f"PDF generation failed: {exc}",
        ) from exc

    filename = f"study-plan-{session_id[:8]}.pdf"
    return StreamingResponse(
        _io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# Main execution
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)

