# WebUI Chat And Agent Work Log Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix the WebUI chat footer so the resume button is always visible, and add a lower Trace work-log panel that shows the Agent's observable workflow, tool calls, tool results, and stage decisions in real time.

**Architecture:** Keep the lightweight Server as the platform relay. AgentClient emits `turn_start`, `agent_log`, `turn_done`, and `turn_error` over `/ws/agent`; Server forwards those to the candidate WebUI over `/ws/chat/{cid}` and persists them in `CandidateStore` trace. WebUI renders Trace as two vertical regions: upper turn cards, lower Agent Work Log. The work log exposes auditable decision/runtime events, not hidden model chain-of-thought.

**Tech Stack:** Python 3.11, FastAPI WebSocket, vanilla HTML/CSS/JS, pytest, Starlette TestClient.

---

## File Structure

- Modify `src/web/static/index.html`: chat footer layout, resume button visibility, Trace split panel, `agent_log` rendering, connection diagnostics.
- Modify `src/runtime/agent_loop.py`: produce observable `work_log` entries for tool-use loop lifecycle, tool calls, tool results, and finish outcomes.
- Modify `src/runtime/agent.py`: add stage/skill selection metadata to the result work log.
- Modify `src/agent_client/main.py`: emit `agent_log` events before and after Agent turns, include `work_log` in `turn_done`, include error logs in `turn_error`.
- Modify `src/web/server.py`: forward and persist `agent_log` events along with `turn_start`, `turn_done`, and `turn_error`.
- Modify `tests/test_ws_relay.py`: assert `agent_log` relay and `turn_done.work_log` payload.
- Create `tests/test_webui_static.py`: static WebUI regression tests for visible resume button layout, no external CSS blocking, Trace work-log DOM, and JS handlers.
- Modify `tests/test_agent_loop.py`: assert runtime `work_log` includes allowed tools, tool calls, result statuses, and finish entries.

---

### Task 1: Fix Chat Footer Resume Button Layout

**Files:**
- Modify: `src/web/static/index.html`
- Create: `tests/test_webui_static.py`

- [ ] **Step 1: Write static regression tests**

Create `tests/test_webui_static.py`:

```python
from pathlib import Path

WEBUI = Path(__file__).parent.parent / "src" / "web" / "static" / "index.html"


def _html() -> str:
    return WEBUI.read_text(encoding="utf-8")


def test_webui_has_no_external_css_that_can_block_init():
    html = _html()

    assert "cdn.jsdelivr" not in html
    assert "https://" not in html


def test_chat_footer_uses_non_overlapping_toolbar_layout():
    html = _html()

    assert 'class="candidate-toolbar"' in html
    assert 'class="resume-btn"' in html
    assert '.candidate-toolbar{display:grid;grid-template-columns:minmax(0,1fr) auto' in html
    assert '.candidate-toolbar select{min-width:0' in html
    assert '.resume-btn{white-space:nowrap' in html


def test_send_resume_keeps_candidate_id_signal():
    html = _html()

    assert 'ws.send(JSON.stringify({type:"send_resume",cid:selCid}))' in html
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
python -m pytest tests/test_webui_static.py -v
```

Expected: FAIL because `candidate-toolbar`, `resume-btn`, and the layout CSS are not present yet.

- [ ] **Step 3: Update footer CSS**

In `src/web/static/index.html`, add these CSS rules immediately after `.panel-ft`:

```css
.candidate-toolbar{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px;align-items:center;margin-bottom:6px;font-size:.7rem;color:var(--mu)}
.candidate-toolbar select{min-width:0;background:var(--bg);border:1px solid var(--bd);color:var(--tx);padding:4px 6px;border-radius:4px;font-size:.7rem;width:100%}
.resume-btn{padding:4px 10px;background:var(--gn);color:#0f172a;border:none;border-radius:4px;font-size:.65rem;font-weight:700;cursor:pointer;white-space:nowrap;min-width:max-content}
@media(max-width:900px){.candidate-toolbar{grid-template-columns:1fr}.resume-btn{width:100%}}
```

- [ ] **Step 4: Replace inline footer markup**

