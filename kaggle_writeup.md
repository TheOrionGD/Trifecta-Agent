# Trifecta AI: A Production-Grade Multi-Agent System for Personalised Adaptive Learning

**Capstone Writeup — Kaggle's 5-Day AI Agents: Intensive Vibe Coding Course with Google**

* **Track Selection**: Interactive Vibe Coding Track / Capstone Project Track
* **Subtitle**: An adaptive multi-agent AI trifecta built with Google ADK 2.0 and Groq to diagnose weaknesses and design personalized study plans.

---

## 1. Executive Summary

Trifecta AI is a production-grade, multi-agent tutoring system designed to eliminate study inefficiencies by diagnosing knowledge gaps, adaptively quizzing students, tracking persistent learning weaknesses, and generating tailored study schedules. 

Built using the **Google Agent Development Kit (ADK) 2.0**, **FastAPI**, and **HTML5/CSS3 SPA**, the system leverages **Groq (Llama 3)** to orchestrate specialist sub-agents. It demonstrates production-level reliability by enforcing a rigorous 7-phase architecture (Ingestion → Hygiene → Security → Routing → LLM Loop → Human-in-the-Loop [HITL] → Resolution). The system cleanses Personally Identifiable Information (PII) using Microsoft Presidio patterns, intercepts prompt injections, adapts quiz difficulty dynamically, and introduces critical HITL checkpoints for moderator security audit and parent/teacher study plan approval.

---

## 2. Problem Definition & Real-World Motivation

The primary bottleneck in modern self-directed education is not the availability of information, but the efficiency of its retrieval and retention. Students frequently suffer from the **"illusion of competence"** — the cognitive bias where repeatedly reading textbook material creates a false sense of mastery. Research in cognitive science demonstrates that active recall (testing oneself) and spaced repetition are exponentially more effective than passive reading.

However, existing automated tutoring tools suffer from several severe limitations:
1. **One-Size-Fits-All Quizzing**: Traditional tools generate static question pools that fail to adapt when a student is struggling or flying through the material.
2. **Context Blindness**: Chatbots do not maintain structured state regarding which specific sub-topics a student has failed to grasp over time.
3. **No Safety Guardrails**: Free-form LLM tutors are vulnerable to prompt injections, allowing students to trick the AI into giving them answers or bypassing the curriculum.
4. **Lack of Personalised Scheduling**: When gaps are identified, students are left to manually schedule reviews, leading to decision fatigue.

Trifecta AI solves these challenges by combining stateful memory, adaptive question generation, strict validation pipelines, and a structured study planner.

---

## 3. Why Agents? The Case for a Multi-Agent Architecture

A standard chatbot is stateless and reactive; it cannot manage complex workflows that span multiple modalities (reading documents, testing, tracking, and scheduling). Building this as a monolithic system creates a bloated prompt that leads to context drift and execution errors. 

To solve this, Trifecta AI models the learning process as a collaborative network of **specialist agents** coordinated by a central orchestrator:

The user interacts with the system through the User Interface (either the HTML5 Single Page Application or the Gradio Developer UI). The student's input is received by the central orchestrator workflow (`root_agent`), which routes the request and delegates tasks to specialist sub-agent nodes: `quiz_agent` for adaptive testing, `weakness_tracker` for progress analytics, or `study_plan_generator` for study scheduling.

1. **root_agent (Root Orchestrator)**: Intercepts user inputs, manages state propagation across the workflow graph, and delegates to the appropriate node.
2. **quiz_agent (Quiz Master)**: Generates structured, syllabus-aligned multiple-choice questions grounded in ingested text and evaluates responses, adapting difficulty dynamically.
3. **weakness_tracker (Learning Analyst)**: Examines the historical quiz responses in the session context, calculates rolling subtopic accuracies, and flags areas below 60% proficiency.
4. **study_plan_generator (Personal Tutor)**: Consumes the list of weak subtopics, RAG documents, and parent/teacher revision feedback to design a day-by-day study schedule.

By isolating concerns, each agent remains focused, runs smaller prompts, and handles specific tools, increasing execution accuracy.

---

## 4. System Architecture: The 7-Phase Production Pipeline

Trifecta AI is structured around a strict 7-phase data pipeline, ensuring security and consistency on every request:

Each user request is processed sequentially through seven execution phases:
1. **Ingestion**: The raw text, local PDF, or web URL is parsed using the FastMCP server.
2. **Hygiene**: Personally Identifiable Information (PII) is identified and scrubbed.
3. **Security**: Inputs are scanned for prompt injections and malicious instructions.
4. **Routing**: The Coordinator classifies the request and directs it to the correct specialist sub-agent.
5. **LLM Reasoning & Tool Loop**: The selected agent invokes the necessary tools and runs the LLM execution loop.
6. **Human-in-the-Loop**: The execution halts to request parent/teacher approval for the study plan or moderator approval for security escalations.
7. **Resolution**: The system displays the final response and updates the persistent session state.

### Phase 1: Ingestion
Ingestion supports uploading PDFs, entering text, or providing raw web URLs. For structured documents, a compliant **Model Context Protocol (MCP)** server (`mcp_server/server.py`) using `FastMCP` exposes two tools: `ingest_pdf` (reading text via `PdfReader`) and `ingest_url` (scraping pages via `requests` and `BeautifulSoup`).

### Phase 2: Hygiene
Before context is processed, the system scrubs Personally Identifiable Information (PII) including email addresses, phone numbers, credit cards, and SSNs. This replaces sensitive data with clean markers like `[EMAIL]` or `[PHONE]` to ensure compliance.

### Phase 3: Security
The cleaned string is evaluated for jailbreaks, role-play bypasses, or instructions attempting to ignore agent system rules. If an injection attempt is caught, the pipeline terminates immediately with a safety warning, protecting the LLM boundary.

### Phase 4: Routing
Student inputs are classified. General chat queries are processed by the orchestrator, while specific actions (taking a quiz, checking progress, generating plans) are routed to their respective sub-agents. Additionally, direct HTTP API endpoints bypass the agent loop for immediate, low-latency execution.

### Phase 5: LLM Reasoning & Tool Loop
Agents call registered tools. The `QuizAgent` calls `generate_questions` to request structured JSON from the LLM containing questions, options, answers, and explanations. The `StudyPlanAgent` calls `generate_study_plan` to output a schedule structure.

### Phase 6: Human-in-the-Loop (HITL) Checkpoint
The system introduces two key workflow checks:
1. **Security Escalation Checkpoint**: If a potential prompt injection is flagged, the workflow pauses at `security_moderation`. A moderator reviews the input to mark it Safe or Malicious.
2. **Study Plan Approval Checkpoint**: Before a study plan is delivered to the student, the workflow pauses at `study_plan_approval`. A parent/teacher reviews the plan to Approve, Request Revision (providing notes), or Reject it.
Both checkpoints use the ADK `RequestInput` function to yield a pending `adk_request_input` interrupt that halts agent execution, resuming once a response is submitted.

### Phase 7: Resolution
The final output (approved study plan or cancellation notice) is rendered to the student. User progress data and telemetry are preserved in the session context.

---

## 5. Technical Implementation Details & Code Highlights

### Stateful Session Management
Progress tracking and historical analysis rely on the ADK's built-in session service (which manages session state in-memory or persists it using options configured via environment variables). Sub-agents write progress directly to the session context (`ctx.state`), ensuring thread-safe state propagation.

### Adaptive Difficulty Algorithm
The quiz generator adapts dynamically using the student's rolling score. If score accuracy exceeds 80%, difficulty escalates. If it drops below 50%, it drops to prevent discouragement.
```python
def adapt_difficulty(current_difficulty: str, score: float) -> str:
    difficulties = ["easy", "medium", "hard"]
    try:
        idx = difficulties.index(current_difficulty)
    except ValueError:
        idx = 1  # default to medium

    if score > 0.8:
        return difficulties[min(idx + 1, len(difficulties) - 1)]
    elif score < 0.5:
        return difficulties[max(idx - 1, 0)]
    else:
        return current_difficulty
```

### Clean Structured Outputs via response_format & JSON Mode
To prevent JSON parsing errors and eliminate the need for manual regex/substring cleansing, the system leverages Groq's JSON mode support. By configuring `response_format={"type": "json_object"}` and injecting a Pydantic schema class (e.g. `QuizQuestions.schema_json()` or `StudyPlan.schema_json()`) directly into the system prompt, the model returns a direct, schema-compliant JSON payload that can be parsed instantly via `model_validate_json()`.

