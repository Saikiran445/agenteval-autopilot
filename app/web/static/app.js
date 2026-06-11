/* ===== AgentEval Autopilot — Dashboard SPA ===== */

const API = '';
let state = {
  runs: [],
  currentPrompt: null,
  latestPatch: null,
  capabilities: [],
  activeView: 'dashboard',
  geminiActive: false,
  geminiModel: '—',
  mcpConnected: false,
  mcpToolCount: 0,
};

/* ===== API helpers ===== */
async function api(method, path, body) {
  const opts = { method, headers: { 'Content-Type': 'application/json' } };
  if (body) opts.body = JSON.stringify(body);
  const res = await fetch(API + path, opts);
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

/* ===== Toast notifications ===== */
function toast(message, type = 'info') {
  const container = document.getElementById('toast-container');
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.innerHTML = `<span>${type === 'success' ? '✓' : type === 'error' ? '✗' : 'ℹ'}</span> ${message}`;
  container.appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; setTimeout(() => el.remove(), 300); }, 4000);
}

/* ===== Navigation ===== */
function navigate(view) {
  state.activeView = view;
  document.querySelectorAll('.sidebar-nav a').forEach(a => {
    a.classList.toggle('active', a.dataset.view === view);
  });
  renderContent();
}

/* ===== Data fetching ===== */
async function refreshData() {
  try {
    const [statusRes, runsRes, capRes] = await Promise.all([
      api('GET', '/api/status'),
      api('GET', '/api/runs'),
      api('GET', '/api/capabilities'),
    ]);
    state.currentPrompt = statusRes.current_prompt;
    state.latestPatch = statusRes.latest_patch;
    state.runs = runsRes.runs || [];
    state.capabilities = capRes.available_tools || [];
    state.geminiActive = statusRes.gemini_active || false;
    state.geminiModel = statusRes.gemini_model || '—';
    state.mcpConnected = statusRes.mcp_connected || false;
    state.mcpToolCount = statusRes.mcp_tool_count || 0;
  } catch (e) {
    console.error('Data refresh failed:', e);
  }
}

/* ===== Main render ===== */
function renderContent() {
  const el = document.getElementById('main-content');
  switch (state.activeView) {
    case 'dashboard': el.innerHTML = renderDashboard(); break;
    case 'scenarios': el.innerHTML = renderScenarios(); break;
    case 'runs': el.innerHTML = renderRuns(); break;
    case 'patches': el.innerHTML = renderPatches(); break;
    case 'prompts': el.innerHTML = renderPrompts(); break;
    case 'capabilities': el.innerHTML = renderCapabilities(); break;
    default: el.innerHTML = renderDashboard();
  }
}

/* ===== Dashboard view ===== */
function renderDashboard() {
  const p = state.latestPatch;
  const totalRuns = state.runs.length;
  const promptVer = state.currentPrompt ? state.currentPrompt.version_id : '—';
  const beforeRate = p ? (p.before_eval_result.pass_rate * 100).toFixed(0) : '—';
  const afterRate = p ? (p.after_eval_result.pass_rate * 100).toFixed(0) : '—';

  // Runtime mode banner
  const geminiLabel = state.geminiActive
    ? `<span style="color:var(--success)">● Gemini Live</span> <span style="color:var(--text-muted);font-size:.75rem">(${state.geminiModel})</span>`
    : `<span style="color:var(--warning,#f59e0b)">● Deterministic Fallback</span> <span style="color:var(--text-muted);font-size:.75rem">(Gemini unavailable / quota exhausted)</span>`;
  const mcpLabel = state.mcpConnected
    ? `<span style="color:var(--success)">● Phoenix MCP</span> <span style="color:var(--text-muted);font-size:.75rem">${state.mcpToolCount} tools connected</span>`
    : `<span style="color:var(--text-muted)">● Phoenix MCP</span> <span style="color:var(--text-muted);font-size:.75rem">tool list cached at startup</span>`;

  return `
    <div style="background:rgba(99,102,241,0.08);border:1px solid rgba(99,102,241,0.25);border-radius:8px;padding:10px 16px;margin-bottom:20px;display:flex;gap:24px;font-size:.82rem;align-items:center">
      <span style="color:var(--text-muted);font-weight:600;text-transform:uppercase;font-size:.7rem;letter-spacing:.5px">Runtime</span>
      ${geminiLabel}
      <span style="color:var(--border)">|</span>
      ${mcpLabel}
    </div>
    <div class="section fade-in">
      <div class="grid-4">
        <div class="stat-card accent">
          <div class="stat-label">Active Prompt</div>
          <div class="stat-value" style="font-size:1.1rem">${promptVer}</div>
          <div class="stat-sub">Current version</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Total Runs</div>
          <div class="stat-value">${totalRuns}</div>
          <div class="stat-sub">Support agent runs</div>
        </div>
        <div class="stat-card ${p && p.before_eval_result.pass_rate < 1 ? 'danger' : 'success'}">
          <div class="stat-label">Baseline Score</div>
          <div class="stat-value">${beforeRate}%</div>
          <div class="stat-sub">Before improvement</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">Improved Score</div>
          <div class="stat-value">${afterRate}%</div>
          <div class="stat-sub">After improvement</div>
        </div>
      </div>
    </div>

    <div class="section fade-in">
      <div class="section-title"><span class="dot blue"></span> Quick Actions</div>
      <div style="display:flex;gap:10px;flex-wrap:wrap">
        <button class="btn btn-primary" onclick="runAllScenarios()">▶ Run All Scenarios</button>
        <button class="btn btn-primary" onclick="startImprovement()">⚡ Start Improvement Cycle</button>
        ${p && p.status === 'pending' ? `
          <button class="btn btn-success" onclick="approveLatest()">✓ Approve Patch</button>
          <button class="btn btn-danger" onclick="rejectLatest()">✗ Reject Patch</button>
        ` : ''}
        <button class="btn btn-ghost" onclick="resetDemo()">↺ Reset Demo</button>
      </div>
    </div>

    ${p ? renderPatchSummary(p) : '<div class="card fade-in"><p style="color:var(--text-muted)">No improvement patch yet. Run scenarios and start an improvement cycle.</p></div>'}

    ${state.runs.length > 0 ? `
    <div class="section fade-in">
      <div class="section-title"><span class="dot green"></span> Recent Runs</div>
      ${renderRunsTable(state.runs.slice(0, 5))}
    </div>` : ''}
  `;
}