In `src/web/static/index.html`, replace the current footer toolbar block:

```html
<div style="margin-bottom:6px;display:flex;align-items:center;gap:6px;font-size:.7rem;color:var(--mu)">
  <span>扮演:</span>
  <select id="cs" style="flex:1;background:var(--bg);border:1px solid var(--bd);color:var(--tx);padding:4px 6px;border-radius:4px;font-size:.7rem"></select>
  <button onclick="sendResume()" style="padding:4px 10px;background:var(--gn);color:#0f172a;border:none;border-radius:4px;font-size:.65rem;font-weight:700;cursor:pointer;white-space:nowrap" title="从题库提取简历发送">发简历</button>
</div>
```

with:

```html
<div class="candidate-toolbar">
  <label for="cs" style="display:flex;align-items:center;gap:4px;min-width:0">
    <span style="flex:0 0 auto">扮演:</span>
    <select id="cs"></select>
  </label>
  <button class="resume-btn" onclick="sendResume()" title="向平台提交简历可用信号">发简历</button>
</div>
```

- [ ] **Step 5: Run static tests**

Run:

```bash
python -m pytest tests/test_webui_static.py -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/web/static/index.html tests/test_webui_static.py
git commit -m "fix: keep webui resume button visible"
```

---

### Task 2: Add Trace Work Log Panel In WebUI

**Files:**
- Modify: `src/web/static/index.html`
- Test: `tests/test_webui_static.py`

- [ ] **Step 1: Add failing static tests for Work Log DOM and handlers**

Append to `tests/test_webui_static.py`:

```python

def test_trace_panel_has_turn_cards_and_work_log_regions():
    html = _html()

    assert 'id="turnCards"' in html
    assert 'id="workLog"' in html
    assert 'class="trace-split"' in html
    assert 'class="work-log"' in html


def test_webui_handles_agent_log_events():
    html = _html()

    assert 'case"agent_log"' in html
    assert 'function addWorkLog' in html
    assert 'renderWorkLogEntry' in html
    assert '_appendWorkLogEntries(ev.work_log||[])' in html
```

- [ ] **Step 2: Run tests and verify failure**

Run:

```bash
python -m pytest tests/test_webui_static.py::test_trace_panel_has_turn_cards_and_work_log_regions tests/test_webui_static.py::test_webui_handles_agent_log_events -v
```

Expected: FAIL because Trace split DOM and `agent_log` handler do not exist.

- [ ] **Step 3: Add Trace split CSS**

In `src/web/static/index.html`, add these CSS rules after the Turn card styles:

```css
.trace-split{display:grid;grid-template-rows:minmax(180px,1fr) minmax(180px,42%);gap:8px;height:100%;padding:8px;box-sizing:border-box}
.trace-region{min-height:0;overflow-y:auto;border:1px solid var(--bd);border-radius:8px;background:#0f172a;padding:8px}
.trace-region-title{font-size:.68rem;font-weight:700;color:var(--mu);margin:0 0 6px;text-transform:uppercase;letter-spacing:.04em}
.work-log{font-family:'Cascadia Code','Consolas',monospace;font-size:.62rem;line-height:1.45}
.work-log-entry{border-left:3px solid var(--bd);padding:5px 7px;margin-bottom:5px;background:#111827;border-radius:4px}
.work-log-entry.tool_call{border-left-color:var(--cy)}
.work-log-entry.tool_result{border-left-color:var(--gn)}
.work-log-entry.error{border-left-color:var(--rd)}
.work-log-entry.finish{border-left-color:var(--pu)}
.work-log-entry .wl-meta{color:var(--mu);font-size:.58rem;margin-bottom:2px}
.work-log-entry pre{margin:4px 0 0;white-space:pre-wrap;word-break:break-word;color:#cbd5e1;font-size:.6rem}
```

- [ ] **Step 4: Replace Trace panel body**

In `src/web/static/index.html`, replace:

```html
<div class="panel-body" id="el"></div>
```

with:

```html
<div class="panel-body" id="el">
  <div class="trace-split">
    <div class="trace-region" id="turnCards">
      <div class="trace-region-title">Turn Cards</div>
    </div>
    <div class="trace-region work-log" id="workLog">
      <div class="trace-region-title">Agent Work Log</div>
    </div>
  </div>
</div>
```

