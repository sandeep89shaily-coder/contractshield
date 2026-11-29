"""Bounded DeepSeek completion policy for the restricted web preview."""
def complete_review(client, model, system, user, max_tokens=8000, before_request=None):
    # DeepSeek thinking is enabled by default and uses output tokens.
    # Retain reasoning, but explicitly bound effort and give drafting room.
    for budget in (max(16000, max_tokens), max(32000, max_tokens)):
        if before_request is not None:
            before_request()
        response = client.messages.create(
            model=model, system=system, max_tokens=budget,
            thinking={"type": "enabled"}, output_config={"effort": "low"},
            messages=[{"role": "user", "content": user}])
        reason = getattr(response, "stop_reason", None)
        if reason == "max_tokens":
            continue
        if reason == "refusal":
            raise ValueError("Model declined the request.")
        if reason != "end_turn":
            raise ValueError("Unexpected model completion status.")
        text = "".join(getattr(block, "text", "") or "" for block in response.content
                       if getattr(block, "type", None) == "text")
        if not text.strip():
            raise ValueError("Model returned no final answer.")
        return text
    raise ValueError("Model exceeded the output budget after retry.")
