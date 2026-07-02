# Trifecta Agent - Demo Script

[0:00–0:30] Hook
[SCREEN: Title slide - "Trifecta Agent - Agents for Good"]
Voiceover: "Students often study for hours, but they don't know what they actually don't know. They review what's familiar and miss their weak spots. Today, I'm presenting the Trifecta Agent—an AI system that quizzes you, tracks your weaknesses, and builds a custom study plan to fix them."

[0:30–1:30] Architecture Overview
[SCREEN: Show the ASCII architecture diagram from the README]
Voiceover: "Our system uses Google's Agent Development Kit. At the center is the Trifecta orchestrator. It manages three specialist sub-agents. We have the Quiz Agent for adaptive testing, the Weakness Tracker Agent which logs results to our session context, and the Study Plan Agent to schedule your learning. We also use a FastMCP server for document ingestion, and everything runs through a strict 7-phase security pipeline."

[1:30–3:30] Live Demo
[SCREEN: Switch to the React SPA Student Portal - Home Screen]
Voiceover: "Let's see it in action. Our student portal features a sleek glassmorphic UI. First, I'll click 'Upload Materials' or press Command-K to trigger our context-aware Command Palette."
[SCREEN: User navigates to the Upload page and drops a PDF]
Voiceover: "Here on the Upload page, I'll drop a PDF chapter on ethics. The backend processes the document, extracts the core topics, and feeds them into our vector store."
[SCREEN: User navigates to the Quiz Setup page, enters a topic, and starts the quiz]
Voiceover: "Next, we'll start a diagnostic session. We'll set our topic to 'ethics' and launch the quiz."
[SCREEN: Active Quiz interface showing a question, options, and a countdown timer]
Voiceover: "The Quiz Agent presents adaptive multiple-choice questions. Notice the 60-second countdown timer. Let's answer these questions—I'll intentionally get one wrong to simulate a knowledge gap."
[SCREEN: User answers questions and gets redirected to the Results page]
Voiceover: "Once completed, we are directed to the Results screen, showing our overall score and the weaknesses identified by the Tracker Agent."
[SCREEN: Results page showing identified weakness and plan status 'Pending Approval']
Voiceover: "Now the Study Plan Agent automatically drafts a custom curriculum to address these gaps. However, before the roadmap is shown to the student, the system triggers a Human-in-the-Loop checkpoint."
[SCREEN: Switch to the Teacher Console (FastAPI Dashboard on port 8080)]
Voiceover: "Educators monitor student sessions in real time. In the Teacher Console, the teacher reviews the drafted plan, makes any adjustments, and approves it."
[SCREEN: Switch back to the Student Portal, viewing the approved Study Plan roadmap]
Voiceover: "Once approved, the study plan becomes instantly visible on the student's 'Personalized Study Roadmap' page, laying out a day-by-day calendar to target their weak spots."


[3:30–4:30] Code Walkthrough
[SCREEN: Open VS Code, show `agent.py`]
Voiceover: "Looking at the code, here in `agent.py`, we define our multi-agent orchestrator, clearly delegating roles to the Quiz, Tracker, and Planner agents."
[SCREEN: Show `agent.py` highlighting the `security_checkpoint` node]
Voiceover: "Also in `agent.py`, our security checkpoint uses Microsoft Presidio to scrub personally identifiable information before it ever hits the LLM, keeping user data safe."
[SCREEN: Show `mcp_server/server.py`]
Voiceover: "And here in `mcp_server/server.py`, we register our document ingestion tools via the Model Context Protocol."

[4:30–5:00] Wrap-up
[SCREEN: Slide with 'Course Concepts Demonstrated']
Voiceover: "This project successfully demonstrates multi-agent orchestration, MCP servers, and robust security features like HITL. Next, I plan to add voice interactions and spaced repetition scheduling. Check out the GitHub link in the description. Thanks for watching!"

[5:00–5:45] End Credits & Project Vision
[SCREEN: Black screen fading into clean, centered text cards]
[MUSIC: Uplifting, inspirational instrumental track fades in]

**Project Title:** Trifecta Agent - Agents for Good
**Developed for:** Kaggle Capstone Project

**The Development Team & Roles:**
- **Godfrey T R (TheOrionGD)** – Lead AI Architect & Multi-Agent Orchestration
- **Arjun S N** – Frontend Engineering, Backend Systems & UI/UX
- **ABDUL RAZEEK A** – Security Pipeline, FastMCP Server Integration & HITL Workflows

**Our Mission (Why We Built This):**
"Education should be about studying smart, not just studying hard. We built the Trifecta Agent to democratize personalized tutoring. By helping students automatically identify and target their blind spots, we hope to make effective, adaptive learning accessible to everyone."

**Special Thanks To:**
- The Kaggle Community & Course Instructors
- The Developers of the Google Agent Development Kit
- Open Source Contributors

[SCREEN: Final Trifecta Agent Logo fading out with a GitHub Repository Link[https://github.com/TheOrionGD/Trifecta.git]
Voiceover (Optional, soft fade out): "Thank you to everyone who supported this capstone journey."
