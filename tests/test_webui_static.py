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
    assert ".candidate-toolbar{display:grid;grid-template-columns:minmax(0,1fr) auto" in html
    assert ".candidate-toolbar select{min-width:0" in html
    assert ".resume-btn{white-space:nowrap" in html


def test_send_resume_keeps_candidate_id_signal():
    html = _html()

    assert 'ws.send(JSON.stringify({type:"send_resume",cid:selCid}))' in html


def test_trace_panel_has_turn_cards_and_work_log_regions():
    html = _html()

    assert 'id="turnCards"' in html
    assert 'id="workLog"' in html
    assert 'class="trace-split"' in html
    assert 'class="work-log"' in html


def test_webui_handles_agent_log_events():
    html = _html()

    assert 'case"agent_log"' in html
    assert "function addWorkLog" in html
    assert "renderWorkLogEntry" in html
    assert "_appendWorkLogEntries(ev.work_log||[])" not in html


def test_webui_does_not_replay_send_message_tool_calls_as_chat():
    html = _html()

    assert 'case"platform_message"' in html
    assert 'case"turn_done"' in html
    assert "sentMsgs.forEach(t=>addChat" not in html


def test_webui_uses_per_candidate_turn_state_for_badges_and_session():
    html = _html()

    assert "lastTurnByCid" in html
    assert "_lastTurnResult" not in html
    assert "lastTurnByCid[c.id]" in html
    assert "s.stage||'?'" in html
    assert "s.current_stage" not in html
    assert "async function refreshSession(cid=selCid)" in html


def test_webui_loads_uncached_candidate_session_safely():
    html = _html()

    assert 'fetch(`/api/candidates/${cid}/session`)' in html
    assert "if(cid!==selCid)return" in html
    assert "Agent Work Log" in html


def test_candidate_select_change_uses_pick_candidate_for_isolation():
    html = _html()

    assert '$cs.addEventListener("change",e=>pickCandidate(e.target.value))' in html


def test_test_bank_shows_current_bound_jd_at_top():
    html = _html()

    assert 'id="jdFocus"' in html
    assert 'id="jdFocusBody"' in html
    assert "async function refreshBoundJd" in html
    assert 'fetch(`/api/jds/${jdId}`)' in html
    assert "refreshBoundJd(cid)" in html


def test_webui_exposes_persistent_session_state_and_reset_action():
    html = _html()

    assert 'id="resetSessionBtn"' in html
    assert "async function resetSession" in html
    assert 'fetch(`/api/candidates/${selCid}/session/reset`,{method:"POST"})' in html
    assert "persistent_session" in html
    assert "p.current_stage" in html
    assert "delete lastTurnByCid[selCid]" in html


def test_webui_contains_no_known_mojibake_fallback_text():
    html = _html()

    for marker in ("閫夋嫨", "鍊欓", "杈撳叆", "娑堟伅"):
        assert marker not in html
