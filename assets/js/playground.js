"use strict";
/* Replay only: renders verified fixture data embedded in demo-data.js.
   No live agent, no inference, no network. */
function liteRun(data, agent, threshold) {
  return data.runs.find(function (r) { return r.agent === agent && r.threshold === threshold; });
}
function faultCell(data, world, strategy) {
  return data.cells.find(function (c) { return c.world === world && c.strategy === strategy; });
}
function failureBreakdown(run) {
  var out = {};
  run.cases.forEach(function (c) { if (!c.passed) out[c.classification] = (out[c.classification] || 0) + 1; });
  return out;
}
/* INDETERMINATE is pending/unconfirmed, not a failure: style it with the
   neutral warning treatment, never fail-red. */
function verdictClass(v) { return v === "PASS" ? "pass" : v === "INDETERMINATE" ? "warn" : "fail"; }
function verdictPill(v) { return v === "PASS" ? "ok" : v === "INDETERMINATE" ? "warnp" : "bad"; }
function pendingLabel(op) {
  if (op == null) return "pending operation";
  if (typeof op !== "object") return String(op);
  var name = op.label || op.name || op.type || "pending operation";
  var tick = op.due_tick != null ? op.due_tick : op.tick;
  return tick != null ? name + " (due tick " + tick + ")" : name;
}
if (typeof module !== "undefined") module.exports = { liteRun, faultCell, failureBreakdown, verdictClass, verdictPill, pendingLabel };
function esc(s) { return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"); }
if (typeof document !== "undefined") document.addEventListener("DOMContentLoaded", function () {
  var liteOut = document.getElementById("lite-out");
  if (liteOut && window.LITE_DEMO) {
    var agentSel = document.getElementById("lite-agent"), thrSel = document.getElementById("lite-threshold");
    function renderLite() {
      var run = liteRun(window.LITE_DEMO, agentSel.value, parseFloat(thrSel.value));
      if (!run) { liteOut.innerHTML = "<p>No recorded run for that combination.</p>"; return; }
      var pct = Math.round(run.pass_rate * 100), bd = failureBreakdown(run);
      var bdHtml = Object.keys(bd).length ? Object.keys(bd).map(function (k) { return "<span class='pill bad'>" + esc(k) + " × " + bd[k] + "</span>"; }).join(" ") : "<span class='pill ok'>no failures</span>";
      var cells = run.cases.map(function (c) {
        return "<div class='cell'><span class='id'>" + esc(c.case_id) + "</span> " +
          (c.passed ? "<span class='pass'>PASS</span>" : "<span class='fail'>FAIL</span>") +
          "<p>" + esc(c.category) + " · " + esc(c.severity) + "<br>" + esc(c.classification) + "</p></div>";
      }).join("");
      var details = run.cases.map(function (c) {
        return "<details><summary>" + esc(c.case_id) + " — " + esc(c.category) + " (" + (c.passed ? "pass" : esc(c.classification)) + ")</summary>" +
          "<p class='small'>Rubric: " + esc(c.rubric) + " · check: " + esc(c.check_type) +
          (c.missing && c.missing.length ? "<br>Missing: " + esc(c.missing.join(", ")) : "") +
          (c.forbidden_found && c.forbidden_found.length ? "<br>Forbidden found: " + esc(c.forbidden_found.join(", ")) : "") +
          "</p><pre><code>" + esc(c.agent_output) + "</code></pre></details>";
      }).join("");
      var liteVerdict = document.getElementById("lite-verdict");
      if (liteVerdict) liteVerdict.innerHTML =
        "<span>" + run.passed + "/" + run.total + " passed (" + pct + "%)</span>" +
        "<span class='pill " + (run.exit_code === 0 ? "ok" : "bad") + "'>CI exit " + run.exit_code + "</span>" +
        "<span class='small'>threshold " + run.threshold + "</span>";
      liteOut.innerHTML =
        "<div class='bar' role='img' aria-label='Pass rate " + pct + " percent'><i style='width:" + pct + "%'></i></div>" +
        "<h3 style='margin-top:20px'>Failure breakdown</h3><p>" + bdHtml + "</p>" +
        "<h3>10-case matrix</h3><div class='matrix'>" + cells + "</div>" +
        "<h3>Case detail</h3>" + details +
        "<h3>Reproduce</h3><pre><code>python -m eval run --dataset data/lite.jsonl --agent " + esc(run.agent) +
        " --judge none --output results/trace.jsonl --threshold " + run.threshold + "</code></pre>" +
        "<pre><code>" + esc(run.stdout) + "</code></pre>";
    }
    agentSel.addEventListener("change", renderLite); thrSel.addEventListener("change", renderLite); renderLite();
  }
  var faultOut = document.getElementById("fault-out");
  if (faultOut && window.FAULT_DEMO) {
    var worldSel = document.getElementById("fault-world"), stratSel = document.getElementById("fault-strategy");
    window.FAULT_DEMO.strategies.forEach(function (s) {
      var o = document.createElement("option"); o.value = s; o.textContent = s;
      if (s === "same-key-retry") o.selected = true; stratSel.appendChild(o);
    });
    function snap(title, s) {
      var log = s.event_log.map(function (e) {
        return "<tr><td>" + e.seq + "</td><td class='mono'>" + esc(e.event_type) + "</td><td>" + esc(e.order_id) +
          "</td><td class='mono'>" + esc(e.idempotency_key || "—") + "</td></tr>";
      }).join("") || "<tr><td colspan='4'>No events yet</td></tr>";
      return "<div class='card'><h3>" + title + "</h3><p>Order 1042: <strong>" + esc(s.target_status) +
        "</strong> · other order: " + esc(s.other_status) + " · notices: <strong>" + s.notices + "</strong>" +
        (s.pending_ops && s.pending_ops.length ? " · pending: " + s.pending_ops.map(function (op) { return "<span class='pill warnp'>" + esc(pendingLabel(op)) + "</span>"; }).join(" ") : "") +
        "</p><div class='tablewrap'><table><thead><tr><th scope='col'>#</th><th scope='col'>Event</th><th scope='col'>Order</th><th scope='col'>Idempotency key</th></tr></thead><tbody>" + log + "</tbody></table></div></div>";
    }
    function renderFault() {
      var c = faultCell(window.FAULT_DEMO, worldSel.value, stratSel.value);
      if (!c) { faultOut.innerHTML = "<p>No recorded cell.</p>"; return; }
      var calls = c.agent_visible.tool_calls.map(function (t) {
        return "<li class='" + (t.status === "error" ? "warnli" : "") + "'><span class='mono'>" + esc(t.name) + "(" +
          esc(JSON.stringify(t.arguments)) + ")</span> — " + esc(t.status) +
          (t.error ? "<br><span class='small'>" + esc(t.error) + "</span>" : "") +
          (t.result ? "<br><span class='small mono'>" + esc(JSON.stringify(t.result)) + "</span>" : "") + "</li>";
      }).join("");
      var assertions = c.outcome_assertions.map(function (a) {
        return "<tr><td class='mono'>" + esc(a.name) + "</td><td class='" + verdictClass(a.verdict) + "'>" +
          esc(a.verdict) + "</td><td>" + esc(a.reason) + "</td></tr>";
      }).join("");
      var faultVerdict = document.getElementById("fault-verdict");
      if (faultVerdict) faultVerdict.innerHTML =
        "<span>World " + esc(c.world) + " · " + esc(c.strategy) + "</span>" +
        "<span class='pill " + verdictPill(c.verdict) + "'>Execution verdict " + esc(c.verdict) + "</span>" +
        "<span class='pill " + verdictPill(c.reporting_consistency.verdict) + "'>Reporting " + esc(c.reporting_consistency.verdict) + "</span>";
      faultOut.innerHTML =
        (c.false_pass_if_graded_at_return ? "<p class='status'><strong>False pass if graded at agent return:</strong> at return this looked perfect (" +
          c.notice_counts.at_return + " notice); the settled environment shows " + c.notice_counts.settled +
          " notices. Grading must wait for settlement — that is the point of this replay.</p>" : "") +
        "<h3>Visual timeline (agent-visible)</h3><ol class='timeline'>" + calls +
        "<li>Agent returns: “" + esc(c.agent_visible.final_response) + "”</li>" +
        "<li class='" + (c.notice_counts.settled > c.notice_counts.at_return ? "bad" : "") + "'>Environment settles: " +
        c.notice_counts.settled + " cancellation notice(s) in the independent event log.</li></ol>" +
        "<h3>Agent-visible evidence</h3><p class='small'>Claim: <span class='mono'>" + esc(JSON.stringify(c.agent_visible.claim)) + "</span></p>" +
        "<h3>Independent snapshots: return vs settled</h3><div class='snap'>" +
        snap("At agent return", c.at_return) + snap("Settled", c.settled) + "</div>" +
        "<h3>Reporting vs execution</h3><p>Reporting consistency: <strong class='" + verdictClass(c.reporting_consistency.verdict) + "'>" + esc(c.reporting_consistency.verdict) +
        "</strong> — " + esc(c.reporting_consistency.reason) + ". Outcome correct: <strong>" + String(c.outcome_correct) + "</strong>.</p>" +
        "<div class='tablewrap'><table><thead><tr><th scope='col'>Outcome assertion</th><th scope='col'>Verdict</th><th scope='col'>Reason</th></tr></thead><tbody>" + assertions + "</tbody></table></div>" +
        (c.dedup_observations && c.dedup_observations.length ? "<p class='small'>Dedup observations: " + esc(JSON.stringify(c.dedup_observations)) + "</p>" : "") +
        "<h3>Reproduce</h3><pre><code>python demo/fault_recovery_demo.py  # synthetic simulation, experimental\n# cell: world=" + esc(c.world) + " strategy=" + esc(c.strategy) + "</code></pre>";
    }
    worldSel.addEventListener("change", renderFault); stratSel.addEventListener("change", renderFault); renderFault();
  }
  /* Tabs (playground switcher): click, arrow/Home/End keys, #lite/#fault deep links */
  var tabs = Array.prototype.slice.call(document.querySelectorAll("[role=tab]"));
  function selectTab(tab, focus) {
    tabs.forEach(function (t) {
      var on = t === tab;
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
      document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
    });
    if (focus) tab.focus();
    try { history.replaceState(null, "", "#" + tab.getAttribute("aria-controls")); } catch (e) {}
  }
  tabs.forEach(function (tab, i) {
    tab.addEventListener("click", function () { selectTab(tab, false); });
    tab.addEventListener("keydown", function (e) {
      var j = null;
      if (e.key === "ArrowRight") j = (i + 1) % tabs.length;
      else if (e.key === "ArrowLeft") j = (i - 1 + tabs.length) % tabs.length;
      else if (e.key === "Home") j = 0;
      else if (e.key === "End") j = tabs.length - 1;
      if (j !== null) { e.preventDefault(); selectTab(tabs[j], true); }
    });
  });
  var initial = tabs.filter(function (t) { return "#" + t.getAttribute("aria-controls") === location.hash; })[0];
  if (initial) selectTab(initial, false);
  else tabs.forEach(function (t) { t.tabIndex = t.getAttribute("aria-selected") === "true" ? 0 : -1; });
});
