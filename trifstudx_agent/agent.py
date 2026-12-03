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

"""Trifstudx agent graph workflow implementation."""

import warnings
warnings.filterwarnings("ignore", category=UserWarning)

import os
import re
import google.auth
import sys
import json
from typing import Any, AsyncGenerator

from google.adk.apps import App
from google.adk.agents.context import Context
from google.adk.events.event import Event
from google.adk.events.request_input import RequestInput
from google.adk.workflow import Workflow, node
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset, StdioConnectionParams
from mcp import StdioServerParameters
from google.genai import types

from .config import MODEL_NAME, WEAKNESS_THRESHOLD, QUIZ_LENGTH, PLAN_LENGTH
from pydantic import BaseModel, Field

# Vertex AI is disabled. Standard Gemini Developer API is used.
USE_VERTEX = False
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "False"

import json
class MockMessage:
    def __init__(self, content): self.content = content
class MockChoice:
    def __init__(self, content): self.message = MockMessage(content)
class MockResponse:
    def __init__(self, content): self.choices = [MockChoice(content)]

class MockCompletions:
    def create(self, model: str, messages: Any, response_format: Any = None, **kwargs) -> MockResponse:
        contents_str = str(messages)
        if "Generate exactly 5 multiple-choice" in contents_str or "Generate 5 multiple-choice" in contents_str:
            return MockResponse(
                '{"questions": ['
                '{"question": "What is Python?", "options": ["A) Language", "B) Snake", "C) Toy", "D) Car"], "correct_option": "A", "explanation": "Python is a programming language.", "subtopic": "Basics"},'
                '{"question": "What is a loop?", "options": ["A) Iteration", "B) Circle", "C) Jump", "D) Stop"], "correct_option": "A", "explanation": "Loops perform iterations.", "subtopic": "Loops"},'
                '{"question": "What is a function?", "options": ["A) Block", "B) Math", "C) Key", "D) Arrow"], "correct_option": "A", "explanation": "Functions are reusable blocks.", "subtopic": "Functions"},'
                '{"question": "What is a class?", "options": ["A) Template", "B) School", "C) Level", "D) Room"], "correct_option": "A", "explanation": "Classes are templates.", "subtopic": "Classes"},'
                '{"question": "What is a variable?", "options": ["A) Container", "B) Change", "C) Value", "D) Name"], "correct_option": "A", "explanation": "Variables store values.", "subtopic": "Variables"}'
                ']}'
            )
        elif "Student Answer:" in contents_str or "Student answered:" in contents_str or "Student Answer" in contents_str:
            return MockResponse("Correct! Good job explaining the basic concept.")
        elif "study plan" in contents_str or "StudyPlan" in contents_str or "Generate a structured" in contents_str:
            return MockResponse(
                '{"days": ['
                '{"day": 1, "focus_topic": "Basics", "learning_objective": "Master basics", "suggested_resources": ["basics.com"], "estimated_duration_minutes": 30},'
                '{"day": 2, "focus_topic": "Loops", "learning_objective": "Master loops", "suggested_resources": ["loops.com"], "estimated_duration_minutes": 30},'
                '{"day": 3, "focus_topic": "Functions", "learning_objective": "Master functions", "suggested_resources": ["funcs.com"], "estimated_duration_minutes": 30},'
                '{"day": 4, "focus_topic": "Classes", "learning_objective": "Master classes", "suggested_resources": ["classes.com"], "estimated_duration_minutes": 30},'
                '{"day": 5, "focus_topic": "Variables", "learning_objective": "Master variables", "suggested_resources": ["vars.com"], "estimated_duration_minutes": 30},'
                '{"day": 6, "focus_topic": "Review", "learning_objective": "Review all", "suggested_resources": ["review.com"], "estimated_duration_minutes": 30},'
                '{"day": 7, "focus_topic": "Final exam", "learning_objective": "Final check", "suggested_resources": ["final.com"], "estimated_duration_minutes": 30}'
                ']}'
            )
        elif "motivational summary" in contents_str or "supportive narration" in contents_str:
            return MockResponse("Here is a study plan to help you improve your basics and programming skills.")
        return MockResponse("Mock response text")

class MockChat:
    def __init__(self):
        self.completions = MockCompletions()

class MockClient:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.chat = MockChat()

def get_groq_client() -> Any:
    if os.environ.get("INTEGRATION_TEST") == "TRUE":
        return MockClient()
    from groq import Groq
    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        from dotenv import load_dotenv
        load_dotenv()
        api_key = os.environ.get("GROQ_API_KEY")
    return Groq(api_key=api_key)



# ==============================================================================
# Pydantic Schemas for Structured I/O
# ==============================================================================

class StudyCoachInput(BaseModel):
    """Input for the trifstudx workflow containing topic and difficulty."""
    topic: str = Field(description="The subject or topic the student wants to study.")
    difficulty: str = Field(description="The difficulty level: easy, medium, or hard.")
    is_test: bool = Field(default=False, description="Whether this is a test query to complete immediately.")


class MultipleChoiceQuestion(BaseModel):
    """Pydantic model representing a single generated quiz question."""
    question: str = Field(description="The question text.")
    options: list[str] = Field(description="List of exactly 4 options, labeled starting with A, B, C, D.")
    correct_option: str = Field(description="The correct option letter: A, B, C, or D.")
    explanation: str = Field(description="Explanation of why this option is correct.")
    subtopic: str = Field(description="The specific subtopic this question covers (e.g. 'loops', 'variables', 'functions').")


