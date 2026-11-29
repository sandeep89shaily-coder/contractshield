# ══════════════════════════════════════════════════════════════
# DATA RESIDENCY
#
# "Your client's contract never leaves Canada" is the strongest
# single claim this product can make to an Ontario lawyer. It
# answers the confidentiality question, the Law Society question
# and the retainer question in one line.
#
# Which is exactly why it must never be asserted on faith.
#
# WHAT DECIDES IT
#
# Not the region you connect to. A request can enter AWS at
# ca-central-1 and still be inferred in Virginia, because the model
# identifier carries a cross-region inference profile:
#
#   us.anthropic.claude-sonnet-4-6      -> routed to US regions
#   ca.anthropic.claude-sonnet-4-6      -> routed within Canada
#   global.anthropic.claude-sonnet-5    -> routed anywhere
#   anthropic.claude-sonnet-4-5-...     -> in-region on demand
#
# The prefix is the whole answer, and it is invisible unless you
# look for it. A product that connects to ca-central-1 and calls a
# "us." profile is transmitting to the United States while its
# settings page says Canada.
#
# HOW THIS MODULE BEHAVES
#
# It asks the account what it actually has, rather than shipping a
# hard-coded assumption that was true on the day it was written.
# Profile availability changes: on 9 August 2026 no Canada-locked
# Anthropic profile existed for current Claude models, and AWS has
# since listed CA cross-region inference for ca-central-1. A
# hard-coded answer is wrong in one direction or the other within
# months.
#
# When it cannot determine residency, it says so. It never
# defaults to the reassuring answer.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import logging
import re

_log = logging.getLogger("contractshield.residency")

CANADA_REGION = "ca-central-1"

# What the answer can be. Deliberately three values, not two: "we
# do not know" is a real state and must not collapse into "no".
RESIDENCY_CANADA = "canada"
RESIDENCY_CROSS_BORDER = "cross_border"
RESIDENCY_UNKNOWN = "unknown"

# Prefix -> where inference runs.
_PREFIX_ROUTING = {
    "ca.": RESIDENCY_CANADA,
    "us.": RESIDENCY_CROSS_BORDER,
    "eu.": RESIDENCY_CROSS_BORDER,
    "apac.": RESIDENCY_CROSS_BORDER,
    "jp.": RESIDENCY_CROSS_BORDER,
    "au.": RESIDENCY_CROSS_BORDER,
    "global.": RESIDENCY_CROSS_BORDER,
}


def classify_model_id(model_id: str, region: str = CANADA_REGION) -> dict:
    """Where will a call on this model identifier be inferred?

    Pure function, no network. The prefix decides it.
    """
    model_id = (model_id or "").strip()
    if not model_id:
        return {"residency": RESIDENCY_UNKNOWN, "reason": "No model selected."}

    if model_id.lower().startswith("deepseek"):
        return {"residency": RESIDENCY_UNKNOWN, "reason": "DeepSeek hosted API processing location is not verified."}

    for prefix, routing in _PREFIX_ROUTING.items():
        if model_id.startswith(prefix):
            geo = prefix.rstrip(".").upper()
            if routing == RESIDENCY_CANADA:
                return {
                    "residency": RESIDENCY_CANADA,
                    "reason": (f"Inference profile '{model_id}' is Canada "
                               f"geo-scoped. Requests are routed within "
                               f"Canadian AWS regions."),
                }
            return {
                "residency": RESIDENCY_CROSS_BORDER,
                "reason": (f"Inference profile '{model_id}' is {geo} "
                           f"geo-scoped. The request enters AWS at {region} "
                           f"but inference runs outside Canada."),
            }

    # No prefix at all: an on-demand model, inferred in the region
    # it is called in. That is Canadian only if the region is.
    if region == CANADA_REGION:
        return {
            "residency": RESIDENCY_CANADA,
            "reason": (f"'{model_id}' is an in-region on-demand model called "
                       f"in {region}. Inference runs in that region."),
        }
    return {
        "residency": RESIDENCY_CROSS_BORDER,
        "reason": (f"'{model_id}' is an in-region on-demand model called in "
                   f"{region}, which is outside Canada."),
    }


