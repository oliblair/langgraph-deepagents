# Kitchen Design Agent: Proof-of-Concept Plan

## 1. Goal

Build a chat-first web app where a user describes their kitchen (room size, budget, style,
how they cook) and a team of AI agents turns that into:

- a design brief,
- a 2D floor plan with cabinets, appliances and an island or peninsula,
- an appliance specification,
- a QC report covering clearances, work triangle and code/ergonomic checks,
- an itemised quote.

The design updates live in the UI as the conversation goes on.

**What the POC has to show:** a multi-agent LangGraph system can hold a structured,
evolving design and cooperate on it. It also has to show a polished UI that renders both
the conversation and the design artefact. Production concerns (auth, real catalogues,
CAD export) are out of scope.

---

## 2. Architecture overview

```
┌──────────────────────────── Next.js 16 (web/) ─────────────────────────────┐
│  Chat pane (glass)   │   Design canvas (SVG floor plan)  │  Inspector      │
│  - messages          │   - walls, openings              │  - Agent plan   │
│  - quick replies     │   - cabinets / appliances        │    (todos)      │
│  - approval cards    │   - QC overlays (red zones)      │  - Sub-agent    │
│                      │                                   │    activity    │
│                      │                                   │  - Quote card   │
└──────────────┬──────────────────────────────────────────────────────────────┘
               │  @langchain/langgraph-sdk  useStream()  (SSE: values, messages, updates)
┌──────────────▼──────────────── LangGraph Agent Server (agent/) ────────────┐
│  kitchen_designer  = create_deep_agent(...)          ← orchestrator        │
│   built-ins: write_todos · virtual filesystem · task(subagent)             │
│   custom state:  design: KitchenDesign  (the single source of truth)       │
│                                                                            │
│   sub-agents (via `task` tool)                                             │
│   ├─ design_planner     brief, style, zones, budget split                  │
│   ├─ layout_designer    places runs / island / items on the plan           │
│   ├─ appliance_expert   picks appliances from catalogue, specs, fit        │
│   ├─ design_checker     runs deterministic QC, explains and proposes fixes │
│   └─ sales_pricing      BOM → quote, tiers, upsells, what-if savings       │
│                                                                            │
│   deterministic Python tools: geometry, QC rules, catalogue, pricing       │
└────────────────────────────────────────────────────────────────────────────┘
```

### Why deepagents

`deepagents` (0.7.x) is a harness on top of LangGraph/LangChain v1. It gives us most of
what this use case needs without extra code:

| Need | deepagents feature |
|---|---|
| Orchestrator that plans multi-step work | `write_todos` via LangChain's `TodoListMiddleware`. deepagents 0.7 no longer adds it by default, so we add it explicitly and stream the todos to the UI. |
| Specialist agents with their own prompts/tools | `subagents=[SubAgent(...)]` + built-in `task` tool, with context isolation |
| Scratch space for briefs, notes, specs | virtual filesystem (`ls/read_file/write_file/edit_file`) with a pluggable `backend` |
| Human sign-off (approve layout, accept quote) | `interrupt_on={...}` human-in-the-loop |
| Reusable domain knowledge (NKBA guidelines, style guides) | `skills=[...]` / `memory=[...]` (markdown files loaded on demand) |
| Typed shared design state | `state_schema=` extending `DeepAgentState` |
| Serving + streaming + persistence | runs as a normal LangGraph graph (`langgraph dev` / Agent Server, checkpointer) |

If we outgrow the harness (e.g. we need a hard-wired pipeline or parallel fan-out
with custom routing), each sub-agent can be swapped for a hand-built LangGraph
`CompiledSubAgent` without touching the rest.

---

## 3. Key design decision: the design state

**The kitchen design is typed state, not chat text.** Agents change it only through
tools. The UI renders it straight from the graph state stream.

```python
class KitchenDesign(BaseModel):
    room: Room                    # walls (polygon, mm), ceiling height, doors, windows, services (water/gas/vent)
    brief: Brief | None           # household, cooking style, storage needs, style, budget, must-haves
    zones: list[Zone]             # prep / cook / clean / store / social
    items: list[PlacedItem]       # cabinets, worktops, appliances, island; x/y/rotation/width/depth/height, sku
    appliances: list[ApplianceSpec]
    qc: QCReport | None           # issues [{severity, rule, message, item_ids, suggestion}], score
    quote: Quote | None           # lines, subtotal, labour, tax, total, tier
    version: int
```