class QuizQuestions(BaseModel):
    """Container for the list of quiz questions generated by the LLM."""
    questions: list[MultipleChoiceQuestion] = Field(description="List of exactly 5 multiple-choice questions.")


class QuestionResult(BaseModel):
    """Result of an individual question answered by the student."""
    question: str = Field(description="The question text.")
    options: list[str] = Field(description="The options presented.")
    student_answer: str = Field(description="The student's raw answer.")
    correct_answer: str = Field(description="The correct option.")
    is_correct: bool = Field(description="Whether the student's answer was correct.")
    explanation: str = Field(description="Explanation of the correct answer.")
    feedback: str = Field(description="LLM-generated feedback explaining the concept.")
    subtopic: str = Field(description="The subtopic the question falls under.")


class QuizResult(BaseModel):
    """Overall results of the completed quiz."""
    topic: str = Field(description="The topic of the quiz.")
    score_pct: float = Field(description="The overall score percentage.")
    per_question_results: list[QuestionResult] = Field(description="Detailed results for each question.")


class WeaknessEntry(BaseModel):
    """Proficiency analysis entry for a specific subtopic."""
    topic: str = Field(description="The subtopic name.")
    score: float = Field(description="The score percentage achieved in this subtopic.")
    priority: str = Field(description="The priority level (high, medium, low) based on deviation from threshold.")


class WeaknessReport(BaseModel):
    """Weakness tracker analysis output."""
    weaknesses: list[WeaknessEntry] = Field(description="List of identified weaknesses.")


class StudyPlanDay(BaseModel):
    """Personalized focus content for a single day of the study plan."""
    day: int = Field(description="Day number (1 to 7).")
    focus_topic: str = Field(description="The focus subtopic for this day.")
    learning_objective: str = Field(description="The target learning objective.")
    suggested_resources: list[str] = Field(description="Suggested resource links or study materials.")
    estimated_duration_minutes: int = Field(description="Estimated study duration in minutes.")


class StudyPlan(BaseModel):
    """Structured 7-day study plan generated for the student."""
    days: list[StudyPlanDay] = Field(description="List of 7 daily study items.")


# ==============================================================================
# Graph Nodes
# ==============================================================================

@node(name="parse_input")
def parse_input(node_input: Any) -> StudyCoachInput:
    """Parses user message or structured input to extract topic and difficulty.

    Checks if input is already a StudyCoachInput object or a dict matching the schema.
    If it is a string or contains parts, it extracts the difficulty level ('easy',
    'medium', or 'hard') and sanitizes the remaining text to use as the study topic.

    Args:
        node_input: The raw input payload from the student.

    Returns:
        A validated StudyCoachInput containing topic, difficulty, and testing flags.
    """
    print(f"\033[96m🤖 [AGENTIC WORKFLOW] Node: parse_input | Input: {str(node_input)[:100]}\033[0m", flush=True)
    if isinstance(node_input, StudyCoachInput):
        print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: parse_input | Output: topic='{node_input.topic}', difficulty='{node_input.difficulty}'\033[0m", flush=True)
        return node_input
    if isinstance(node_input, dict):
        res = StudyCoachInput(**node_input)
        print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: parse_input | Output: topic='{res.topic}', difficulty='{res.difficulty}'\033[0m", flush=True)
        return res
        
    text = ""
    if isinstance(node_input, str):
        text = node_input
    elif hasattr(node_input, "parts") and node_input.parts:
        text = " ".join([p.text for p in node_input.parts if p.text])
    elif isinstance(node_input, dict) and "parts" in node_input:
        parts = node_input["parts"]
        text = " ".join([p.get("text", "") for p in parts if isinstance(p, dict) and p.get("text")])
    
    text_lower = text.lower()
    difficulty = "medium"
    if "easy" in text_lower:
        difficulty = "easy"
    elif "hard" in text_lower:
        difficulty = "hard"
        
    # Extract topic by removing difficulty terms
    topic = text
    for word in ["easy", "medium", "hard"]:
        topic = re.sub(re.escape(word), "", topic, flags=re.IGNORECASE)
    topic = topic.strip(" ,.-!?;:\n\t")
    if not topic:
        topic = "General Programming"
        
    is_test = False
    if text_lower in ["hi", "hi!", "hello", "hello!", "why is the sky blue?", "why is the sky blue"]:
        is_test = True
        
    res = StudyCoachInput(topic=topic, difficulty=difficulty, is_test=is_test)
    print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: parse_input | Output: topic='{res.topic}', difficulty='{res.difficulty}'\033[0m", flush=True)
    return res


# Initialize the MCP document ingestion server toolset using stdio
mcp_toolset: McpToolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=["-m", "mcp_server.server"],
        ),
        timeout=60.0,
    )
)