- [ ] **Step 5: Update Trace JS append targets**

In `src/web/static/index.html`, replace these DOM append targets:

```javascript
document.getElementById("el").appendChild(bar);
document.getElementById("el").appendChild(d);
document.getElementById("el").scrollTop=document.getElementById("el").scrollHeight;
```

with:

```javascript
document.getElementById("turnCards").appendChild(bar);
document.getElementById("turnCards").appendChild(d);
document.getElementById("turnCards").scrollTop=document.getElementById("turnCards").scrollHeight;
```

Also replace in `_saveCurrentView()`:

```javascript
traceHtml:document.getElementById("el").innerHTML,
```

with:

```javascript
traceHtml:document.getElementById("turnCards").innerHTML,
workLogHtml:document.getElementById("workLog").innerHTML,
```

Replace in `_restoreView(cid)`:

```javascript
document.getElementById("el").innerHTML=c.traceHtml;
```

with:

```javascript
document.getElementById("turnCards").innerHTML=c.traceHtml;
document.getElementById("workLog").innerHTML=c.workLogHtml||'<div class="trace-region-title">Agent Work Log</div>';
```

Replace the empty-candidate branch:

```javascript
document.getElementById("el").innerHTML="";
```

with:

```javascript
document.getElementById("turnCards").innerHTML='<div class="trace-region-title">Turn Cards</div>';
document.getElementById("workLog").innerHTML='<div class="trace-region-title">Agent Work Log</div>';
```

- [ ] **Step 6: Add Work Log JS helpers**

In `src/web/static/index.html`, add these functions immediately before `function addTurnCard(ev)`:

```javascript
function _shortJson(value){
  try{return JSON.stringify(value,null,2).slice(0,1200)}catch(e){return String(value).slice(0,1200)}
}
function renderWorkLogEntry(entry){
  let kind=entry.kind||entry.type||"info";
  let label=entry.label||entry.message||kind;
  let ts=entry.ts||new Date().toISOString();
  let payload=entry.payload||entry.data||{};
  return `<div class="work-log-entry ${esc(kind)}">
    <div class="wl-meta">${esc(ts)} · ${esc(kind)}</div>
    <div>${esc(label)}</div>
    ${Object.keys(payload).length?`<pre>${esc(_shortJson(payload))}</pre>`:""}
  </div>`;
}
function addWorkLog(entry){
  let box=document.getElementById("workLog");
  box.insertAdjacentHTML("beforeend",renderWorkLogEntry(entry));
  box.scrollTop=box.scrollHeight;
}
function _appendWorkLogEntries(entries){
  (entries||[]).forEach(addWorkLog);
}
```

- [ ] **Step 7: Handle `agent_log` and `turn_done.work_log`**

In the `handle(ev)` switch in `src/web/static/index.html`, add after `case"platform_message"`:

```javascript
case"agent_log":
  addWorkLog(ev.entry||ev);
  break;
```

Inside `case"turn_done"`, immediately after `_lastTurnResult=ev;`, add:

```javascript
_appendWorkLogEntries(ev.work_log||[]);
```

Inside `case"turn_error"`, before `break;`, add:

```javascript
addWorkLog({kind:"error",label:"turn_error",payload:ev});
```

- [ ] **Step 8: Run static tests**

Run:

```bash
python -m pytest tests/test_webui_static.py -v
```

Expected: PASS.

- [ ] **Step 9: Commit**

```bash
git add src/web/static/index.html tests/test_webui_static.py
git commit -m "feat: add agent work log trace panel"
```

---

### Task 3: Emit Observable Agent Work Log From Runtime

**Files:**
- Modify: `src/runtime/agent_loop.py`
- Modify: `src/runtime/agent.py`
- Test: `tests/test_agent_loop.py`

- [ ] **Step 1: Add failing runtime work-log test**

Append to `tests/test_agent_loop.py`:

```python
@pytest.mark.asyncio
async def test_agent_loop_returns_observable_work_log_for_tool_call_and_finish():
    from runtime.agent_loop import run_skill
    from skills.loader import Skill
    from tools.base import ToolResult

    class Provider:
        def __init__(self):
            self.actions = [
                {"type": "tool_call", "name": "match_jd", "arguments": {"resume_id": "resume_01", "jd_id": "jd_01"}},
                {"type": "finish", "outcome": "pass", "reply": "匹配度较高"},
            ]

        async def tool_use(self, messages, tools):
            return self.actions.pop(0)

    class Registry:
        async def execute(self, name, **kwargs):
            return ToolResult.ok({"overall_score": 88}, summary="match_score=88")

    skill = Skill(name="screen", description="", allowed_tools=["match_jd"], body="screen")
    result = await run_skill(skill, {"candidate_info": {"candidate_id": "resume_01"}}, Provider(), Registry())

    assert result["work_log"][0]["kind"] == "loop_start"
    assert result["work_log"][1]["kind"] == "tool_call"
    assert result["work_log"][1]["payload"]["name"] == "match_jd"
    assert result["work_log"][2]["kind"] == "tool_result"
    assert result["work_log"][2]["payload"]["status"] == "ok"
    assert result["work_log"][-1]["kind"] == "finish"
    assert result["work_log"][-1]["payload"]["outcome"] == "pass"
```

- [ ] **Step 2: Run test and verify failure**

Run:

```bash
python -m pytest tests/test_agent_loop.py::test_agent_loop_returns_observable_work_log_for_tool_call_and_finish -v
```

Expected: FAIL with `KeyError: 'work_log'`.

- [ ] **Step 3: Add helper functions to `agent_loop.py`**

At the top of `src/runtime/agent_loop.py`, after `import json`, add:

```python
from datetime import datetime, timezone


def _log(kind: str, label: str, payload: dict | None = None) -> dict:
    return {
        "ts": datetime.now(timezone.utc).isoformat(),
        "kind": kind,
        "label": label,
        "payload": payload or {},
    }


def _preview(value, limit: int = 1200):
    text = json.dumps(value, ensure_ascii=False, default=str)
    if len(text) <= limit:
        return value
    return {"preview": text[:limit], "truncated": True}
```

- [ ] **Step 4: Add `work_log` lifecycle entries in `run_skill`**

In `src/runtime/agent_loop.py`, after `tool_calls: list[dict] = []`, add:

```python
    work_log: list[dict] = [
        _log("loop_start", "Start skill tool-use loop", {
            "skill": getattr(skill, "name", ""),
            "allowed_tools": sorted(allowed),
            "required_tools": required,
        })
    ]
```

Immediately after `action = await provider.tool_use(messages, list(allowed))`, add:

```python
        work_log.append(_log("model_action", f"Model emitted {atype or 'unknown'}", {
            "action_type": atype,
            "tool_name": action.get("name", ""),
            "outcome": action.get("outcome", ""),
        }))
```

Inside `if atype == "tool_call":`, immediately after `tool_calls.append(...)`, add:

```python
            work_log.append(_log("tool_call", f"Call tool {name}", {
                "name": name,
                "arguments": action.get("arguments", {}),
            }))
```

After setting `tool_calls[-1]["result_status"]`, add:

```python
            work_log.append(_log("tool_result", f"Tool {name} returned {tool_calls[-1]['result_status']}", {
                "name": name,
                "status": tool_calls[-1]["result_status"],
                "summary": tool_calls[-1]["result_summary"],
                "data": _preview(data),
            }))
```

Inside the required-tools missing branch, before `continue`, add:

```python
                    work_log.append(_log("guard", "Required tools missing", {"missing": missing, "outcome": outcome}))
```

Inside `if atype == "finish":`, immediately before `return`, add:

```python
            work_log.append(_log("finish", "Finish turn", {
                "outcome": outcome,
                "audience": action.get("audience", "candidate"),
                "reply_preview": (action.get("reply", "") or "")[:200],
            }))
```

Update the return dict to include:

```python
                    "work_log": work_log,
```

Update the max-iteration fallback return to include:

```python
            "work_log": work_log + [_log("finish", "Max iterations reached", {"outcome": "stay"})],
```

