"""FastAPI entrypoint for AgentEval Autopilot."""

import os
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.bootstrap import phoenix_mcp, quality_monitor, repo, reset_demo_state, support_agent
from app.evals.cases import DEMO_CASES, get_demo_case
from app.serialization import to_dict
from app.storage.models import ApprovalDecision


WEB_DIR = Path(__file__).parent / "web"

app = FastAPI(title="AgentEval Autopilot")

# Mount static assets
app.mount("/static", StaticFiles(directory=str(WEB_DIR / "static")), name="static")


class SupportRunRequest(BaseModel):
    scenario_id: Optional[str] = None
    message: Optional[str] = None


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index():
    template_path = WEB_DIR / "templates" / "index.html"
    return HTMLResponse(template_path.read_text())


# ── Status (combined endpoint for the dashboard) ────────────────────
@app.get("/api/status")
def status():
    current_prompt = repo.get_current_prompt()
    latest_patch = repo.latest_patch()
    mcp_report = phoenix_mcp.capability_report()
    return {
        "current_prompt": to_dict(current_prompt),
        "latest_patch": to_dict(latest_patch) if latest_patch else None,
        "total_runs": len(repo.runs),
        "prompt_version": current_prompt.version_id,
        # Runtime mode — surfaced in the UI for transparency
        "gemini_active": support_agent._client is not None,
        "gemini_model": support_agent._model,
        "mcp_connected": mcp_report.get("connected", False),
        "mcp_tool_count": len(mcp_report.get("available_tools", [])),
    }



# ── Demo reset ──────────────────────────────────────────────────────
@app.post("/api/demo/reset")
def reset_demo():
    reset_demo_state()
    return {"status": "reset", "current_prompt_version": repo.current_prompt_version_id}


# ── Capabilities ────────────────────────────────────────────────────
@app.get("/api/capabilities")
def capabilities():
    return phoenix_mcp.capability_report()


# ── Runs ────────────────────────────────────────────────────────────
@app.get("/api/runs")
def list_runs():
    return {"runs": to_dict(repo.list_runs())}


# ── Support agent ───────────────────────────────────────────────────
@app.post("/api/support-agent/run")
def run_support_agent(payload: SupportRunRequest):
    if payload.scenario_id:
        case = get_demo_case(payload.scenario_id)
        message = case.input
        scenario_id = case.scenario_id
    elif payload.message:
        message = payload.message
        scenario_id = "custom"
    else:
        raise HTTPException(status_code=400, detail="Provide scenario_id or message.")

    run = support_agent.run(message, repo.get_current_prompt(), scenario_id=scenario_id)
    repo.save_run(run)
    return {"run": to_dict(run)}


# ── Quality monitor ─────────────────────────────────────────────────
@app.post("/api/quality-monitor/improve")
def improve():
    patch = quality_monitor.propose_improvement()
    return {"patch": to_dict(patch)}


@app.post("/api/quality-monitor/approve/latest")
def approve_latest():
    patch = repo.latest_patch()
    if not patch:
        raise HTTPException(status_code=404, detail="No patch exists.")
    if patch.status != "pending":
        raise HTTPException(status_code=400, detail="Patch is already {}.".format(patch.status))
    prompt = quality_monitor.approve_patch(patch)
    repo.save_approval(
        ApprovalDecision(
            patch_id=patch.patch_id,
            decision="approved",
            reason="Approved through dashboard.",
        )
    )
    return {"status": "approved", "prompt": to_dict(prompt)}


@app.post("/api/quality-monitor/reject/latest")
def reject_latest():
    patch = repo.latest_patch()
    if not patch:
        raise HTTPException(status_code=404, detail="No patch exists.")
    patch.status = "rejected"
    repo.save_patch(patch)
    repo.save_approval(
        ApprovalDecision(
            patch_id=patch.patch_id,
            decision="rejected",
            reason="Rejected through dashboard.",
        )
    )
    return {"status": "rejected", "patch_id": patch.patch_id}


# ── Prompts ─────────────────────────────────────────────────────────
@app.get("/api/prompts/current")
def current_prompt():
    return {"prompt": to_dict(repo.get_current_prompt())}


@app.get("/api/prompts/versions")
def prompt_versions():
    return {"versions": to_dict(list(repo.prompt_versions.values()))}


# ── Patches ─────────────────────────────────────────────────────────
@app.get("/api/patches")
def list_patches():
    patches = sorted(repo.patches.values(), key=lambda p: p.created_at, reverse=True)
    return {"patches": to_dict(list(patches))}


# ── Findings ────────────────────────────────────────────────────────
@app.get("/api/findings")
def list_findings():
    patch = repo.latest_patch()
    if not patch:
        return {"findings": []}
    findings = []
    for f in patch.before_eval_result.failures:
        findings.append({
            "check_name": f.check_name,
            "message": f.message,
            "scenario_id": f.scenario_id,
            "evidence_refs": f.evidence_refs,
        })
    return {"findings": findings}