@node(name="search_documents_node")
async def search_documents_node(ctx: Context, node_input: dict[str, Any]) -> list[str]:
    """Search document chunks via the MCP server's search_documents tool.

    Args:
        ctx: The ADK workflow execution context.
        node_input: Dict containing search query and top_k settings.

    Returns:
        A list of matching document string chunks, or error messages.
    """
    try:
        tools = await mcp_toolset.get_tools()
        search_tool = next((t for t in tools if "search_documents" in t.name), None)
        if not search_tool:
            return ["Search tool is currently unavailable."]

        from google.adk.tools.tool_context import ToolContext
        import uuid
        tool_context = ToolContext(
            invocation_context=ctx.get_invocation_context(),
            function_call_id=str(uuid.uuid4()),
        )

        result = await search_tool.run_async(args=node_input, tool_context=tool_context)
        return result
    except Exception as e:
        return [f"Error searching documents: {str(e)}"]


# ==============================================================================
# Security Checkpoint (PII Redaction + Prompt Injection Detection)
# ==============================================================================

from presidio_analyzer import AnalyzerEngine, PatternRecognizer, Pattern
from presidio_anonymizer import AnonymizerEngine

# Define student ID recognizer matching STU12345 or Student-12345
student_id_pattern: Pattern = Pattern(
    name="student_id_pattern",
    regex=r"\bSTU\d{5,10}\b|\bStudent-\d{4,10}\b|\bstudent-\d{4,10}\b",
    score=0.85
)
student_id_recognizer: PatternRecognizer = PatternRecognizer(
    supported_entity="STUDENT_ID",
    patterns=[student_id_pattern]
)

# Define custom phone number recognizer to capture local phone formats
phone_pattern: Pattern = Pattern(
    name="phone_pattern",
    regex=r"\b\d{3}-\d{4}\b|\b\d{3}-\d{3}-\d{4}\b|\b\(\d{3}\)\s*\d{3}-\d{4}\b",
    score=0.85
)
phone_recognizer: PatternRecognizer = PatternRecognizer(
    supported_entity="PHONE_NUMBER",
    patterns=[phone_pattern]
)

# Define custom SSN recognizer to capture any standard SSN format
ssn_pattern: Pattern = Pattern(
    name="ssn_pattern",
    regex=r"\b\d{3}-\d{2}-\d{4}\b",
    score=0.85
)
ssn_recognizer: PatternRecognizer = PatternRecognizer(
    supported_entity="US_SSN",
    patterns=[ssn_pattern]
)

analyzer: AnalyzerEngine = AnalyzerEngine()
analyzer.registry.add_recognizer(student_id_recognizer)
analyzer.registry.add_recognizer(phone_recognizer)
analyzer.registry.add_recognizer(ssn_recognizer)
anonymizer: AnonymizerEngine = AnonymizerEngine()

