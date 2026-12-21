.PHONY: help install seed backend mcp genie frontend test eval verify docker-up docker-down

help:
	@echo "Twiggy + Genie Commands:"
	@echo "  make install      - Install Python and Node dependencies"
	@echo "  make seed         - Seed database from dataset/raw"
	@echo "  make backend      - Run Flask Commerce API on :8000"
	@echo "  make mcp          - Run Remote MCP Server on :8001/mcp"
	@echo "  make genie        - Run Genie AI Agent SSE server on :8002"
	@echo "  make frontend     - Run React + Vite frontend on :5173"
	@echo "  make test         - Run all pytest suites"
	@echo "  make eval         - Run end-to-end evaluation on intents.json"
	@echo "  make verify       - Verify all running services"
	@echo "  make docker-up    - Start complete stack via Docker Compose"
	@echo "  make docker-down  - Stop Docker Compose stack"

install:
	python -m pip install -r backend/requirements.txt -r mcp_server/requirements.txt -r genie_agent/requirements.txt
	cd frontend && npm install

seed:
	python scripts/seed_database.py

backend:
	python backend/run.py

mcp:
	python mcp_server/server.py

genie:
	python genie_agent/server.py

frontend:
	cd frontend && npm run dev

test:
	pytest backend/tests mcp_server/tests genie_agent/tests -v

eval:
	python scripts/run_evals.py

verify:
	python scripts/verify_system.py

docker-up:
	docker compose up --build -d

docker-down:
	docker compose down
