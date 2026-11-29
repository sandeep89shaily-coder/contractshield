# ══════════════════════════════════════════════════════════════
# PILOT CREDENTIALS
#
# A pilot tester should press Full AI review and have it work. Not
# open an AWS account, request model access, create an IAM user and
# paste two keys into a settings page. Every step between the
# installer and the first result is a place a pilot dies, and the
# thing being tested is whether they prefer the product — not
# whether they can configure it.
#
# So credentials can be built into the installer.
#
# WHAT THIS COSTS YOU, PLAINLY
#
# A key inside a PyInstaller executable is not encrypted. Anyone
# with the installer can extract it. That is not a flaw in the
# packaging; it is what packaging is. The mitigations are therefore
# not secrecy but blast radius:
#
#   • a SEPARATE IAM user, Bedrock invoke only, nothing else
#   • a hard local spend cap, enforced here, per installation
#   • a key you delete the day the pilot ends
#
# The cap is the important one. An AWS budget alert tells you after
# the money is gone. This refuses the call.
#
# WHAT IT DELIBERATELY DOES NOT DO
#
# It never overrides a tester's own credentials. If they configure
# a provider, theirs wins — the bundled key is a floor, not a
# ceiling, and a tester who decides to buy should be spending their
# own money from that moment.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime

_log = logging.getLogger("contractshield.pilot")

# The default cap per installation. A review costs roughly eight
# cents, so this is a few hundred reviews: far more than a pilot
# needs, and far less than an accident costs.
DEFAULT_CAP_USD = 25.00

# Where the bundled file lives inside a frozen build.
_BUNDLE_NAME = "pilot_credentials.json"


def _bundle_dir() -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        for candidate in (base, os.path.join(base, "app")):
            if os.path.exists(os.path.join(candidate, _BUNDLE_NAME)):
                return candidate
        return base
    return os.path.dirname(os.path.abspath(__file__))


def _state_path() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.local/share")
    d = os.path.join(base, "ContractShield")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "pilot_spend.json")


# ══════════════════════════════════════════════════════════════
# The bundled key
# ══════════════════════════════════════════════════════════════
def load() -> dict:
    """The pilot credentials, if this build has any.

    Returns {} for an ordinary build. Never raises: a malformed or
    missing file means no pilot key, not a broken product.
    """
    path = os.path.join(_bundle_dir(), _BUNDLE_NAME)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as e:
        _log.warning("Pilot credentials unreadable: %s", e)
        return {}

    if not data.get("aws_access_key_id") or not data.get("aws_secret_access_key"):
        return {}

    data.setdefault("region", "us-east-1")
    data.setdefault("cap_usd", DEFAULT_CAP_USD)
    data.setdefault("label", "Pilot")
    return data


def is_pilot_build() -> bool:
    return bool(load())


# ══════════════════════════════════════════════════════════════
# The cap
# ══════════════════════════════════════════════════════════════
def spent() -> float:
    try:
        with open(_state_path(), encoding="utf-8") as fh:
            return float(json.load(fh).get("total_usd", 0.0))
    except Exception:
        return 0.0


def record(amount_usd: float):
    """Add to the running total. Called after every paid call."""
    if not amount_usd or amount_usd <= 0:
        return
    try:
        total = spent() + float(amount_usd)
        with open(_state_path(), "w", encoding="utf-8") as fh:
            json.dump({"total_usd": round(total, 4),
                       "updated": datetime.now().isoformat(timespec="seconds")},
                      fh)
    except Exception as e:
        _log.warning("Could not record pilot spend: %s", e)


def remaining() -> float:
    creds = load()
    if not creds:
        return 0.0
    return max(0.0, float(creds.get("cap_usd", DEFAULT_CAP_USD)) - spent())


def within_cap() -> bool:
    return remaining() > 0.0


def status() -> dict:
    """What the UI shows about the pilot allowance."""
    creds = load()
    if not creds:
        return {"pilot": False}
    cap = float(creds.get("cap_usd", DEFAULT_CAP_USD))
    used = spent()
    return {
        "pilot": True,
        "label": creds.get("label", "Pilot"),
        "cap_usd": cap,
        "spent_usd": round(used, 2),
        "remaining_usd": round(max(0.0, cap - used), 2),
        "exhausted": used >= cap,
    }


def exhausted_message() -> str:
    return (
        "The AI review allowance for this evaluation copy has been used up. "
        "The statutory review still works and always will — it runs on this "
        "computer and costs nothing.\n\n"
        "To carry on with AI review, add your own provider in Settings. From "
        "that point the calls are on your own account, which is where they "
        "should be if you are relying on them."
    )


# ══════════════════════════════════════════════════════════════
# Choosing which credentials to use
# ══════════════════════════════════════════════════════════════
def credentials_for_use(user_configured: dict = None) -> dict:
    """A tester's own credentials beat the bundled key, always.

    The bundled key is a floor, not a ceiling. Someone who has
    decided to buy should be spending their own money from that
    moment, and a product that quietly keeps using the vendor's key
    after they configured their own would be taking a decision away
    from them.
    """
    if user_configured and user_configured.get("aws_access_key_id"):
        return dict(user_configured, source="user")
    if user_configured and user_configured.get("api_key"):
        return dict(user_configured, source="user")

    creds = load()
    if not creds:
        return {}
    if not within_cap():
        return {"source": "pilot", "exhausted": True}
    return {
        "aws_access_key_id": creds["aws_access_key_id"],
        "aws_secret_access_key": creds["aws_secret_access_key"],
        "region": creds.get("region", "us-east-1"),
        "source": "pilot",
        "exhausted": False,
    }
