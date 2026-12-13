"""ClaudeWriter request shape and fail-closed handling (contracts/llm-answer.md)."""

from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from app.modules.assistant.llm import (
    SYSTEM_PROMPT,
    ClaudeWriter,
    RawAnswer,
    WriterError,
    WriterRequest,
    build_prompt,
)
from app.modules.kb.documents import Passage

P = Passage(
    passage_id="A-101-contract#p2-s4",
    collection="case",
    case_id="A-101",
    doc_id="A-101-contract",
    doc_name="הסכם העסקה",
    text="תקופת ההודעה המוקדמת היא 30 ימים.",
    section="4",
    page=2,
    doc_type="contract",
    version="1.0",
    signature_status="signed",
    standing="superseded",
    superseded_by="A-101-addendum#p1-s2",
)
REQUEST = WriterRequest(
    "case", "A-101", "מה תקופת ההודעה?", [P], {"status": "none", "display": "x"}
)
GOOD = RawAnswer(parts=[], not_found=["לא נמצא"])


class FakeMessages:
    def __init__(self, response=None, error=None):
        self.response, self.error, self.calls = response, error, []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.response


def _writer(response=None, error=None):
    messages = FakeMessages(response, error)
    client = SimpleNamespace(beta=SimpleNamespace(messages=messages))
    return ClaudeWriter("key", "claude-opus-5-5", client=client), messages


def _response(stop_reason="end_turn", parsed=GOOD, model="claude-opus-5-5"):
    return SimpleNamespace(stop_reason=stop_reason, parsed_output=parsed, model=model)


def test_request_has_no_tools_and_uses_the_schema():
    writer, messages = _writer(_response())
    assert writer.write(REQUEST) == GOOD
    call = messages.calls[0]
    assert "tools" not in call and "tool_choice" not in call
    assert call["output_format"] is RawAnswer
    assert call["model"] == "claude-opus-5-5"
    assert call["system"] == SYSTEM_PROMPT


def test_prompt_carries_metadata_standing_and_meeting():
    _, user = build_prompt(REQUEST)
    assert "[A-101-contract#p2-s4]" in user
    assert "standing: superseded (superseded_by: A-101-addendum#p1-s2)" in user
    assert "page: 2" in user and "section: 4" in user and "signature: signed" in user
    assert "[MEETING] get_next_meeting result: status: none" in user
    assert "<question>\nמה תקופת ההודעה?\n</question>" in user


@pytest.mark.parametrize("stop", ["refusal", "max_tokens"])
def test_bad_stop_reason_fails_closed(stop):
    writer, _ = _writer(_response(stop_reason=stop))
    with pytest.raises(WriterError):
        writer.write(REQUEST)


def test_missing_parsed_output_fails_closed():
    writer, _ = _writer(_response(parsed=None))
    with pytest.raises(WriterError):
        writer.write(REQUEST)


def test_api_errors_fail_closed():
    req = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    writer, _ = _writer(error=anthropic.APIConnectionError(request=req))
    with pytest.raises(WriterError):
        writer.write(REQUEST)