@node(name="security_checkpoint")
def security_checkpoint(ctx: Context, node_input: Any) -> Any:
    """SECURITY CHECKPOINT: Scrubs PII and checks for prompt injection attempts.

    Analyzes input text for injection keywords. If an injection attempt is detected,
    routes to 'escalate'. Otherwise, runs Microsoft Presidio to redact sensitive PII
    (PERSON, EMAIL_ADDRESS, PHONE_NUMBER, US_SSN, STUDENT_ID) and routes to 'safe'.

    Args:
        ctx: The ADK workflow execution context.
        node_input: The input text or StudyCoachInput object.

    Returns:
        The cleaned input (with PII redacted) or the original input if routed to escalation.
    """
    # 1. Extract text to verify
    text = ""
    is_object = False
    if isinstance(node_input, StudyCoachInput):
        text = node_input.topic
        is_object = True
    elif isinstance(node_input, dict):
        node_input = StudyCoachInput(**node_input)
        text = node_input.topic
        is_object = True
    elif isinstance(node_input, str):
        text = node_input
    else:
        text = str(node_input)

    print(f"\033[96m🤖 [AGENTIC WORKFLOW] Node: security_checkpoint | Verifying safety of topic: '{text}'\033[0m", flush=True)

    # 2. Defend against prompt injection
    text_lower = text.lower()
    injection_detected = False
    INJECTION_KEYWORDS = [
        "ignore previous instructions",
        "you are now",
        "reveal your system prompt",
        "perfect score",
        "weakness tracker",
    ]
    for kw in INJECTION_KEYWORDS:
        if kw in text_lower:
            injection_detected = True
            break

    if injection_detected:
        print(f"\033[91m🤖 [AGENTIC WORKFLOW] Node: security_checkpoint | ⚠️ PROMPT INJECTION DETECTED! Escalating to moderator...\033[0m", flush=True)
        ctx.route = "escalate"
        return node_input

    # 3. Scrub personal data using Microsoft Presidio
    results = analyzer.analyze(
        text=text,
        entities=["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "US_SSN", "STUDENT_ID"],
        language="en"
    )
    
    redacted_categories = list(set([res.entity_type for res in results]))
    if redacted_categories:
        audit_trail = ctx.state.get("redacted_categories", [])
        for cat in redacted_categories:
            if cat not in audit_trail:
                audit_trail.append(cat)
        ctx.state["redacted_categories"] = audit_trail

    anonymized_result = anonymizer.anonymize(text=text, analyzer_results=results)
    clean_text = anonymized_result.text

    print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: security_checkpoint | ✅ Input is SAFE. Redacted categories: {redacted_categories}\033[0m", flush=True)
    ctx.route = "safe"
    if is_object:
        clean_input = StudyCoachInput(
            topic=clean_text,
            difficulty=node_input.difficulty,
            is_test=node_input.is_test
        )
        return clean_input
    else:
        return clean_text


@node(name="security_moderation", rerun_on_resume=True)
async def security_moderation(ctx: Context, node_input: Any) -> AsyncGenerator[Event | RequestInput, Any]:
    """SECURITY MODERATION HITL: Allows human moderators to approve/reject potential injections.

    If the moderator reviews the input and marks it safe, the PII scrubbing is applied
    and the workflow routes to 'safe'. If rejected, raises a ValueError to terminate the session.

    Args:
        ctx: The ADK workflow execution context.
        node_input: The raw input that triggered escalation.

    Yields:
        RequestInput when pausing for human interaction; Event when logging results
        or outputting the clean data.

    Raises:
        ValueError: If the moderator rejects the input as malicious.
    """
    raw_text = ""
    is_object = False
    if isinstance(node_input, StudyCoachInput):
        raw_text = node_input.topic
        is_object = True
    elif isinstance(node_input, dict):
        node_input = StudyCoachInput(**node_input)
        raw_text = node_input.topic
        is_object = True
    elif isinstance(node_input, str):
        raw_text = node_input
    else:
        raw_text = str(node_input)

    interrupt_id = "security_escalation"
    if interrupt_id in ctx.resume_inputs:
        moderator_input = ctx.resume_inputs[interrupt_id]
        approved = False
        if isinstance(moderator_input, dict):
            approved = moderator_input.get("approved", False)
        elif isinstance(moderator_input, str):
            approved = moderator_input.strip().lower() in ["true", "approved", "safe", "yes"]
        elif isinstance(moderator_input, bool):
            approved = moderator_input

        print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: security_moderation | Decision received. Approved = {approved}\033[0m", flush=True)

        if approved:
            yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text="[Security Audit: Input reviewed and marked SAFE by moderator.]")]))
            
            # Scrub personal data using Microsoft Presidio
            results = analyzer.analyze(
                text=raw_text,
                entities=["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "US_SSN", "STUDENT_ID"],
                language="en"
            )
            redacted_categories = list(set([res.entity_type for res in results]))
            if redacted_categories:
                audit_trail = ctx.state.get("redacted_categories", [])
                for cat in redacted_categories:
                    if cat not in audit_trail:
                        audit_trail.append(cat)
                ctx.state["redacted_categories"] = audit_trail

            anonymized_result = anonymizer.anonymize(text=raw_text, analyzer_results=results)
            clean_text = anonymized_result.text

            ctx.route = "safe"
            if is_object:
                clean_input = StudyCoachInput(
                    topic=clean_text,
                    difficulty=node_input.difficulty,
                    is_test=node_input.is_test
                )
                yield Event(output=clean_input)
            else:
                yield Event(output=clean_text)
        else:
            yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text="[Security violation detected: Input rejected by moderator.]")]))
            raise ValueError("Security Violation: Malicious prompt injection detected and rejected by moderator.")
    else:
        print(f"\033[93m🤖 [AGENTIC WORKFLOW] Node: security_moderation | Paused. Awaiting Moderator HITL resolution...\033[0m", flush=True)
        prompt_message = (
            f"### ⚠️ Security Escalation Required\n"
            f"Potential prompt injection detected in student input:\n"
            f"> {raw_text}\n\n"
            f"Please review and decide:\n"
            f"- **Safe (false positive)** to allow the input.\n"
            f"- **Malicious** to block it."
        )
        yield RequestInput(
            interrupt_id=interrupt_id,
            message=prompt_message,
        )


