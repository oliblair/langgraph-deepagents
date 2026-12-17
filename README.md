# Chat Driven Kitchen Designer

A proof of concept for a chat-driven kitchen designer. The backend is a LangGraph
[deepagents](https://github.com/langchain-ai/deepagents) orchestrator with five specialist sub-agents:
planner, appliance expert, layout designer, QC and pricing. The front end is a Next.js 16 app with a
Liquid Glass-style UI.

![Design view](docs/screenshots/design.png)

## Quick start

```bash
make install
cp agent/.env.example agent/.env   # then add ANTHROPIC_API_KEY
make dev                           # agent on :2024, web on :3000
```

To run without an API key, use `make demo`. It replays a scripted design session through the real graph,
tools and streaming, which is handy for UI work and demos.

Open http://localhost:3000. The Next.js route `/api/langgraph/*` proxies requests to the agent server.
Set `LANGGRAPH_API_URL` to use a different server address.

## Layout

| Path | What |
|---|---|
| `agent/kitchen/models.py` | Typed design model: room, brief, placed items, QC, quote |
| `agent/kitchen/layout.py`, `qc.py`, `pricing.py` | Deterministic layout packing, QC rule engine and pricing |
| `agent/kitchen/tools.py` | LangChain tools that update the shared `design` state |
| `agent/kitchen/graph.py`, `prompts.py` | Orchestrator and sub-agent wiring |
| `agent/skills/` | Domain skills the agents load on demand |
| `agent/kitchen/data/` | Mock appliance catalogue and price book (fictitious brands) |
| `web/lib/useKitchen.ts` | `useStream` wrapper: messages, sub-agent streams, live design, approvals |
| `web/components/` | Glass design system, chat, floor plan and inspector cards |

See [docs/PLAN.md](docs/PLAN.md) for the architecture and roadmap.

## Tests

```bash
make test   # domain unit tests + graph tests with scripted models
make lint
```

## Licence

MIT. See [LICENSE](LICENSE). The appliance catalogue and price book are fictitious sample data.
