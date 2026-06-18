# AgentEval Autopilot

> A Gemini agent that observes its own traces in Arize Phoenix, turns failures into evals, proposes safer prompt/tool-policy fixes, and asks a human to approve promotion.

**Track:** Arize Partner Track  
**Hackathon:** [Google Cloud Rapid Agent Hackathon 2026](https://rapid-agent.devpost.com/)

**Important Note for Judges:** I use the Google Gen AI SDK (`google-genai`) as my code-owned Agent Builder-equivalent runtime per Arize track guidance. This provides the custom control necessary for self-improving prompt loops.

## The Problem: Uncaught Agent Drift
Imagine a customer asks a support chatbot for a refund. The agent hallucinates the policy and wrongly approves a $500 refund, completely skipping the required database check. This happens in roughly 15% of complex edge cases, costing enterprises thousands of dollars and creating massive compliance risks. Currently, human engineers must manually sift through telemetry traces, write new evals, and deploy prompt patches—a slow, reactive process.

**AgentEval Autopilot** fixes this automatically. It acts as an autonomous, asynchronous AI engineering teammate. Running entirely in the background so it never impacts live customer chat latency, it watches traces, catches failures (like the $500 hallucinated refund), writes evals, and proposes safe prompt patches for human review.

## Architecture

```
Browser Dashboard
  → FastAPI + SPA Dashboard
       → Demo Support Agent (Gemini + Function Calling)
            → CloudCart business tools
            → OpenInference tracing → Phoenix
       → Quality Monitor Agent (Gemini)
            → Phoenix MCP client → trace/span/prompt inspection
            → Deterministic + Gemini-as-judge evals
            → Prompt/tool-policy patch generation
       → Approval Dashboard
            → Prompt diff + before/after eval scores
            → Approve/Reject/Rollback
```

## Key Features

- **Gemini-powered support agent** with function calling for CloudCart tools
- **Self-improvement loop**: traces → failures → evals → prompt patches → human approval
- **Arize Phoenix tracing** via OpenInference instrumentation
- **Phoenix MCP integration** for runtime trace inspection
- **Before/after eval comparison** with deterministic and Gemini-as-judge evaluators
- **Human-in-the-loop approval** — never auto-promotes prompt changes
- **Premium operational console** — dark-mode dashboard for judges

## Quick Start

### Option 1: Docker Compose (recommended)

```bash
cp .env.example .env
# Edit .env with your GEMINI_API_KEY
docker compose up
```

- App: http://localhost:8000
- Phoenix UI: http://localhost:6006

### Option 2: Local Development

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"

# Start Phoenix separately
docker run -p 6006:6006 arizephoenix/phoenix:latest

# Configure
cp .env.example .env
# Edit .env with your GEMINI_API_KEY and PHOENIX_BASE_URL=http://localhost:6006

# Run
uvicorn app.main:app --reload --reload-exclude 'logs/*'
```

## ⏱️ 2-Minute Demo Golden Path

To see the exact value of this project and prove that it generalizes across multiple failure modes in under 2 minutes:

1. **Open the Dashboard:** Go to http://localhost:8000
2. **Observe the Failures:** Click **Scenarios** > **▶ Run All Scenarios**. The baseline agent will fail three distinct ways (missing a tool call, hallucinating a refund policy, and executing an unsafe billing change).
3. **Trigger the Fix:** Go to **Dashboard** > Click **⚡ Start Improvement Cycle**.
   - *Behind the scenes, Gemini acts as a judge, analyzes all three failure traces via Phoenix MCP, writes new eval cases, and generates a unified, strict tool-policy patch that fixes all observed issues.*
4. **Review the Scorecard:** A highly polished UI will appear showing a **0% → 100%** pass rate improvement across all failure modes.
5. **Approve:** Click **✓ Approve Patch**. The system promotes the new, safer prompt.
6. **Verify the Fix:** Run **▶ Run All Scenarios** again. The agent now perfectly calls the required tools, adheres to policies, and escalates appropriately.

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Dashboard UI |
| GET | `/api/status` | Current prompt, latest patch, run count |
| GET | `/api/runs` | All support agent runs |
| POST | `/api/support-agent/run` | Run a scenario or custom message |
| POST | `/api/quality-monitor/improve` | Start improvement cycle |
| POST | `/api/quality-monitor/approve/latest` | Approve latest patch |
| POST | `/api/quality-monitor/reject/latest` | Reject latest patch |
| POST | `/api/demo/reset` | Reset to baseline |
| GET | `/api/capabilities` | Phoenix MCP capability report |
| GET | `/api/prompts/current` | Current prompt details |
| GET | `/api/patches` | All patches |
| GET | `/api/findings` | Trace findings |

## Hackathon Compliance

- ✅ **Gemini** powers both agents and the judge evaluator
- ✅ **Arize Phoenix** receives all traces via OpenInference
- ✅ **Phoenix MCP** used for runtime trace inspection
- ✅ **Human approval** required before prompt promotion
- ✅ **Web app** with operational console dashboard
- ✅ **Open source** with MIT license

## License

MIT