- A custom `state_schema` (subclass of `DeepAgentState`) adds `design: KitchenDesign`.
- Tools such as `set_room`, `place_item`, `move_item`, `remove_item`, `set_brief`,
  `select_appliance` and `save_quote` return `Command(update={"design": ...})`. Every
  mutation is validated: Pydantic checks, overlap and out-of-bounds checks.
- Sub-agents get the tools for their own slice of the design, and the orchestrator
  sees everything.
- **Phase 0 spike: confirmed.** Sub-agents inherit `state_schema`, and the `design`
  updates they make merge back into the parent graph state. `agent/tests/test_graph.py`
  covers this. The reducer bumps `version` past both sides on every merge, so the UI can
  always show the freshest copy, including a running sub-agent's working copy.

Units are millimetres throughout. Origin is the top-left interior corner of the room.

---

## 4. Agents

| Agent | Responsibility | Tools (custom) | Model |
|---|---|---|---|
| **Orchestrator** `kitchen_designer` | Talks to the user, gathers requirements, plans with todos, delegates, summarises, asks for approval | `set_room`, `set_brief`, `get_design`, `request_approval` + all built-ins | Claude Opus 5.5 (`claude-opus-5-5`) |
| **design_planner** | Turns chat into a structured brief: layout type (galley/L/U/island/peninsula), zones, style and palette, budget allocation | `set_brief`, `set_zones`, `lookup_style_guide` | Claude Sonnet 5 |
| **layout_designer** | Places cabinet runs, tall units, island and appliances on the plan, respecting walls, openings and services | `place_item`, `move_item`, `remove_item`, `auto_fill_run`, `get_design` | Claude Sonnet 5 |
| **appliance_expert** | Picks appliances that fit the brief, budget and space; checks dimensions, power/gas and ventilation | `search_appliances`, `get_appliance`, `select_appliance` | Claude Sonnet 5 |
| **design_checker** (QC) | Runs the deterministic rule engine, ranks issues, suggests concrete fixes, re-checks after changes | `run_qc`, `get_design` (read-only) | Claude Sonnet 5 |
| **sales_pricing** | Builds the BOM from the design, prices it, offers good/better/best tiers and savings swaps | `build_bom`, `price_quote`, `save_quote`, `search_appliances` | Claude Haiku 4.5 (cheap and fast) |

Model choice is per-sub-agent config, so we can tune cost and quality later.

### Typical flow

1. The user says "I've got a 4×3.5 m room, window on the north wall, want an island, £25k budget".
2. The orchestrator writes todos: capture room → brief → layout → appliances → QC → quote. It calls `set_room`.
3. `task(design_planner)` produces the brief and zones.
4. `task(layout_designer)` places items. The canvas animates in.
5. `task(appliance_expert)` fills the appliance slots with real SKUs from the mock catalogue.
6. `task(design_checker)` runs QC. If there are blocking issues, the orchestrator loops back to `layout_designer` (max 2 iterations).
7. `task(sales_pricing)` produces the quote.
8. An interrupt asks the user to approve or tweak ("make the island bigger", "cheaper oven"). The orchestrator routes only to the sub-agents that are needed.

### Deterministic logic

Deterministic Python does the real work, and the LLM decides what to do with the results.
None of the following is left to the model:

- **QC rules** (`agent/kitchen/qc.py`), based on NKBA-style guidelines:
  - work-triangle leg lengths (1.2–2.7 m) and total (≤ 7.9 m)
  - walkway ≥ 900 mm and work aisle ≥ 1000/1200 mm
  - landing space either side of the hob and next to the sink
  - dishwasher within 900 mm of the sink
  - no hob under a window
  - door and appliance-door swing conflicts
  - fridge not next to the oven
  - item overlaps and wall bounds
- **Geometry** with `shapely`: overlaps, clearances, distances.
- **Pricing** from a catalogue: cabinet unit prices by width and finish, worktop per m²,
  appliance SKUs, labour rates, VAT.
- **Catalogue**: a mock JSON of about 60 appliances and a cabinet range. It is kept as
  data so a real supplier feed can replace it later.

Domain guidance (guideline rationale, style descriptions) lives in `agent/skills/*.md`
and is loaded through deepagents `skills`, which keeps the prompts short.

---

## 5. Frontend: Next.js with Liquid Glass

**Stack:** Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, `motion`
(Framer Motion) for spring animation, `@langchain/langgraph-sdk` (`useStream` from
`/react`), `lucide-react` icons, `zod` for types shared with the design schema.

### Layout (desktop; stacks on mobile with a bottom-sheet chat)

- **Chat pane (left, glass sheet):**
  - streaming assistant messages;
  - "thinking" chips that show which sub-agent is working
    (`Layout designer is placing the island…`);
  - quick-reply pills ("Add an island", "Show me cheaper options");
  - approval cards for interrupts, with Approve / Edit / Reject.