- [ ] **Step 5: Add Agent stage selection log**

In `src/runtime/agent.py`, after `skill = self.skills.for_stage(state.current_stage)`, add:

```python
        agent_work_log = [{
            "kind": "stage_select",
            "label": "Selected skill for current stage",
            "payload": {
                "stage": state.current_stage,
                "skill": skill.name,
                "event_type": event.type,
            },
        }]
```

After `result = await run_skill(...)`, add:

```python
        result["work_log"] = agent_work_log + result.get("work_log", [])
```

- [ ] **Step 6: Run runtime tests**

Run:

```bash
python -m pytest tests/test_agent_loop.py tests/test_events_human_gate.py tests/test_e2e_v3.py -v
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add src/runtime/agent_loop.py src/runtime/agent.py tests/test_agent_loop.py
git commit -m "feat: record observable agent work log"
```

---

### Task 4: Relay Agent Logs Through Server

**Files:**
- Modify: `src/agent_client/main.py`
- Modify: `src/web/server.py`
- Test: `tests/test_ws_relay.py`

- [ ] **Step 1: Add failing relay tests**

Append to `tests/test_ws_relay.py`:

```python
@pytest.mark.asyncio
async def test_agent_log_relayed_to_webui_and_saved_as_trace():
    from tools.datastore import get_store
    from web.server import app

    client = TestClient(app)
    event = {
        "type": "agent_log",
        "cid": "resume_08",
        "entry": {
            "kind": "tool_call",
            "label": "Call tool get_candidate_resume",
            "payload": {"name": "get_candidate_resume", "arguments": {"candidate_id": "resume_08"}},
        },
    }

    def webui_side():
        with client.websocket_connect("/ws/chat/resume_08") as webui_ws:
            data = webui_ws.receive_json()
            assert data["type"] == "agent_log"
            assert data["entry"]["kind"] == "tool_call"

    def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            agent_ws.send_json(event)
            time.sleep(0.2)

    webui_task = asyncio.create_task(_run_ws(webui_side))
    await asyncio.sleep(0.2)
    await _run_ws(agent_side)
    await webui_task

    assert get_store().get_agent_trace("resume_08")[-1]["type"] == "agent_log"
```

- [ ] **Step 2: Run test and verify failure**

Run:

```bash
python -m pytest tests/test_ws_relay.py::test_agent_log_relayed_to_webui_and_saved_as_trace -v
```

Expected: FAIL because Server does not forward `agent_log` yet.

- [ ] **Step 3: Emit `agent_log` events from AgentClient**

In `src/agent_client/main.py`, add this helper method inside `AgentClient` before `handle_event`:

```python
    async def emit_log(self, ws, cid: str, kind: str, label: str, payload: dict | None = None):
        await ws.send(json.dumps({
            "type": "agent_log",
            "cid": cid,
            "entry": {
                "kind": kind,
                "label": label,
                "payload": payload or {},
            },
        }, ensure_ascii=False))
```

In `handle_event`, immediately after `logger.info(...)`, add:

```python
        await self.emit_log(ws, cid, "event_received", "Received platform event", {
            "event_type": event_type,
            "payload": payload,
        })
```

Inside the handler, immediately before `new_state, result = await self.agent.turn(...)`, add:

```python
                await self.emit_log(ws, cid, "turn", "Agent turn started", {
                    "stage": state.current_stage,
                    "event_type": event_type,
                })
```

Immediately after `new_state, result = await self.agent.turn(...)`, add:

```python
                for entry in result.get("work_log", []):
                    await ws.send(json.dumps({"type": "agent_log", "cid": cid, "entry": entry}, ensure_ascii=False))
```

Inside the exception handler, before sending `turn_error`, add:

```python
                await self.emit_log(ws, cid, "error", "Agent turn failed", {"error": str(e)})
```

Ensure the existing `turn_result` dict includes:

```python
                    "work_log": result.get("work_log", []),
```

- [ ] **Step 4: Forward and persist `agent_log` in Server**

In `src/web/server.py`, inside `receive_events()` for `/ws/agent`, replace:

```python
            if event_type in ("turn_done", "turn_start", "turn_error"):
                await _send_to_webui(cid, raw)
```