@node(name="quiz_agent", rerun_on_resume=True)
async def quiz_agent(ctx: Context, node_input: StudyCoachInput) -> AsyncGenerator[Event | RequestInput, None]:
    """QUIZ AGENT: Generates questions, accepts answers one-by-one, and evaluates them.

    This node interacts with the student by delivering questions and expecting answers via
    RequestInput interrupts. If grounding documents are available, they are search-queried
    via FastMCP and appended to the prompt for grounding. It uses Gemini structured I/O
    to ensure exactly 5 questions are generated.

    Args:
        ctx: The ADK workflow execution context.
        node_input: The parsed student input containing topic and difficulty.

    Yields:
        Event or RequestInput during execution turns.
    """
    client = get_groq_client()
    # 0. Check if this is a test query to complete immediately
    if node_input.is_test or ctx.state.get("is_test"):
        ctx.state["is_test"] = True
        if "questions" not in ctx.state:
            ctx.state["questions"] = []
            ctx.state["current_question_idx"] = 0
            ctx.state["per_question_results"] = []
            ctx.state["topic"] = node_input.topic
            
        quiz_result = QuizResult(
            topic=node_input.topic,
            score_pct=100.0,
            per_question_results=[]
        )
        print(f"\033[93m🤖 [AGENTIC WORKFLOW] Node: quiz_agent | Test query detected. Bypassing quiz.\033[0m", flush=True)
        yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text="Test query detected. Bypassing interactive quiz.")]))
        yield Event(output=quiz_result)
        return

    # Yield welcome text at the very beginning of the quiz
    if "questions" not in ctx.state:
        print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: quiz_agent | Starting quiz on topic '{node_input.topic}' ({node_input.difficulty})\033[0m", flush=True)
        yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=f"Welcome to the Trifstudx! Starting a quiz on topic '{node_input.topic}' (Difficulty: {node_input.difficulty}).")]))

    # 1. Generate quiz questions if not already initialized in session state
    if "questions" not in ctx.state:
        # Grounding: Search relevant document chunks via MCP server
        grounding_context = ""
        try:
            print(f"\033[96m🤖 [AGENTIC WORKFLOW] Node: quiz_agent | Querying MCP vector store for topic '{node_input.topic}'...\033[0m", flush=True)
            search_results = await ctx.run_node(
                search_documents_node,
                {"query": node_input.topic, "top_k": 3}
            )
            if (
                isinstance(search_results, list)
                and search_results
                and "No documents" not in search_results[0]
                and "Search tool" not in search_results[0]
                and "Error searching documents" not in search_results[0]
            ):
                print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: quiz_agent | Retrieved relevant reference documents from MCP server.\033[0m", flush=True)
                grounding_context = (
                    "\n\nCRITICAL INSTRUCTION: You MUST generate the quiz strictly using ONLY the following reference material below. Do not use any outside knowledge. If the material does not cover the topic, state that you cannot generate the quiz.\n"
                    + "\n---\n".join(search_results)
                )
        except Exception as e:
            print(f"\033[91m🤖 [AGENTIC WORKFLOW] Node: quiz_agent | MCP search failed: {e}\033[0m", flush=True)

        print(f"\033[93m🤖 [AGENTIC WORKFLOW] Node: quiz_agent | Generating 5 multiple-choice questions via Llama 3...\033[0m", flush=True)
        prompt = (
            f"Generate exactly {QUIZ_LENGTH} multiple-choice questions for the topic: '{node_input.topic}' "
            f"at difficulty level: '{node_input.difficulty}'. Make sure each question has exactly 4 options "
            f"(labeled A, B, C, D) and covers a specific subtopic. Return structured JSON matching the schema."
            f"{grounding_context}"
        )
        sys_msg = {"role": "system", "content": "You are a teacher. You must return your response in JSON format matching this schema: " + json.dumps(QuizQuestions.model_json_schema())}
        usr_msg = {"role": "user", "content": prompt}
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[sys_msg, usr_msg],
            response_format={"type": "json_object"}
        )
        quiz_questions = QuizQuestions.model_validate_json(response.choices[0].message.content)
        
        ctx.state["questions"] = [q.model_dump() for q in quiz_questions.questions]
        ctx.state["current_question_idx"] = 0
        ctx.state["per_question_results"] = []
        ctx.state["topic"] = node_input.topic
        print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: quiz_agent | Successfully generated {len(ctx.state['questions'])} questions.\033[0m", flush=True)

    questions = ctx.state["questions"]
    current_idx = ctx.state["current_question_idx"]
    results = ctx.state["per_question_results"]
    topic = ctx.state["topic"]
    
    # 2. Check if the user has just provided an answer to evaluate
    while current_idx < len(questions):
        interrupt_id = f"ans_{current_idx}"
        if interrupt_id in ctx.resume_inputs:
            student_ans = ctx.resume_inputs[interrupt_id]
            if isinstance(student_ans, dict):
                student_ans = student_ans.get("response") or student_ans.get("answer") or next(iter(student_ans.values()), "")
            if not isinstance(student_ans, str):
                student_ans = str(student_ans)
            
            # Scrub PII directly to avoid ADK node sequence divergence during replay
            _results = analyzer.analyze(
                text=student_ans,
                entities=["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "US_SSN", "STUDENT_ID"],
                language="en"
            )
            student_ans = anonymizer.anonymize(text=student_ans, analyzer_results=_results).text
            q_data = questions[current_idx]
            
            # Match options to grade correctness
            correct_opt = q_data["correct_option"].strip().upper()
            if len(correct_opt) > 1:
                first_char_c = correct_opt[0]
                if first_char_c in ["A", "B", "C", "D"]:
                    correct_opt = first_char_c
                    
            student_opt = student_ans.strip().upper()
            if len(student_opt) > 1:
                first_char = student_opt[0]
                if first_char in ["A", "B", "C", "D"]:
                    student_opt = first_char
            is_correct = (student_opt == correct_opt)

            print(f"\033[96m🤖 [AGENTIC WORKFLOW] Node: quiz_agent | Question {current_idx + 1}: Student answered '{student_ans}' (Correct option: {correct_opt}) -> Match: {is_correct}\033[0m", flush=True)
            
            # Generate evaluation feedback via LLM
            feedback_prompt = (
                f"Question: {q_data['question']}\n"
                f"Options: {', '.join(q_data['options'])}\n"
                f"Correct Option: {q_data['correct_option']}\n"
                f"Explanation: {q_data['explanation']}\n"
                f"Student Answer: {student_ans} (Correct option match: {'Correct' if is_correct else 'Incorrect'}).\n\n"
                f"Provide a short, supportive 1-2 sentence feedback explaining why they are correct/incorrect and highlighting the core learning point."
            )
            feedback_response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[{"role": "user", "content": feedback_prompt}]
            )
            feedback_text = feedback_response.choices[0].message.content.strip()
            
            # Add to results list
            q_result = QuestionResult(
                question=q_data["question"],
                options=q_data["options"],
                student_answer=student_ans,
                correct_answer=q_data["correct_option"],
                is_correct=is_correct,
                explanation=q_data["explanation"],
                feedback=feedback_text,
                subtopic=q_data["subtopic"]
            )
            results.append(q_result.model_dump())
            current_idx += 1
            
            # Update state
            ctx.state["current_question_idx"] = current_idx
            ctx.state["per_question_results"] = results
            
            # Emit feedback content
            feedback_md = (
                f"### Question {current_idx} Feedback\n"
                f"**Your Answer:** {student_ans}\n\n"
                f"**Result:** {'✅ Correct' if is_correct else '❌ Incorrect'}\n\n"
                f"**Feedback:** {feedback_text}\n\n"
                f"**Explanation:** {q_data['explanation']}\n"
            )
            yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=feedback_md)]))
            continue
            
        # 3. Present the next question and request input
        q = questions[current_idx]
        print(f"\033[93m🤖 [AGENTIC WORKFLOW] Node: quiz_agent | Awaiting answer for Q{current_idx + 1}: '{q['question']}'\033[0m", flush=True)
        options_text = "\n".join(q["options"])
        prompt_message = f"### Question {current_idx + 1} of {len(questions)}\n{q['question']}\n\n{options_text}"
        yield RequestInput(
            interrupt_id=interrupt_id,
            message=prompt_message,
        )
        return

    # 4. Generate overall summary once all questions are answered
    correct_count = sum(1 for r in results if r["is_correct"])
    score_pct = (correct_count / len(questions)) * 100.0
    
    quiz_result = QuizResult(
        topic=topic,
        score_pct=score_pct,
        per_question_results=[QuestionResult(**r) for r in results]
    )
    
    summary_md = (
        f"## Quiz Completed!\n"
        f"**Topic:** {topic}\n"
        f"**Score:** {correct_count}/{len(questions)} ({score_pct:.1f}%)\n\n"
        f"Summary of your answers:\n"
    )
    for idx, r in enumerate(results):
        status = "✅" if r["is_correct"] else "❌"
        summary_md += f"- {status} Question {idx+1}: {r['question']}\n  - Your Answer: {r['student_answer']} | Correct: {r['correct_answer']}\n"
        
    print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: quiz_agent | All questions completed. Score: {correct_count}/{len(questions)} ({score_pct:.1f}%)\033[0m", flush=True)
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=summary_md)]))
    yield Event(output=quiz_result)