- **Design canvas (centre, full-bleed):**
  - SVG floor plan rendered from `state.design`: walls, doors and windows, services
    icons, cabinets and appliances with labels;
  - QC issues as soft red halos, with the work triangle drawn as a dotted overlay;
  - pan and zoom;
  - items animate between versions (spring on x/y);
  - "Elevation" and "3D" tabs as stubs. A react-three-fiber extrusion is a stretch goal.
- **Inspector (right, floating glass cards):**
  - the agent plan, from the `todos` stream, with checkmarks;
  - a sub-agent activity timeline;
  - the QC score and issues;
  - the quote card, with a tier toggle and total.

### Liquid Glass design system (`web/components/glass/`)

- Tokens:
  - translucent fills (`rgba(255,255,255,0.12–0.22)` light / `rgba(20,20,24,0.35)` dark);
  - `backdrop-filter: blur(24px) saturate(180%)`;
  - a 1px inner specular border (gradient stroke);
  - soft layered shadows;
  - large continuous-curve radii (24–32px);
  - SF-like type (`-apple-system, "SF Pro", Inter`).
- `GlassPanel`, `GlassButton`, `GlassPill`, `GlassSegmented`, `GlassSheet`.
- Refraction and lensing on the hero surfaces (toolbar, active pills) comes from an SVG
  `feTurbulence` + `feDisplacementMap` filter. It falls back to a plain blur where that
  isn't supported (Safari/Firefox).
- A pointer-reactive specular highlight uses a CSS radial-gradient driven by mouse
  position.
- A rich, slowly drifting gradient or photographic kitchen backdrop sits behind
  everything, because glass only reads well over colour.
- Light and dark themes, `prefers-reduced-transparency` and `prefers-reduced-motion`
  fallbacks, and AA contrast on text over glass (a text scrim where needed).

### Agent ↔ UI wiring

- `useStream({ apiUrl, assistantId: "kitchen_designer", messagesKey: "messages" })`
  exposes `messages`, `values` (→ `design`, `todos`, `files`), `interrupt`, `submit` and
  `isLoading`.
- Sub-agent progress comes from streamed `updates` and tool-call messages (`task` calls
  carry `subagent_type`). A small reducer maps them onto the activity timeline.
- Thread persistence is handled by the LangGraph server's checkpointer, with the thread
  id in the URL (`/design/[threadId]`).
- Next.js route handler `/api/[..._path]` proxies to the LangGraph server, so the API key
  stays server-side.

---

## 6. Repository layout

```
langgraph-deepagents/
├── agent/                         # Python, managed with uv
│   ├── pyproject.toml             # deepagents, langgraph, langchain-anthropic, shapely, pydantic
│   ├── langgraph.json             # graphs: { "kitchen_designer": "kitchen/graph.py:agent" }
│   ├── kitchen/
│   │   ├── graph.py               # create_deep_agent(...) wiring
│   │   ├── state.py               # KitchenState(DeepAgentState) + Pydantic design models
│   │   ├── prompts.py             # orchestrator + sub-agent system prompts
│   │   ├── subagents.py           # SubAgent definitions
│   │   ├── tools/                 # room.py, layout.py, appliances.py, qc.py, pricing.py
│   │   ├── qc.py                  # deterministic rule engine
│   │   └── data/                  # appliances.json, cabinets.json, prices.json
│   ├── skills/                    # nkba-guidelines.md, styles.md, layouts.md
│   └── tests/                     # unit tests for tools/QC/pricing + scripted e2e conversations
├── web/                           # Next.js 16
│   ├── app/(chat)/design/[threadId]/page.tsx
│   ├── app/api/[..._path]/route.ts
│   ├── components/glass/*         # design system
│   ├── components/chat/*          # MessageList, Composer, ApprovalCard, SubagentChip
│   ├── components/canvas/*        # FloorPlan, Item, QCOverlay, WorkTriangle
│   ├── components/inspector/*     # PlanTodos, ActivityTimeline, QuoteCard, QCCard
│   └── lib/{schema.ts,stream.ts}
├── docs/PLAN.md
└── Makefile / justfile            # dev: runs `langgraph dev` + `next dev` together
```

---

## 7. Milestones

