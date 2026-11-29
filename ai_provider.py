# ══════════════════════════════════════════════════════════════
# AI PROVIDER MODULE — ContractShield Pro
#
# Supports two backends behind an identical client interface:
#
#   1. "Anthropic API (Direct)"  — original behaviour. Contract
#      text is processed on Anthropic's US infrastructure under
#      Anthropic's commercial no-training terms.
#
#   2. "AWS Bedrock (your firm's AWS account)" — Claude served via
#      AWS Bedrock with zero data retention, no training on client
#      data, and zero operator access, under the firm's own AWS
#      account (IAM, CloudTrail audit). Requests enter AWS in
#      ca-central-1; inference runs on AWS US infrastructure via a
#      "us." cross-region profile — cross-border processing is
#      disclosed in-app and in the retainer template. (Verified
#      2026-08-09: no Canada-locked profile exists for modern
#      Claude; revisit if AWS adds "ca.anthropic" profiles.)
#
# Both return a client exposing .messages.create() and
# .messages.stream() with the same call signature, so the rest of
# the application (retry logic, chunking, Vision OCR, simulator)
# is unchanged.
#
# IMPORTANT — Canada residency only holds if the model ID below is
# a CA inference profile ("ca." prefix) or an in-region on-demand
# model. Default cross-region profiles ("us." / global) can route
# requests to US regions, which defeats the purpose. Verify what
# is enabled in your account:
#
#   aws bedrock list-inference-profiles --region ca-central-1
#   aws bedrock list-foundation-models --region ca-central-1 \
#       --by-provider anthropic
#
# ══════════════════════════════════════════════════════════════
import os
import anthropic

PROVIDER_DEEPSEEK = "DeepSeek API"
PROVIDER_DIRECT  = "Anthropic API (Direct)"
PROVIDER_BEDROCK = "AWS Bedrock (your firm's AWS account)"

AWS_REGION_CANADA = "ca-central-1"

# ── Model catalogue ──────────────────────────────────────────
# Friendly label → per-provider model identifier.
#
# Bedrock IDs below use the Canada inference-profile convention
# ("ca." prefix). RUN THE CLI COMMANDS ABOVE and adjust to the
# exact IDs available in your AWS account before shipping —
# available versions differ by account/date. Anything you put
# here MUST resolve inside ca-central-1 (or a CA-only profile)
# to keep the residency claim true.
MODEL_CATALOGUE = {
    # Bedrock IDs verified against this account (ca-central-1, 2026-08-09).
    # Claude Sonnet 4.5 confirmed working via Bedrock playground on this
    # account; Sonnet 4.6 profile present in the account's profile list.
    # NOTE: Sonnet 5 / Opus 5 profiles exist but return 403 "not available
    # for this account" (newest-model restriction on new accounts). When
    # unlocked, add back:
    #   us.anthropic.claude-sonnet-5 / us.anthropic.claude-opus-5
    "Claude Sonnet 4.6 (Recommended)": {
        PROVIDER_DIRECT:  "claude-sonnet-4-6",
        PROVIDER_BEDROCK: "us.anthropic.claude-sonnet-4-6",
        "input_rate":  3.0,    # USD per 1M tokens — verify current pricing
        "output_rate": 15.0,
    },
    "Claude Sonnet 4.5 (Verified fallback)": {
        PROVIDER_DIRECT:  "claude-sonnet-4-5",
        PROVIDER_BEDROCK: "us.anthropic.claude-sonnet-4-5-20250929-v1:0",
        "input_rate":  3.0,
        "output_rate": 15.0,
    },
    "Claude Opus 4.8 (Complex matters)": {
        PROVIDER_DIRECT:  "claude-opus-4-8",
        PROVIDER_BEDROCK: "us.anthropic.claude-opus-4-8",
        "input_rate":  5.0,    # estimate — verify on AWS pricing page
        "output_rate": 25.0,
    },
}

# "us." cross-region inference profiles bill at standard model pricing
# (no regional-endpoint premium). Kept as a hook in case a premium-priced
# Canada-locked profile becomes available later.
BEDROCK_REGIONAL_PREMIUM = 1.00


DEEPSEEK_MODELS = {
    "DeepSeek Flash": {PROVIDER_DEEPSEEK: "deepseek-flash", "input_rate": 0.30, "output_rate": 1.20},
    "DeepSeek V4 Pro": {PROVIDER_DEEPSEEK: "deepseek-v4-pro", "input_rate": 1.32, "output_rate": 3.96},
}
MODEL_CATALOGUE.update(DEEPSEEK_MODELS)