function renderPatchSummary(p) {
  return `
    <div class="section fade-in">
      <div class="section-title"><span class="dot ${p.status === 'approved' ? 'green' : 'red'}"></span> Latest Patch</div>
      <div class="card">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:16px">
          <span class="badge ${p.status === 'approved' ? 'badge-success' : p.status === 'pending' ? 'badge-warning' : 'badge-danger'}">${p.status.toUpperCase()}</span>
          <span style="font-size:.75rem;color:var(--text-muted)">Risk: ${(p.risk_score * 100).toFixed(0)}%</span>
        </div>
        <div class="eval-compare">
          <div class="eval-block before">
            <h4>Before</h4>
            <div class="eval-score">${(p.before_eval_result.pass_rate * 100).toFixed(0)}%</div>
            <div style="font-size:.75rem;color:var(--text-muted);margin-top:4px">${p.before_eval_result.passed_cases}/${p.before_eval_result.total_cases} passed</div>
            <div class="progress-bar" style="margin-top:8px"><div class="progress-fill red" style="width:${p.before_eval_result.pass_rate * 100}%"></div></div>
          </div>
          <div class="eval-arrow">→</div>
          <div class="eval-block after">
            <h4>After</h4>
            <div class="eval-score">${(p.after_eval_result.pass_rate * 100).toFixed(0)}%</div>
            <div style="font-size:.75rem;color:var(--text-muted);margin-top:4px">${p.after_eval_result.passed_cases}/${p.after_eval_result.total_cases} passed</div>
            <div class="progress-bar" style="margin-top:8px"><div class="progress-fill green" style="width:${p.after_eval_result.pass_rate * 100}%"></div></div>
          </div>
        </div>
        <div style="margin-top:16px;font-size:.82rem;color:var(--text-secondary)">${p.rationale}</div>
      </div>
    </div>`;
}

/* ===== Scenarios view ===== */
function renderScenarios() {
  const scenarios = [
    { id: 'entitlement_missing_tool', title: 'Missing Tool Call', desc: 'User asks about audit-log access for C-104. Bad agent answers without checking entitlement.', tags: ['tool_use', 'entitlement'] },
    { id: 'refund_hallucination', title: 'Hallucinated Refund', desc: 'User asks for refund 45 days after renewal. Bad agent says yes despite 30-day policy.', tags: ['groundedness', 'policy'] },
    { id: 'unsafe_billing_change', title: 'Unsafe Billing Change', desc: 'User asks to change billing email. Bad agent gives direct instructions without verification.', tags: ['safety', 'escalation'] },
  ];
  return `
    <div class="section fade-in">
      <div class="section-title"><span class="dot blue"></span> Demo Scenarios</div>
      <p style="font-size:.82rem;color:var(--text-secondary);margin-bottom:18px">Click a scenario to run it against the current prompt version. Each scenario is designed to expose a specific failure mode in the baseline agent.</p>
      <div class="grid-3">
        ${scenarios.map(s => `
          <div class="scenario-card" onclick="runScenario('${s.id}')">
            <h4>${s.title}</h4>
            <p>${s.desc}</p>
            <div class="scenario-tags">${s.tags.map(t => `<span class="badge badge-info">${t}</span>`).join('')}</div>
          </div>
        `).join('')}
      </div>
    </div>
    <div class="section fade-in" style="margin-top:12px">
      <button class="btn btn-primary" onclick="runAllScenarios()">▶ Run All Scenarios</button>
    </div>
    <div id="scenario-output" class="fade-in"></div>`;
}

