async function health() {
  const el = document.getElementById("health");
  const jb = document.getElementById("jira-badge");
  try {
    const r = await fetch("/api/health");
    const j = await r.json();
    const p = j.provider ? ` (${j.provider})` : "";
    el.textContent = j.llm_configured ? "LLM: configured" + p : "LLM: offline (heuristic mode)";
    el.classList.add("ok");
    jb.textContent = j.jira_configured ? "Jira: configured" : "Jira: not configured";
    jb.classList.toggle("ok", !!j.jira_configured);
  } catch {
    el.textContent = "API unreachable";
    jb.textContent = "Jira: —";
  }
}

const promptsState = { qa: "", ae: "", ca: "" };

async function loadPrompts() {
  const view = document.getElementById("prompt-view");
  try {
    const r = await fetch("/api/prompts");
    const p = await r.json();
    promptsState.qa = p.qa_analyst || "—";
    promptsState.ae = p.automation_engineer || "—";
    promptsState.ca = p.coverage_auditor || "—";
    view.textContent = promptsState.qa;
  } catch {
    view.textContent = "Unable to load prompts.";
  }
}

function renderFeatureQuality(q) {
  const el = document.getElementById("feature-quality");
  if (!q) {
    el.textContent = "Quality: —";
    return;
  }
  const checks = q.checks || {};
  const pass = Object.entries(checks)
    .map(([k, v]) => `${v ? "✓" : "✗"} ${k}`)
    .join("\n");
  const suggestions = (q.suggestions || []).map((s) => `- ${s}`).join("\n");
  el.textContent = `Feature quality: ${q.score} (${q.summary})\n${pass}${suggestions ? "\n\nSuggestions:\n" + suggestions : ""}`;
}

function fmtCov(c) {
  if (!c || typeof c !== "object") return "—";
  const parts = [];
  parts.push(`Coverage ratio: ${c.coverage_ratio ?? "—"}`);
  parts.push(`Summary: ${c.summary ?? "—"}`);
  if (c.narrative) parts.push("\n" + c.narrative);
  if (c.likely_gaps?.length) parts.push("\nLikely missing concepts: " + c.likely_gaps.join(", "));
  if (c.uncovered_requirement_lines?.length) {
    parts.push("\nWeak requirement alignment:");
    c.uncovered_requirement_lines.slice(0, 8).forEach((u) => {
      parts.push(`- (${u.overlap_score}) ${u.snippet}`);
    });
  }
  return parts.join("\n");
}

function fmtTrace(rows) {
  if (!rows?.length) return "—";
  return rows.map((r) => `[${r.agent}] ${r.step}${r.detail ? " — " + r.detail : ""}`).join("\n");
}

function showResult(data, statusEl) {
  document.getElementById("out-gherkin").textContent = data.gherkin || "—";
  document.getElementById("out-pw").textContent = data.playwright_script || "—";
  const meta = [
    `Source: ${data.source_type || "—"}`,
    data.jira_issue_key ? `Jira: ${data.jira_issue_key}` : "",
    data.upload_filename ? `File: ${data.upload_filename}` : "",
    `Session: ${data.session_id}`,
    data.coverage_markdown_path ? `Coverage (MD): ${data.coverage_markdown_path}` : "",
    data.coverage_json_path ? `Coverage (JSON): ${data.coverage_json_path}` : "",
  ]
    .filter(Boolean)
    .join(" · ");
  document.getElementById("out-meta").textContent = meta;
  document.getElementById("out-cov").textContent = fmtCov(data.coverage_report);
  document.getElementById("out-trace").textContent = fmtTrace(data.agent_trace);
  renderFeatureQuality(data.feature_quality);
  statusEl.textContent = "Done. Session: " + data.session_id;
}

async function runJson(url, opts, statusEl, btn) {
  btn.disabled = true;
  statusEl.textContent = "Running agents…";
  document.getElementById("out-gherkin").textContent = "…";
  document.getElementById("out-pw").textContent = "…";
  document.getElementById("out-cov").textContent = "…";
  document.getElementById("out-meta").textContent = "…";
  document.getElementById("out-trace").textContent = "…";
  try {
    const r = await fetch(url, opts);
    if (!r.ok) throw new Error(await r.text());
    const data = await r.json();
    showResult(data, statusEl);
  } catch (e) {
    statusEl.textContent = "Error: " + e.message;
  } finally {
    btn.disabled = false;
  }
}

document.getElementById("run").addEventListener("click", async () => {
  const feature = document.getElementById("feature").value.trim();
  const status = document.getElementById("status");
  const btn = document.getElementById("run");
  if (!feature) {
    status.textContent = "Enter a feature description.";
    return;
  }
  await runJson(
    "/api/run",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ feature_text: feature }),
    },
    status,
    btn
  );
});

document.getElementById("run-jira").addEventListener("click", async () => {
  const key = document.getElementById("jira-key").value.trim();
  const status = document.getElementById("status");
  const btn = document.getElementById("run-jira");
  if (!key) {
    status.textContent = "Enter a Jira issue key.";
    return;
  }
  await runJson(
    "/api/run/jira",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ issue_key: key }),
    },
    status,
    btn
  );
});

document.getElementById("run-upload").addEventListener("click", async () => {
  const input = document.getElementById("file");
  const status = document.getElementById("status");
  const btn = document.getElementById("run-upload");
  const f = input.files?.[0];
  if (!f) {
    status.textContent = "Choose a file first.";
    return;
  }
  const fd = new FormData();
  fd.append("file", f);
  btn.disabled = true;
  status.textContent = "Uploading & running…";
  document.getElementById("out-gherkin").textContent = "…";
  document.getElementById("out-pw").textContent = "…";
  document.getElementById("out-cov").textContent = "…";
  document.getElementById("out-meta").textContent = "…";
  document.getElementById("out-trace").textContent = "…";
  try {
    const r = await fetch("/api/run/upload", { method: "POST", body: fd });
    if (!r.ok) throw new Error(await r.text());
    const data = await r.json();
    showResult(data, status);
  } catch (e) {
    status.textContent = "Error: " + e.message;
  } finally {
    btn.disabled = false;
  }
});

document.getElementById("check-quality").addEventListener("click", async () => {
  const feature = document.getElementById("feature").value.trim();
  const status = document.getElementById("status");
  if (!feature) {
    status.textContent = "Enter a feature description first.";
    return;
  }
  try {
    const r = await fetch("/api/feature-quality", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ feature_text: feature }),
    });
    if (!r.ok) throw new Error(await r.text());
    renderFeatureQuality(await r.json());
    status.textContent = "Feature quality assessed.";
  } catch (e) {
    status.textContent = "Error: " + e.message;
  }
});

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    const tab = btn.getAttribute("data-tab");
    document.getElementById("prompt-view").textContent = promptsState[tab] || "—";
  });
});

health();
loadPrompts();