# ══════════════════════════════════════════════════════════════
# Asking the account what it has
# ══════════════════════════════════════════════════════════════
def discover_profiles(aws_access_key_id: str = "",
                      aws_secret_access_key: str = "",
                      region: str = CANADA_REGION) -> dict:
    """List the Anthropic inference profiles this account can use.

    Returns {"ok", "canada": [...], "cross_border": [...], "error"}.
    Never raises: a firm without the listing permission still gets a
    working product, it simply cannot be told what is available.
    """
    out = {"ok": False, "canada": [], "cross_border": [], "error": ""}
    try:
        import boto3
    except ImportError:
        out["error"] = ("The AWS libraries are not installed, so the "
                        "available inference profiles cannot be listed.")
        return out

    try:
        kwargs = {"region_name": region}
        if aws_access_key_id and aws_secret_access_key:
            kwargs["aws_access_key_id"] = aws_access_key_id
            kwargs["aws_secret_access_key"] = aws_secret_access_key
        client = boto3.client("bedrock", **kwargs)

        profiles = []
        token = None
        while True:
            page = (client.list_inference_profiles(nextToken=token)
                    if token else client.list_inference_profiles())
            profiles.extend(page.get("inferenceProfileSummaries", []))
            token = page.get("nextToken")
            if not token:
                break
    except Exception as e:
        out["error"] = str(e)
        _log.info("Could not list inference profiles: %s", e)
        return out

    out["ok"] = True
    for p in profiles:
        pid = p.get("inferenceProfileId", "")
        if "anthropic" not in pid.lower():
            continue
        if classify_model_id(pid, region)["residency"] == RESIDENCY_CANADA:
            out["canada"].append(pid)
        else:
            out["cross_border"].append(pid)
    return out


def canadian_equivalent(model_id: str, available: list) -> str:
    """The Canada-routed profile for this model, if the account has one.

    Matching is on the model family rather than the exact string,
    because the version suffixes differ between geos and an exact
    match would find nothing.
    """
    if not model_id or not available:
        return ""
    stem = re.sub(r"^[a-z]+\.", "", model_id)
    stem = re.sub(r"-\d{8}-v\d+:\d+$", "", stem)
    for candidate in available:
        if re.sub(r"-\d{8}-v\d+:\d+$", "",
                  re.sub(r"^ca\.", "", candidate)) == stem:
            return candidate
    # Same family, different version, is still the right answer.
    family = "-".join(stem.split("-")[:3])
    for candidate in available:
        if family and family in candidate:
            return candidate
    return ""


# ══════════════════════════════════════════════════════════════
# What the user is told
# ══════════════════════════════════════════════════════════════
def disclosure(model_id: str, region: str = CANADA_REGION,
               redaction_on: bool = False) -> str:
    """The sentence shown before a paid call, and in the retainer.

    Written to be readable to a client, because that is where it
    ends up.
    """
    verdict = classify_model_id(model_id, region)
    residency = verdict["residency"]

    if residency == RESIDENCY_CANADA:
        base = ("Contract text is processed on AWS infrastructure in Canada "
                "(" + region + "). It does not leave the country.")
    elif residency == RESIDENCY_CROSS_BORDER:
        base = ("Contract text is transmitted outside Canada for processing. "
                "The request enters AWS in Canada, but inference runs in "
                "another region. This is cross-border processing and should "
                "be disclosed to your client.")
    else:
        base = ("Where this contract text is processed could not be "
                "determined. Treat it as cross-border and disclose "
                "accordingly until it is confirmed.")

    privacy = (" Personal information is removed before the text is sent."
               if redaction_on else
               " Personal information is NOT being removed before the text is "
               "sent. Turn on redaction, or review what the document contains "
               "first.")
    return base + privacy


def badge(model_id: str, region: str = CANADA_REGION) -> dict:
    """Short form for the interface."""
    verdict = classify_model_id(model_id, region)
    labels = {
        RESIDENCY_CANADA: ("Processed in Canada", "ok"),
        RESIDENCY_CROSS_BORDER: ("Processed outside Canada", "warn"),
        RESIDENCY_UNKNOWN: ("Processing location unconfirmed", "warn"),
    }
    text, tone = labels[verdict["residency"]]
    return {"text": text, "tone": tone, "detail": verdict["reason"],
            "residency": verdict["residency"]}
