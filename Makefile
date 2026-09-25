.PHONY: install dev demo agent web test lint

install:
	cd agent && uv sync
	cd web && pnpm install

# Real agents (needs ANTHROPIC_API_KEY in agent/.env)
dev:
	$(MAKE) -j2 agent web

# Scripted replay through the real graph and tools; no API key needed
demo:
	$(MAKE) -j2 agent web KITCHEN_DEMO=1

agent:
	cd agent && KITCHEN_DEMO=$(KITCHEN_DEMO) uv run langgraph dev --no-browser --port 2024

web:
	cd web && pnpm dev

test:
	cd agent && uv run pytest -q

lint:
	cd agent && uv run ruff check . && uv run ruff format --check .
	cd web && pnpm lint && pnpm exec tsc --noEmit
