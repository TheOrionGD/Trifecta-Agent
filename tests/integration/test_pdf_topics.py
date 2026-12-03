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
"""Integration tests for RAG PDF ingestion and reconfigured dashboard endpoints."""

import json
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from typing import Any

import pytest
import requests

from mcp_server.server import INDEX_FILE

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DASHBOARD_URL = "http://127.0.0.1:8080"
ADK_URL = "http://127.0.0.1:8001"
PDF_PATH = "SSA OE HARIPRAKASH_merged.pdf"
BACKUP_FILE = INDEX_FILE + ".bak"


def log_output(pipe: Any, log_func: Any) -> None:
    """Log the output from the given pipe stream."""
    for line in iter(pipe.readline, ""):
        log_func(line.strip())


def start_adk_server() -> subprocess.Popen[str]:
    """Start the FastAPI ADK app in a subprocess."""
    command = [
        sys.executable,
        "-m",
        "uvicorn",
        "trifstudx_agent.fast_api_app:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8001",
    ]
    env = os.environ.copy()
    env["INTEGRATION_TEST"] = "TRUE"
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        env=env,
    )
    threading.Thread(
        target=log_output, args=(process.stdout, logger.info), daemon=True
    ).start()
    threading.Thread(
        target=log_output, args=(process.stderr, logger.error), daemon=True
    ).start()
    return process


def start_dashboard_server() -> subprocess.Popen[str]:
    """Start the dashboard server in a subprocess."""
    command = [
        sys.executable,
        "-m",
        "uvicorn",
        "trifstudx_agent.dashboard:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8080",
    ]
    env = os.environ.copy()
    env["ADK_BASE_URL"] = ADK_URL
    process = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        env=env,
    )
    threading.Thread(
        target=log_output, args=(process.stdout, logger.info), daemon=True
    ).start()
    threading.Thread(
        target=log_output, args=(process.stderr, logger.error), daemon=True
    ).start()
    return process


def wait_for_url(url: str, timeout: int = 45) -> bool:
    """Wait for the given URL to return a status code of 200."""
    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                return True
        except requests.RequestException:
            pass
        time.sleep(1)
    return False


@pytest.fixture(scope="module", autouse=True)
def index_backup_fixture() -> Iterator[None]:
    """Backup index.json before testing, restore it after."""
    if os.path.exists(INDEX_FILE):
        shutil.copyfile(INDEX_FILE, BACKUP_FILE)
        os.remove(INDEX_FILE)

    yield

    if os.path.exists(INDEX_FILE):
        os.remove(INDEX_FILE)
    if os.path.exists(BACKUP_FILE):
        shutil.copyfile(BACKUP_FILE, INDEX_FILE)
        os.remove(BACKUP_FILE)


@pytest.fixture(scope="module")
def servers_fixture(request: Any) -> Iterator[None]:
    """Start ADK and Dashboard servers for integration testing."""
    logger.info("Starting ADK server...")
    adk_process = start_adk_server()
    assert wait_for_url(f"{ADK_URL}/mcp_server/docs"), "ADK server failed to start"

    logger.info("Starting Dashboard server...")
    dashboard_process = start_dashboard_server()
    assert wait_for_url(f"{DASHBOARD_URL}/"), "Dashboard server failed to start"

    def stop_servers() -> None:
        logger.info("Stopping servers...")
        dashboard_process.terminate()
        adk_process.terminate()
        dashboard_process.wait()
        adk_process.wait()

    request.addfinalizer(stop_servers)
    yield


def test_pdf_ingestion_and_search(servers_fixture: Any) -> None:
    """Test PDF ingestion via dashboard and verify document search."""
    # 1. Verify PDF file exists
    assert os.path.exists(PDF_PATH), f"PDF file not found at {PDF_PATH}"

    # 2. Ingest the PDF via Dashboard /api/upload
    logger.info("Uploading PDF via Dashboard API...")
    with open(PDF_PATH, "rb") as f:
        files = {"file": (PDF_PATH, f, "application/pdf")}
        response = requests.post(f"{DASHBOARD_URL}/api/upload", files=files, timeout=60)

    assert response.status_code == 200
    res_data = response.json()
    assert res_data["status"] == "success"
    assert res_data["chunks_added"] > 0
    logger.info(f"Ingestion successful: added {res_data['chunks_added']} chunks")

    # 3. Test that direct search via MCP vector store works for "ethics"
    from mcp_server.server import search_documents
    search_results = search_documents(
        "psychological and ethical concerns from emotional dependence on AI",
        top_k=3
    )
    # Check that search results returned valid list of strings containing PDF content
    assert len(search_results) > 0
    assert any("dependence" in str(item).lower() or "ethical" in str(item).lower() for item in search_results)
    logger.info("RAG search verified successfully")


def test_dashboard_reconfigured_endpoints(servers_fixture: Any) -> None:
    """Test session creation, retrieval, listing, and SSE running via dashboard."""
    # 1. Create a session via POST /api/sessions
    create_response = requests.post(f"{DASHBOARD_URL}/api/sessions", json={}, timeout=10)
    assert create_response.status_code == 200
    session_data = create_response.json()
    assert "id" in session_data
    session_id = session_data["id"]
    logger.info(f"Session created: {session_id}")

    # 2. Get the specific session details via the new GET /api/sessions/{session_id}
    session_response = requests.get(f"{DASHBOARD_URL}/api/sessions/{session_id}", timeout=10)
    assert session_response.status_code == 200
    session_details = session_response.json()
    assert session_details["id"] == session_id
    assert "events" in session_details
    logger.info("Session details retrieved successfully")

    # 3. List all sessions via GET /api/sessions and verify the format
    list_response = requests.get(f"{DASHBOARD_URL}/api/sessions", timeout=10)
    assert list_response.status_code == 200
    sessions_list = list_response.json()
    assert len(sessions_list) > 0
    
    # Verify both full original fields (events) and dashboard specific fields are returned
    matching_session = next((s for s in sessions_list if s["id"] == session_id), None)
    assert matching_session is not None
    assert "events" in matching_session
    assert "event_count" in matching_session
    assert "last_update" in matching_session
    logger.info("Session list and format verified successfully")

    # 4. Stream response via POST /api/run_sse proxy
    run_payload = {
        "app_name": "trifstudx_agent",
        "user_id": "default-user",
        "session_id": session_id,
        "new_message": {"role": "user", "parts": [{"text": "Hi!"}]},
        "streaming": True,
    }
    run_response = requests.post(
        f"{DASHBOARD_URL}/api/run_sse",
        json=run_payload,
        stream=True,
        timeout=10,
    )
    assert run_response.status_code == 200
    
    events = []
    for line in run_response.iter_lines():
        if line:
            line_str = line.decode("utf-8")
            if line_str.startswith("data: "):
                events.append(json.loads(line_str[6:]))
                
    assert len(events) > 0
    logger.info("SSE run proxy verified successfully")