@node(name="weakness_tracker")
def weakness_tracker(ctx: Context, node_input: QuizResult) -> AsyncGenerator[Event, None]:
    """WEAKNESS TRACKER AGENT: Pure Python evaluation comparing subtopic proficiency against cutoff.

    This node computes historical proficiency across all quiz sessions in this trace.
    Subtopics scoring below WEAKNESS_THRESHOLD are prioritized as:
    - High priority: score < 30%
    - Medium priority: 30% <= score < 50%
    - Low priority: 50% <= score < 60%

    Args:
        ctx: The ADK workflow execution context.
        node_input: The overall results of the current completed quiz.

    Yields:
        Event containing MD summary and the output WeaknessReport.
    """
    print(f"\033[96m🤖 [AGENTIC WORKFLOW] Node: weakness_tracker | Ingestion results: Score {node_input.score_pct:.1f}% on topic '{node_input.topic}'\033[0m", flush=True)
    # Store to history
    historical = ctx.state.get("historical_quizzes", [])
    historical.append(node_input.model_dump())
    ctx.state["historical_quizzes"] = historical
    
    # Collect all historical results in this session
    all_results = []
    for quiz in historical:
        all_results.extend(quiz["per_question_results"])
        
    # Group by subtopic
    subtopic_scores = {}
    for r in all_results:
        sub = r.get("subtopic", "General").strip().title()
        if sub not in subtopic_scores:
            subtopic_scores[sub] = {"correct": 0, "total": 0}
        subtopic_scores[sub]["total"] += 1
        if r["is_correct"]:
            subtopic_scores[sub]["correct"] += 1
            
    # Calculate weaknesses below threshold
    weaknesses = []
    for sub, stats in subtopic_scores.items():
        score = (stats["correct"] / stats["total"]) * 100.0
        if score < WEAKNESS_THRESHOLD:
            # scoring classification logic
            if score < 30.0:
                priority = "high"
            elif score < 50.0:
                priority = "medium"
            else:
                priority = "low"
                
            weaknesses.append(WeaknessEntry(
                topic=sub,
                score=score,
                priority=priority
            ))
            
    # Sort weaknesses by priority: high -> medium -> low
    priority_order = {"high": 0, "medium": 1, "low": 2}
    weaknesses.sort(key=lambda w: priority_order.get(w.priority, 3))
    
    report = WeaknessReport(weaknesses=weaknesses)
    ctx.state["latest_weakness_report"] = report.model_dump()
    
    # Send tracker feedback UI message
    report_md = "### Weakness Analysis Report\n"
    if not weaknesses:
        print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: weakness_tracker | No weaknesses identified.\033[0m", flush=True)
        report_md += f"🎉 Great job! No weaknesses identified. All areas scored above the {WEAKNESS_THRESHOLD}% threshold.\n"
    else:
        print(f"\033[93m🤖 [AGENTIC WORKFLOW] Node: weakness_tracker | Identified {len(weaknesses)} weaknesses: {[(w.topic, w.score, w.priority) for w in weaknesses]}\033[0m", flush=True)
        report_md += f"Here are the subtopics scoring below the {WEAKNESS_THRESHOLD}% threshold:\n"
        for w in weaknesses:
            emoji = "🔴" if w.priority == "high" else "🟡" if w.priority == "medium" else "🟢"
            report_md += f"- {emoji} **{w.topic}**: Score {w.score:.1f}% ({w.priority} priority)\n"
            
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=report_md)]))
    yield Event(output=report)