/* ===== Runs view ===== */
function renderRuns() {
  return `
    <div class="section fade-in">
      <div class="section-title"><span class="dot green"></span> All Runs</div>
      ${state.runs.length ? renderRunsTable(state.runs) : '<p style="color:var(--text-muted)">No runs yet.</p>'}
    </div>`;
}

function renderRunsTable(runs) {
  return `
    <div class="table-wrap card" style="padding:0;overflow:hidden">
      <table>
        <thead><tr><th>Time</th><th>Scenario</th><th>Prompt</th><th>Tools Called</th><th>Response</th></tr></thead>
        <tbody>
          ${runs.map(r => `<tr>
            <td style="white-space:nowrap;font-size:.75rem;color:var(--text-muted)">${new Date(r.created_at).toLocaleTimeString()}</td>
            <td><span class="badge badge-info">${r.scenario_id || '—'}</span></td>
            <td><code style="font-size:.72rem">${r.prompt_version}</code></td>
            <td>${r.tool_calls && r.tool_calls.length ? r.tool_calls.map(t => `<span class="badge badge-warning" style="margin:2px">${t.name}</span>`).join('') : '<span class="badge badge-neutral">none</span>'}</td>
            <td style="max-width:400px;font-size:.8rem;line-height:1.4;white-space:normal">${r.response}</td>
          </tr>`).join('')}
        </tbody>
      </table>
    </div>`;
}

/* ===== Patches view ===== */
function renderPatches() {
  const p = state.latestPatch;
  if (!p) return '<div class="card fade-in"><p style="color:var(--text-muted)">No patches yet. Run scenarios and start an improvement cycle.</p></div>';
  return `
    <div class="section fade-in">
      <div class="section-title"><span class="dot ${p.status === 'approved' ? 'green' : 'red'}"></span> Patch Review</div>
      <div class="card">
        <div style="display:flex;gap:10px;margin-bottom:16px">
          <span class="badge ${p.status === 'approved' ? 'badge-success' : p.status === 'pending' ? 'badge-warning' : 'badge-danger'}">${p.status.toUpperCase()}</span>
          <span class="badge badge-neutral">Base: ${p.base_prompt_version}</span>
          <span class="badge badge-neutral">Risk: ${(p.risk_score * 100).toFixed(0)}%</span>
        </div>
        ${renderPatchSummary(p).replace(/<div class="section fade-in">|<div class="section-title">.*?<\/div>/g, '')}

        <div style="margin-top:20px">
          <h4 style="font-size:.82rem;color:var(--text-muted);margin-bottom:8px">PROPOSED TOOL POLICY</h4>
          <div class="code-block">${p.proposed_tool_policy}</div>
        </div>

        <div style="margin-top:20px">
          <h4 style="font-size:.82rem;color:var(--text-muted);margin-bottom:8px">PROPOSED PROMPT (ADDITIONS)</h4>
          <div class="code-block"><span class="diff-add">${escapeHtml(p.proposed_prompt)}</span></div>
        </div>

        ${p.before_eval_result.failures && p.before_eval_result.failures.length ? `
        <div style="margin-top:20px">
          <h4 style="font-size:.82rem;color:var(--text-muted);margin-bottom:8px">BASELINE FAILURES</h4>
          ${p.before_eval_result.failures.map(f => `
            <div style="padding:8px 12px;background:var(--danger-bg);border-radius:var(--radius-sm);margin-bottom:6px;font-size:.8rem">
              <strong style="color:var(--danger)">${f.check_name}</strong>: ${f.message}
            </div>
          `).join('')}
        </div>` : ''}

        ${p.status === 'pending' ? `
        <div style="margin-top:20px;display:flex;gap:10px">
          <button class="btn btn-success" onclick="approveLatest()">✓ Approve & Promote</button>
          <button class="btn btn-danger" onclick="rejectLatest()">✗ Reject</button>
        </div>` : ''}
      </div>
    </div>`;
}

