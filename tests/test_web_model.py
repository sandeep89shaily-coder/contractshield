from types import SimpleNamespace
import pathlib
import sys
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from web_model import complete_review

def client_for(*reasons):
    calls = []
    queue = iter(reasons)
    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(stop_reason=next(queue), content=[
            SimpleNamespace(type="thinking", thinking="internal"),
            SimpleNamespace(type="text", text='{"summary":"complete"}')])
    return SimpleNamespace(messages=SimpleNamespace(create=create)), calls

def test_complete():
    client, calls = client_for("end_turn")
    assert complete_review(client, "deepseek-flash", "system", "sample") == '{"summary":"complete"}'
    assert calls[0]["max_tokens"] == 16000

def test_truncation_retry():
    client, calls = client_for("max_tokens", "end_turn")
    assert complete_review(client, "deepseek-flash", "system", "sample")
    assert [c["max_tokens"] for c in calls] == [16000, 32000]

def test_retry_is_bounded():
    client, calls = client_for("max_tokens", "max_tokens")
    with pytest.raises(ValueError, match="output budget"):
        complete_review(client, "deepseek-flash", "system", "sample")
    assert len(calls) == 2

@pytest.mark.parametrize("reason", ["refusal", None, "tool_use"])
def test_unexpected_stop_is_rejected(reason):
    client, calls = client_for(reason)
    with pytest.raises(ValueError):
        complete_review(client, "deepseek-flash", "system", "sample")
    assert len(calls) == 1