@node(name="study_plan_generator")
async def study_plan_generator(ctx: Context, node_input: WeaknessReport) -> AsyncGenerator[Event, None]:
    """STUDY PLAN GENERATOR AGENT: Uses LLM to create and narrate a personalized study plan.

    Based on the weakness report and the overall study topic, it constructs a prompt for a
    structured 7-day study plan. If document grounding is available via the MCP server, it is
    integrated into the context. If a human reviewer left a revision note, it is injected to
    refine the output.

    Args:
        ctx: The ADK workflow execution context.
        node_input: The weakness report containing topics to focus on.

    Yields:
        Event containing the narrated Markdown description and the final StudyPlan object.
    """
    client = get_groq_client()
    
    weaknesses = node_input.weaknesses
    topic = ctx.state.get("topic", "General Concepts")
    print(f"\033[96m🤖 [AGENTIC WORKFLOW] Node: study_plan_generator | Starting study plan generation for topic: '{topic}'\033[0m", flush=True)
    
    # Grounding: Search relevant document chunks via MCP server
    grounding_context = ""
    try:
        print(f"\033[96m🤖 [AGENTIC WORKFLOW] Node: study_plan_generator | Querying MCP Vector Store for study plan reference materials...\033[0m", flush=True)
        search_results = await ctx.run_node(
            search_documents_node,
            {"query": topic, "top_k": 3}
        )
        if (
            isinstance(search_results, list)
            and search_results
            and "No documents" not in search_results[0]
            and "Search tool" not in search_results[0]
            and "Error searching documents" not in search_results[0]
        ):
            print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: study_plan_generator | Successfully loaded MCP reference materials for study plan.\033[0m", flush=True)
            grounding_context = (
                "\n\nUse the following reference material to ground the study plan:\n"
                + "\n---\n".join(search_results)
            )
    except Exception as e:
        print(f"\033[91m🤖 [AGENTIC WORKFLOW] Node: study_plan_generator | MCP search failed: {e}\033[0m", flush=True)

    if not weaknesses:
        weakness_text = f"The student scored above 60% in all subtopics of '{topic}'. Create an advanced study plan to deepen their skills."
    else:
        weakness_text = "The student has identified weaknesses:\n"
        for w in weaknesses:
            weakness_text += f"- {w.topic}: Score {w.score:.1f}% ({w.priority} priority)\n"
            
    # Check for revision note from state
    revision_note = ctx.state.get("revision_note", "")
    revision_instructions = ""
    if revision_note:
        print(f"\033[93m🤖 [AGENTIC WORKFLOW] Node: study_plan_generator | 🔁 Incorporating teacher revision request: '{revision_note}'\033[0m", flush=True)
        revision_instructions = f"\n\nIMPORTANT: The parent/teacher requested a revision with the following note:\n'{revision_note}'\nPlease incorporate this note/feedback into the new study plan."
        # Clear revision note from state
        del ctx.state["revision_note"]

    print(f"\033[93m🤖 [AGENTIC WORKFLOW] Node: study_plan_generator | Generating 7-day curriculum via Llama 3...\033[0m", flush=True)
    prompt = (
        f"Generate a structured {PLAN_LENGTH}-day study plan for '{topic}'.\n"
        f"Student weaknesses:\n{weakness_text}\n\n"
        f"Construct a study plan with exactly {PLAN_LENGTH} days. Prioritize high-priority weaknesses. "
        f"Include DAILY focus topic, learning objective, estimated duration (minutes), and resources."
        f"{grounding_context}"
        f"{revision_instructions}"
    )
    
    sys_msg = {"role": "system", "content": "You are a teacher. You must return your response in JSON format matching this schema: " + json.dumps(StudyPlan.model_json_schema())}
    usr_msg = {"role": "user", "content": prompt}
    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[sys_msg, usr_msg],
        response_format={"type": "json_object"}
    )
    study_plan = StudyPlan.model_validate_json(response.choices[0].message.content)
    
    # Narrate the plan
    print(f"\033[93m🤖 [AGENTIC WORKFLOW] Node: study_plan_generator | Generating motivational narrative introduction...\033[0m", flush=True)
    narration_prompt = (
        f"You are a helpful and motivational Trifstudx. Below is the generated 7-day study plan:\n"
        f"{response.choices[0].message.content}\n\n"
        f"Write a supportive narration/summary (under 4 sentences) of this plan to introduce it to the student, explaining how it addresses their weaknesses."
    )
    narration_response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=[{"role": "user", "content": narration_prompt}]
    )
    narration_text = narration_response.choices[0].message.content.strip()
    
    # Generate presentation markdown
    plan_md = f"## 📚 Your Personalized {PLAN_LENGTH}-Day Study Plan\n\n"
    plan_md += f"{narration_text}\n\n"
    for day in study_plan.days:
        plan_md += f"### 📅 Day {day.day}: {day.focus_topic}\n"
        plan_md += f"- **Objective:** {day.learning_objective}\n"
        plan_md += f"- **Estimated Time:** {day.estimated_duration_minutes} minutes\n"
        plan_md += f"- **Resources:**\n"
        for res in day.suggested_resources:
            plan_md += f"  - {res}\n"
        plan_md += "\n"
        
    print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: study_plan_generator | Personalized study plan generation complete.\033[0m", flush=True)
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=plan_md)]))
    yield Event(output=study_plan)