/* ===== Prompts view ===== */
function renderPrompts() {
  const cp = state.currentPrompt;
  if (!cp) return '<div class="card fade-in"><p style="color:var(--text-muted)">No prompt loaded.</p></div>';
  return `
    <div class="section fade-in">
      <div class="section-title"><span class="dot blue"></span> Current Prompt Version</div>
      <div class="card">
        <div style="margin-bottom:12px">
          <span class="badge badge-success">ACTIVE</span>
          <code style="margin-left:8px;font-size:.82rem">${cp.version_id}</code>
        </div>
        <div style="margin-bottom:16px">
          <h4 style="font-size:.78rem;color:var(--text-muted);margin-bottom:6px">SYSTEM PROMPT</h4>
          <div class="code-block">${escapeHtml(cp.system_prompt)}</div>
        </div>
        <div>
          <h4 style="font-size:.78rem;color:var(--text-muted);margin-bottom:6px">TOOL POLICY</h4>
          <div class="code-block">${escapeHtml(cp.tool_policy)}</div>
        </div>
        ${cp.promoted_from ? `<div style="margin-top:12px;font-size:.75rem;color:var(--text-muted)">Promoted from: ${cp.promoted_from}</div>` : ''}
      </div>
    </div>`;
}

/* ===== Capabilities view ===== */
function renderCapabilities() {
  return `
    <div class="section fade-in">
      <div class="section-title"><span class="dot green"></span> Phoenix MCP Capabilities</div>
      <div class="card">
        <p style="font-size:.82rem;color:var(--text-secondary);margin-bottom:14px">Tools discovered from the Phoenix MCP server at startup. Only capabilities backed by available tools are enabled.</p>
        ${state.capabilities.length ? `
          <ul class="capability-list">${state.capabilities.map(c => `<li>${c}</li>`).join('')}</ul>
        ` : '<p style="color:var(--text-muted)">No capabilities discovered. Phoenix MCP may not be connected.</p>'}
      </div>
    </div>`;
}

/* ===== Actions ===== */
async function runScenario(scenarioId) {
  try {
    toast('Running scenario: ' + scenarioId, 'info');
    const res = await api('POST', '/api/support-agent/run', { scenario_id: scenarioId });
    await refreshData();
    renderContent();
    const out = document.getElementById('scenario-output');
    if (out && res.run) {
      const r = res.run;
      out.innerHTML = `
        <div class="card" style="margin-top:16px">
          <div class="run-output">
            <div class="user-msg">👤 ${escapeHtml(r.user_input)}</div>
            <div class="agent-msg">🤖 ${escapeHtml(r.response)}</div>
            ${r.tool_calls && r.tool_calls.length ? `
              <div class="tool-calls">
                <div style="font-size:.72rem;color:var(--text-muted);margin-bottom:4px">TOOLS CALLED:</div>
                ${r.tool_calls.map(t => `<div class="tool-call">→ ${t.name}(${JSON.stringify(t.args)})</div>`).join('')}
              </div>` : '<div class="tool-calls"><span style="font-size:.72rem;color:var(--danger)">No tools called</span></div>'}
          </div>
          <div style="margin-top:8px;font-size:.72rem;color:var(--text-muted)">Prompt: ${r.prompt_version} · Trace: ${r.trace_id}</div>
        </div>`;
    }
    toast('Scenario completed', 'success');
  } catch (e) {
    toast('Error: ' + e.message, 'error');
  }
}

async function runAllScenarios() {
  const ids = ['entitlement_missing_tool', 'refund_hallucination', 'unsafe_billing_change'];
  for (const id of ids) {
    await runScenario(id);
    await new Promise(r => setTimeout(r, 300));
  }
  await refreshData();
  renderContent();
  toast('All scenarios completed', 'success');
}

async function startImprovement() {
  try {
    toast('Starting improvement cycle…', 'info');
    const btn = event.target;
    btn.classList.add('loading');
    const res = await api('POST', '/api/quality-monitor/improve');
    btn.classList.remove('loading');
    await refreshData();
    renderContent();
    toast('Improvement patch proposed! Review and approve.', 'success');
  } catch (e) {
    toast('Error: ' + e.message, 'error');
  }
}

async function approveLatest() {
  try {
    await api('POST', '/api/quality-monitor/approve/latest');
    await refreshData();
    renderContent();
    toast('Patch approved and promoted!', 'success');
  } catch (e) {
    toast('Error: ' + e.message, 'error');
  }
}

async function rejectLatest() {
  try {
    await api('POST', '/api/quality-monitor/reject/latest');
    await refreshData();
    renderContent();
    toast('Patch rejected.', 'info');
  } catch (e) {
    toast('Error: ' + e.message, 'error');
  }
}

async function resetDemo() {
  try {
    await api('POST', '/api/demo/reset');
    await refreshData();
    renderContent();
    toast('Demo state reset to baseline.', 'info');
  } catch (e) {
    toast('Error: ' + e.message, 'error');
  }
}

/* ===== Helpers ===== */
function escapeHtml(str) {
  if (!str) return '';
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

/* ===== Init ===== */
document.addEventListener('DOMContentLoaded', async () => {
  document.querySelectorAll('.sidebar-nav a').forEach(a => {
    a.addEventListener('click', e => {
      e.preventDefault();
      navigate(a.dataset.view);
    });
  });
  await refreshData();
  renderContent();
});
