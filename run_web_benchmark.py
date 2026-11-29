"""Run synthetic benchmark locally. No secrets or results are committed."""
import argparse
import json
import time
from pathlib import Path
from collections import Counter
from web_review import review

def safe_error_reason(exc):
    allowed = {"Invalid model output; no completed review generated.",
               "Invalid questions in model output.", "Invalid clause recommendation.",
               "Incomplete clause recommendation.", "Model quoted text not present in the contract.",
               "Invalid risk or priority.", "Duplicate clause recommendation.",
               "Model declined the request.", "Unexpected model completion status.",
               "Model returned no final answer.", "Model exceeded the output budget after retry.",
               "Potential personal information detected. Use an anonymized synthetic sample.",
               "Unsupported contract type."}
    if isinstance(exc, json.JSONDecodeError):
        return "Malformed model JSON"
    if type(exc) is ValueError and str(exc) in allowed:
        return str(exc)
    return "Unclassified failure; raw exception suppressed"

def evaluate(case, caller):
    start = time.monotonic()
    try:
        result = review(case["text"], case["province"], case["role"], caller,
                        contract_type=case["contract_type"])
        target = case["review_target"]
        matches = [i for i in result["issues"] if i["quote"] and
                   (i["quote"] in target or target in i["quote"])]
        return {"id": case["id"], "status": "completed",
                "target_quote_matched": bool(matches),
                "risk_indicator": result["risk_indicator"],
                "second_pass_status": result["second_pass"]["status"],
                "elapsed_seconds": round(time.monotonic()-start, 3),
                "review": result}
    except Exception as exc:
        return {"id": case["id"], "status": "failed",
                "error_type": type(exc).__name__,
                "error_reason": safe_error_reason(exc),
                "elapsed_seconds": round(time.monotonic()-start, 3)}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Explicitly allow paid API calls")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.live or not 1 <= args.limit <= 100:
        parser.error("Use --live and limit between 1 and 100.")
    if args.output.exists():
        parser.error("Output already exists; choose a new local path.")
    from ai_provider import build_client, PROVIDER_DEEPSEEK, DEEPSEEK_MODELS
    from web_model import complete_review
    cases = json.loads((Path(__file__).parent / "tests/fixtures/web_contract_benchmark.json").read_text())
    # Round-robin categories for a small representative first run.
    groups = {}
    for case in cases:
        groups.setdefault(case["contract_type"], []).append(case)
    selected = []
    while len(selected) < args.limit:
        for group in groups.values():
            if group and len(selected) < args.limit:
                selected.append(group.pop(0))
    client = build_client(PROVIDER_DEEPSEEK)
    model = DEEPSEEK_MODELS["DeepSeek Flash"][PROVIDER_DEEPSEEK]
    def caller(system, user, max_tokens):
        return complete_review(client, model, system, user, max_tokens)
    with args.output.open("x", encoding="utf-8") as out:
        for case in selected:
            result = evaluate(case, caller)
            out.write(json.dumps(result, ensure_ascii=False) + "\n")
            out.flush()
            print(case["id"], result["status"], flush=True)
    records = [json.loads(line) for line in args.output.read_text(encoding="utf-8").splitlines()]
    print(dict(Counter(r["status"] for r in records)))
    print("Target evidence matches:", sum(r.get("target_quote_matched", False) for r in records))
    print("Evidence matching is not a legal accuracy score; manual review is required.")

if __name__ == "__main__":
    main()