### Dynamic Offline PDF Generation
To support offline learning, the system includes a custom `ReportLab` PDF rendering engine. Rather than simply printing a webpage, this engine dynamically constructs a multi-page A4 document utilizing embedded TrueType fonts, vector-drawn charts (e.g., a donut chart for quiz scores), and a styled cover page. The FastAPI server retrieves the session's latest JSON payload from the ADK state store and compiles it into a downloadable PDF stream at `/api/session/{session_id}/export-pdf`.

---

## 6. Frontend Interface: Immersive React SPA & FastAPI Teacher Dashboard

To present a premium, cohesive user experience, Trifecta AI provides two main interface surfaces:

### A. Immersive Student Portal (React SPA)
The student interface is a React single-page application (`frontend/`) styled with a premium dark-mode aesthetic (translucent glassmorphic panels, glowing accents, and WebGL fluid mesh backgrounds).

Key interactive views include:
1. **Unified AI Console**: A cohesive terminal-style workspace that displays the agent's current state (e.g. `AGENT STATE: ASSESSING` or `AGENT STATE: PLAN ACTIVE`).
2. **📂 Grounding Materials Bento**: An upload zone where students can drop PDFs, MDs, or TXT files to dynamically index them into the local vector store.
3. **🧠 Diagnostic Session Bento**: A conversational testing interface with difficulty selection buttons ("Easy", "Medium", "Hard") that guides students through their adaptive quiz and evaluates answers on the fly.
4. **📊 Analytics & Progress Dashboard**: Renders dynamic learning metrics, including total questions answered, active goals, subjects studied, and detailed weakness breakdowns.
5. **📅 Personalized Study Roadmap**: Displays the 7-day study plan once approved by a parent/teacher, complete with estimated durations and specific reference material links. Includes a **PDF Export engine** (powered by ReportLab) allowing students to download a beautifully branded, multi-page offline copy of their program.

### B. Glassmorphic Teacher/Parent Console (FastAPI)
The teacher console (`trifecta_agent/dashboard.py`) is a standalone FastAPI web service running on port 8080. It provides a multi-tab panel that enables educators and parents to:
1. **Monitor Analytics & KPIs**: Displays dynamic counters (Avg accuracy, Indexed chunks, Active sessions) and renders Chart.js charts mapping topic scores and student timeline engagements.
2. **Review Student Session Profiles**: Deep-dive student registry where clicking a Session ID opens a detail tab modal displaying exact quiz logs, AI feedbacks, subtopic concept accuracies, and PII auditing.
3. **Execute HITL Moderations**: Moderate prompt injections and review generated study plans in a visual day-by-day calendar timeline.
4. **Inspect MCP Knowledge Base**: Drag & drop files to ingest, and use an index browser to query and search indexed RAG chunks.
5. **Adjust Dynamic Parameters**: Form settings and sliders to adjust thresholds (e.g. weakness threshold, quiz length, model) that write to `config.json` and hot-reload.

---

## 7. Verification & Hardening (Testing & Security)

### Automated Test Coverage
To prevent regressions during updates, the project maintains an automated test suite using `pytest` and `pytest-asyncio` located in `tests/`:
* `test_security.py` checks that PII scrubbing correctly cleanses email, phone, and SSN details, and that prompt injections are blocked.
* `test_agent.py` ensures the agent workflow executes properly, and verifies adaptive difficulty logic and structured data flows.
* `test_mcp_rag.py` tests local MCP RAG document ingestion, search, and indexing.
* `test_server_e2e.py` runs end-to-end integration tests of the FastAPI application endpoints.

Running the test suite validates correctness:
```powershell
.venv\Scripts\pytest.exe
================= 21 passed, 5 warnings in 140.06s (0:02:20) ==================
```

### Risk Mitigation
* **PII Scrubbing**: Presidio regular expressions are compiled and executed first, isolating user data before sending anything to the model.
* **Prompt Injection Defense**: Pre-execution filters search for injection prefixes, raising a safety block immediately.
* **Quota Exceeded (429) Handling**: FastAPI routes trap API resource exhausted exceptions and translate them into user-friendly notices to wait rather than raising 500 errors.

---

## 8. Mapping to Kaggle Course Concepts

Trifecta AI directly implements the core principles covered in Kaggle's 5-Day AI Agents course through six key architectural areas:

1. **Agent and Multi-Agent Systems (ADK)**: The framework backbone is the Google Agent Development Kit (ADK) 2.0, as defined in [agent.py](file:///g:/Kaggle/Capstone/study-coach-agent/trifecta_agent/agent.py). The system coordinates interactions using a central orchestrator workflow (`root_agent`) that delegates tasks to specialized nodes. By separating concerns under the ADK App and Runner classes, the system models tutoring as a stateful, collaborative multi-agent group rather than a monolithic chatbot.

2. **Model Context Protocol (MCP) Server**: To support document and web ingestion, a dedicated FastMCP server is implemented in [server.py](file:///g:/Kaggle/Capstone/study-coach-agent/mcp_server/server.py). The server exposes standardized tools (`ingest_pdf` and `ingest_url`) that extract context from local files or scrape online articles, demonstrating compliant tool-use boundaries under the Model Context Protocol standard.

3. **Antigravity Pair Programming**: The entire development lifecycle of the capstone was guided and verified using the Antigravity agentic pair programmer. Antigravity assisted in running background verification tasks, diagnosing class signature issues, executing test coverage checks, and planning code updates, showcasing an advanced spec-driven code orchestration loop.

4. **Security and Hygiene Boundary**: Implemented directly in [agent.py](file:///g:/Kaggle/Capstone/study-coach-agent/trifecta_agent/agent.py#L341-L418) under the `security_checkpoint` node, the security pipeline protects the LLM from raw payloads. It uses Microsoft Presidio engines to scrub sensitive Personally Identifiable Information (SSNs, phone numbers, emails, names, and student IDs) before they reach the model context. Additionally, keyword scanners detect and intercept prompt injection attempts at the boundaries.

5. **Deployability**: The project is structured for full production deployability via a FastAPI backend in [fast_api_app.py](file:///g:/Kaggle/Capstone/study-coach-agent/trifecta_agent/fast_api_app.py). It serves Pydantic-validated REST API endpoints, coordinates session services, and delivers a premium frontend React Single Page Application (SPA), alongside a Teacher Dashboard in [dashboard.py](file:///g:/Kaggle/Capstone/study-coach-agent/trifecta_agent/dashboard.py).

6. **Agent Skills & Workflows**: Sub-agents are equipped with custom modular Python tools and nodes defined in [agent.py](file:///g:/Kaggle/Capstone/study-coach-agent/trifecta_agent/agent.py). These compute rolling weakness statistics, generate dynamically adapted quizzes, and write structured, day-by-day study calendars based on session logs.

---

## 9. Development Journey & Vibe Coding Reflection

Vibe Coding emphasizes expressing intent clearly through design documents and specs, leaving the boilerplate implementation to agentic assistants. During the development of Trifecta AI, this workflow was put to the test:

1. **Spec-Driven Planning**: We started by laying out the 7-phase architecture. Designing the schema boundary first ensured the API inputs and responses matched.
2. **Interactive Debugging**: When integrating ADK's `RequestInput` class, we faced a serialization warning because we registered a python generator function as a tool. Transitioning the logic into a workflow node with an interrupt flow resolved the problem cleanly.
3. **Aligning Multi-Interface Entrypoints**: Ensuring that both the REST API (used by the React SPA) and the FastAPI Dashboard handle the Human-in-the-Loop checkpoint required coordinating session state: yielding a `RequestInput` in the agent execution loop and scanning/resuming tasks via the dashboard's `/api/pending` and `/api/action/{sid}` endpoints.

---

## 10. Future Roadmap

Future versions of Trifecta AI will focus on:
1. **Spaced Repetition integration**: Connecting the weakness tracker to a SuperMemo-2 (SM2) scheduling algorithm to tell students exactly when to review flagged topics.
2. **Vector Store Integration**: Swapping the raw document scanner for a Retrieval-Augmented Generation (RAG) system with ChromaDB, enabling the agent to search large textbooks instead of small PDFs.
3. **Voice Interface**: Integrating Google Cloud TTS and STT to allow hands-free quizzing, creating an auditory study experience.

---

## 11. Submission Assets

* **Public Code Repository**: [https://github.com/TheOrionGD/Mentrivibe](https://github.com/TheOrionGD/Mentrivibe)
* **Interactive Staging Demo**: [Web Application Link]
* **Video Demonstration**: [YouTube Link - 5-minute Walkthrough]
* **System Cover Image**: [trifecta_cover.png](file:///g:/Kaggle/Capstone/study-coach-agent/trifecta_cover.png)