| Phase | Scope | Exit criteria |
|---|---|---|
| **0. Spike** (½ day) | `create_deep_agent` with 1 sub-agent + custom `design` state + one tool; run in `langgraph dev` / Studio | Sub-agent tool update to `design` visible in parent state; streaming works |
| **1. Domain core** (2 days) | Pydantic schema, geometry, QC engine, catalogue + pricing, all as plain Python with unit tests | `pytest` green; a hand-built design gets correct QC issues and quote |
| **2. Agents** (2–3 days) | Orchestrator + 5 sub-agents, prompts, skills, HITL interrupt on quote approval; QC → layout repair loop | 3 scripted conversations (galley / L+island / U) produce a valid design, QC with no blockers, and a quote |
| **3. Web shell** (2 days) | Next.js app, glass design system, chat via `useStream`, proxy route, threads | Chat end-to-end against local agent with streaming + todo panel |
| **4. Design canvas** (2 days) | SVG floor plan from state, QC overlays, work triangle, animated diffs, quote + QC cards, approval card | User watches the kitchen appear and change as they chat |
| **5. Polish & demo** (1–2 days) | Motion, empty states, onboarding prompt chips, mobile layout, dark mode, error states; LangSmith tracing; demo script | 5-minute demo runs cleanly; traces are readable |

That comes to about 2 weeks for one developer, or about 1 week with the agent and web
tracks running in parallel after Phase 1. Phase 1's schema is the contract between them.
The TS types are generated from the Pydantic models via JSON Schema.

### Stretch goals (after the POC)

- 3D view (react-three-fiber, extruded boxes with materials)
- Elevation drawings
- Photo or floor-plan upload so the room dimensions are extracted by a vision model
- Real supplier catalogue and pricing API
- PDF proposal export
- Long-term memory of user preferences (`StoreBackend`)
- Deploy to LangGraph Platform + Vercel
- Evaluation set in LangSmith: rubric-graded conversations plus deterministic QC pass rate

---

## 8. Testing and evaluation

- **Unit tests:** geometry, every QC rule (positive and negative fixtures), pricing
  maths, and tool validation.
- **Agent scenario tests:** scripted user turns run against the graph with a fixed
  model temperature. The assertions are about state, not text: room set, ≥ N items
  placed, no blocker QC issues, quote total within budget ±15%.
- **Tracing:** LangSmith on from day one, so we can see which sub-agent did what.
- **UI:** Playwright smoke test (send a message, assert the canvas renders items), plus
  visual checks of glass components in light and dark themes.

---

## 9. Risks and mitigations

| Risk | Mitigation |
|---|---|
| LLM places items with poor spatial reasoning | `auto_fill_run` tool does the packing deterministically. The LLM chooses *what* goes on which wall and in what order, and code computes coordinates. QC and the repair loop catch the rest. |
| Sub-agent state merge doesn't behave as expected | Phase 0 spike; the virtual-filesystem JSON fallback |
| Latency (5 sub-agents in sequence) | Stream todos and sub-agent chips so progress is visible; Haiku for pricing; only re-run the sub-agents affected by a change |
| Cost | Sonnet for specialists, Opus only for the orchestrator; prompt caching on long system prompts and skills |
| `backdrop-filter` / SVG displacement performance and browser support | Limit refraction to a few hero elements; reduced-transparency fallback; test on Safari |
| Glass hurts readability | Contrast tokens, text scrims, and a "reduce transparency" toggle |

---

## 10. Decisions and status

- Decided: Claude models (Opus orchestrator, Sonnet and Haiku specialists), Python
  deepagents, UK market (mm, £, VAT), a mock catalogue, and a local-only demo.
- **Done:** phases 0–4 and most of phase 5.
  - Domain core with unit tests.
  - Orchestrator and five sub-agents.
  - Approval interrupt.
  - Next.js UI with streamed sub-agent activity, the live floor plan, and QC and quote cards.
  - Light and dark themes and a mobile layout.
  - `KITCHEN_DEMO=1` replay mode for running without an API key.
- **Next:**
  - Run the three scripted conversations against the real models and tune the prompts.
  - Generate the TS types from the Pydantic models. They are hand-written in `web/lib/types.ts` for now.
  - Add a Playwright smoke test to the repo.
  - Build the elevation and 3D views.

## 11. Open questions (original)

1. **Model provider:** Claude by default (Opus 5.5 orchestrator, Sonnet 5 and Haiku 4.5
   specialists). Is this OK, or do we need provider flexibility? deepagents is
   model-agnostic via LangChain, so switching is cheap either way.
2. **Agent language:** Python `deepagents` (recommended: most mature, and `shapely`
   handles geometry) or TypeScript `deepagents` (one language across the stack)?
3. **Market and units:** UK (mm, £, VAT) assumed. Confirm.
4. **Catalogue:** is there a real product range or supplier we should model the mock
   data on?
5. **Hosting for the demo:** local only, or LangGraph Platform + Vercel?