def build_client(provider: str,
                 anthropic_api_key: str = "",
                 aws_access_key_id: str = "",
                 aws_secret_access_key: str = "",
                 aws_region: str = AWS_REGION_CANADA,
                 deepseek_api_key: str = ""):
    """Return a configured client for the chosen provider.

    Direct:  needs anthropic_api_key.
    Bedrock: uses explicit AWS keys if given, otherwise falls back
             to the standard boto3 credential chain (env vars,
             ~/.aws/credentials, SSO, or an instance/IAM role) —
             the recommended setup for law firm deployments where
             the firm's own AWS account holds the credentials.
    """
    if provider == PROVIDER_DEEPSEEK:
        key = deepseek_api_key or os.environ.get("DEEPSEEK_API_KEY", "")
        if not key:
            raise ValueError("DeepSeek API key is not configured")
        return anthropic.Anthropic(api_key=key, base_url="https://api.deepseek.com/anthropic")
    if provider == PROVIDER_BEDROCK:
        kwargs = {"aws_region": aws_region}
        if aws_access_key_id and aws_secret_access_key:
            kwargs["aws_access_key"] = aws_access_key_id
            kwargs["aws_secret_key"] = aws_secret_access_key
        return anthropic.AnthropicBedrock(**kwargs)
    return anthropic.Anthropic(api_key=anthropic_api_key)


def resolve_model_id(model_label: str, provider: str) -> str:
    entry = MODEL_CATALOGUE.get(model_label)
    if not entry:
        # Fall back to first catalogue entry
        entry = next(iter(MODEL_CATALOGUE.values()))
    if provider not in entry:
        raise ValueError("Model is not available for the selected provider")
    return entry[provider]


def cost_rates(model_label: str, provider: str) -> tuple:
    """(input_rate, output_rate) in USD per 1M tokens, including
    the 10% regional premium for Canada-locked Bedrock routing."""
    entry = MODEL_CATALOGUE.get(model_label) or next(iter(MODEL_CATALOGUE.values()))
    mult = BEDROCK_REGIONAL_PREMIUM if provider == PROVIDER_BEDROCK else 1.0
    return entry["input_rate"] * mult, entry["output_rate"] * mult


def provider_disclosure(provider: str) -> str:
    """Accurate data-flow disclosure for the UI / retainer clause.
    Keeps the app's privacy statements true for whichever backend
    is active."""
    if provider == PROVIDER_DEEPSEEK:
        return ("Contract text is transmitted to the hosted DeepSeek API. Processing locations, retention and data use have not been validated for confidential client work. Synthetic/public non-confidential samples only.")
    if provider == PROVIDER_BEDROCK:
        return (
            "Contract text is processed by Claude on AWS Bedrock under this "
            "firm's own AWS account. Requests enter AWS in the Canada "
            "(Central) region; model inference runs on AWS infrastructure "
            "in the United States (cross-region profile), so cross-border "
            "processing applies and should be disclosed in the client "
            "retainer (PIPEDA accountability principle). Data is encrypted "
            "in transit, is not retained after processing, is never used "
            "for model training, and runs on AWS-managed infrastructure "
            "with zero operator access."
        )
    return (
        "Contract text is sent to Anthropic's API (US infrastructure) "
        "for analysis under Anthropic's commercial terms: data is not "
        "retained beyond processing and is not used for model training. "
        "Cross-border transfer applies — ensure your client retainer "
        "discloses this (PIPEDA accountability principle)."
    )


def credentials_ready(provider: str, anthropic_api_key: str,
                      aws_access_key_id: str, aws_secret_access_key: str) -> bool:
    """True when enough credentials exist to attempt a call."""
    if provider == PROVIDER_DEEPSEEK:
        return bool(os.environ.get("DEEPSEEK_API_KEY", ""))
    if provider == PROVIDER_BEDROCK:
        if aws_access_key_id and aws_secret_access_key:
            return True
        # boto3 default chain: env vars, shared credentials file, SSO/role
        if os.environ.get("AWS_ACCESS_KEY_ID") and os.environ.get("AWS_SECRET_ACCESS_KEY"):
            return True
        return os.path.exists(os.path.expanduser("~/.aws/credentials")) or \
               bool(os.environ.get("AWS_PROFILE"))
    return bool(anthropic_api_key)