with:

```python
            if event_type == "agent_log":
                get_store().append_agent_trace(cid, raw)
                await _send_to_webui(cid, raw)
            elif event_type in ("turn_done", "turn_start", "turn_error"):
                await _send_to_webui(cid, raw)
```

- [ ] **Step 5: Run relay tests**

Run:

```bash
python -m pytest tests/test_ws_relay.py::test_agent_log_relayed_to_webui_and_saved_as_trace tests/test_ws_relay.py::test_turn_done_relayed_to_webui_and_saved_as_trace -v
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add src/agent_client/main.py src/web/server.py tests/test_ws_relay.py
git commit -m "feat: relay agent work logs to webui"
```

---

### Task 5: Add End-To-End Work Log Regression

**Files:**
- Modify: `tests/test_ws_relay.py`
- Modify: `tests/test_web_v3.py`

- [ ] **Step 1: Add `turn_done.work_log` relay regression**

Append to `tests/test_ws_relay.py`:

```python
@pytest.mark.asyncio
async def test_turn_done_work_log_relayed_to_webui():
    from web.server import app

    client = TestClient(app)
    turn = {
        "type": "turn_done",
        "cid": "resume_09",
        "reply": "收到",
        "stage": "screen",
        "outcome": "stay",
        "scores": {},
        "pending": "",
        "tool_calls": [],
        "state_snapshot": {},
        "work_log": [
            {"kind": "stage_select", "label": "Selected skill", "payload": {"stage": "screen"}},
            {"kind": "finish", "label": "Finish turn", "payload": {"outcome": "stay"}},
        ],
    }

    def webui_side():
        with client.websocket_connect("/ws/chat/resume_09") as webui_ws:
            data = webui_ws.receive_json()
            assert data["type"] == "turn_done"
            assert data["work_log"][0]["kind"] == "stage_select"
            assert data["work_log"][-1]["kind"] == "finish"

    def agent_side():
        with client.websocket_connect("/ws/agent") as agent_ws:
            agent_ws.send_json(turn)
            time.sleep(0.2)

    webui_task = asyncio.create_task(_run_ws(webui_side))
    await asyncio.sleep(0.2)
    await _run_ws(agent_side)
    await webui_task
```

- [ ] **Step 2: Add REST disconnected status regression remains unchanged**

Append to `tests/test_web_v3.py`:

```python

def test_root_serves_local_static_html_without_external_stylesheet():
    c = _client()
    r = c.get("/")

    assert r.status_code == 200
    assert "cdn.jsdelivr" not in r.text
    assert "candidate-toolbar" in r.text
    assert "workLog" in r.text
```

- [ ] **Step 3: Run focused regression tests**

Run:

```bash
python -m pytest tests/test_webui_static.py tests/test_ws_relay.py tests/test_web_v3.py -v
```

Expected: PASS.

- [ ] **Step 4: Run full quick suite**

Run:

```bash
python -m pytest -m "not slow and not requires_api_key"
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add tests/test_webui_static.py tests/test_ws_relay.py tests/test_web_v3.py
git commit -m "test: cover webui trace work log flow"
```

---

## Self-Review

**Spec coverage:**
- Resume button obstruction is covered by Task 1 layout CSS and static regression tests.
- Trace lower-half Agent work log is covered by Task 2 DOM/JS and Task 4 relay.
- Tool calls and tool results are covered by Task 3 runtime `work_log` and Task 5 relay regression.
- Observable thinking/process is covered as auditable runtime events: stage selection, allowed tools, model action type, tool calls, tool results, guard checks, finish outcome, and errors.
- Hidden chain-of-thought is not exposed; the UI displays operational decision logs and tool-use evidence.

**Placeholder scan:**
- No `TBD`, `TODO`, vague error handling, or unspecified tests remain.
- Every code-changing step includes exact code snippets.

**Type consistency:**
- Event names are consistent: `agent_log`, `turn_start`, `turn_done`, `turn_error`.
- Work log entry shape is consistent: `{ts, kind, label, payload}`.
- WebUI reads `ev.entry` for streaming logs and `ev.work_log` for final turn logs.