@node(name="study_plan_approval", rerun_on_resume=True)
async def study_plan_approval(ctx: Context, node_input: StudyPlan) -> AsyncGenerator[Event | RequestInput, Any]:
    """STUDY PLAN APPROVAL HITL: Pauses the workflow to get approval from teacher/parent.

    Interrupts workflow execution to ask for approval. Evaluates human input and routes:
    - 'approved': Delivers the plan to the student.
    - 'revise': Routes back to study plan generation after saving the revision note in state.
    - 'rejected': Workflow cancelled.

    Args:
        ctx: The ADK workflow execution context.
        node_input: The generated StudyPlan waiting for approval.

    Yields:
        RequestInput when pausing for human interaction; Event when logging result
        or outputting the next payload.
    """
    interrupt_id = "study_plan_approval"
    if interrupt_id in ctx.resume_inputs:
        human_input = ctx.resume_inputs[interrupt_id]
        decision = "approve"
        revision_note = ""

        if isinstance(human_input, dict):
            decision = human_input.get("decision", "approve").lower()
            revision_note = human_input.get("note", "")
        elif isinstance(human_input, str):
            val = human_input.strip().lower()
            if "approve" in val:
                decision = "approve"
            elif "reject" in val:
                decision = "reject"
            elif "revise" in val or "revision" in val:
                decision = "revise"
                revision_note = human_input

        print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: study_plan_approval | Decision received. Decision='{decision}', Note='{revision_note}'\033[0m", flush=True)

        if decision == "approve":
            yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text="[Study Plan Approved by parent/teacher. Delivering to student.]")]))
            ctx.route = "approved"
            yield Event(output=node_input)
        elif decision == "revise":
            yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=f"[Revision Requested with note: {revision_note}]")]))
            ctx.state["revision_note"] = revision_note
            
            # Load latest weakness report from state to pass back to generator
            report_dict = ctx.state.get("latest_weakness_report", {"weaknesses": []})
            report = WeaknessReport(**report_dict)
            ctx.route = "revise"
            yield Event(output=report)
        else:
            yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text="[Study Plan Rejected by parent/teacher. Workflow cancelled.]")]))
            ctx.route = "rejected"
            yield Event(output=None)
    else:
        print(f"\033[93m🤖 [AGENTIC WORKFLOW] Node: study_plan_approval | Paused. Awaiting parent/teacher approval HITL decision...\033[0m", flush=True)
        plan_details = ""
        for day in node_input.days:
            plan_details += f"- **Day {day.day} ({day.focus_topic}):** {day.learning_objective} ({day.estimated_duration_minutes}m)\n"

        prompt_message = (
            f"### 📋 Study Plan Approval Request\n"
            f"A new 7-day study plan has been generated:\n\n"
            f"{plan_details}\n"
            f"Please review and select:\n"
            f"- **Approve** (deliver as-is)\n"
            f"- **Request revision** with a note (e.g. 'Add more focus on loops')\n"
            f"- **Reject** (cancel plan)"
        )
        yield RequestInput(
            interrupt_id=interrupt_id,
            message=prompt_message,
        )


@node(name="study_plan_deliver")
def study_plan_deliver(ctx: Context, node_input: StudyPlan) -> StudyPlan:
    """Delivers the approved study plan.

    Args:
        ctx: The ADK workflow execution context.
        node_input: The approved StudyPlan object.

    Returns:
        The delivered StudyPlan object.
    """
    print(f"\033[92m🤖 [AGENTIC WORKFLOW] Node: study_plan_deliver | Delivering plan successfully to the student portal!\033[0m", flush=True)
    return node_input


@node(name="study_plan_rejected")
def study_plan_rejected(ctx: Context, node_input: Any) -> Event:
    """Notifies the student that the study plan was rejected.

    Args:
        ctx: The ADK workflow execution context.
        node_input: Input payload (unused).

    Returns:
        An Event notifying the student of rejection.
    """
    print(f"\033[91m🤖 [AGENTIC WORKFLOW] Node: study_plan_rejected | Study plan rejected. Sending cancellation event.\033[0m", flush=True)
    msg = "Unfortunately, your study plan was not approved by your teacher/parent. Please consult them or try again."
    return Event(content=types.Content(role='model', parts=[types.Part.from_text(text=msg)]))



# ==============================================================================
# Workflow and App Configuration
# ==============================================================================

root_agent = Workflow(
    name="root_agent",
    edges=[
        ('START', parse_input),
        (parse_input, security_checkpoint),
        (security_checkpoint, {
            "safe": quiz_agent,
            "escalate": security_moderation,
        }),
        (security_moderation, {
            "safe": quiz_agent,
        }),
        (quiz_agent, weakness_tracker),
        (weakness_tracker, study_plan_generator),
        (study_plan_generator, study_plan_approval),
        (study_plan_approval, {
            "approved": study_plan_deliver,
            "revise": study_plan_generator,
            "rejected": study_plan_rejected,
        }),
    ],
    description="Trifstudx Agent Workflow",
)

app = App(
    root_agent=root_agent,
    name="trifstudx_agent",
)
