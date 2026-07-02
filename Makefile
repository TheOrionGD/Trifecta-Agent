.PHONY: install install-frontend playground student-ui dashboard generate-traces grade test fonts

fonts:
	@echo "Downloading fonts..."
	.venv\Scripts\python.exe scripts\download_fonts.py

install: fonts
	pip install -e ".[dev]"

install-frontend:
	cd frontend && npm install

playground:
	.venv\Scripts\uvicorn.exe trifecta_agent.fast_api_app:app --port 8001

student-ui:
	cd frontend && npm run dev

dashboard:
	.venv\Scripts\uvicorn.exe trifecta_agent.dashboard:app --port 8080 --reload

dev:
	npx concurrently "npm run dev --prefix frontend" ".venv\Scripts\uvicorn.exe trifecta_agent.dashboard:app --port 8080 --reload"

generate-traces:
	.venv\Scripts\python.exe tests/eval/generate_traces.py

grade:
	.venv\Scripts\agents-cli.exe eval grade --config tests/eval/eval_config.yaml

test:
	.venv\Scripts\pytest.exe
