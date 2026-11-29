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
# The cost, stated plainly: a key inside a PyInstaller executable is
# not encrypted, and anyone with the installer can extract it. The
# mitigations are therefore not secrecy but blast radius — a scoped
# IAM user, a hard local cap, and a key deleted when the pilot ends.
#
# The cap is the one that matters. An AWS budget alert tells you
# after the money is gone. This refuses the call.
# ══════════════════════════════════════════════════════════════
import json
import os
import pathlib
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pilot_credentials as pc                                # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _with_key(tmp_path, monkeypatch, cap=25.0, spent=0.0):
    key = tmp_path / "pilot_credentials.json"
    key.write_text(json.dumps({
        "aws_access_key_id": "AKIATEST",
        "aws_secret_access_key": "secret",
        "region": "us-east-1",
        "cap_usd": cap,
        "label": "Pilot",
    }), encoding="utf-8")
    state = tmp_path / "pilot_spend.json"
    state.write_text(json.dumps({"total_usd": spent}), encoding="utf-8")
    monkeypatch.setattr(pc, "_bundle_dir", lambda: str(tmp_path))
    monkeypatch.setattr(pc, "_state_path", lambda: str(state))


# ── An ordinary build carries nothing ────────────────────────
def test_an_ordinary_build_has_no_key():
    """The file has to be created deliberately. A build must never
    carry a key by accident."""
    assert not (ROOT / "pilot_credentials.json").exists()
    assert pc.load() == {}
    assert pc.is_pilot_build() is False


def test_the_key_file_is_ignored_by_version_control():
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "pilot_credentials.json" in ignored


def test_a_malformed_key_file_means_no_key_not_a_crash(tmp_path, monkeypatch):
    (tmp_path / "pilot_credentials.json").write_text("{not json",
                                                     encoding="utf-8")
    monkeypatch.setattr(pc, "_bundle_dir", lambda: str(tmp_path))
    assert pc.load() == {}


def test_a_key_file_missing_the_secret_is_not_used(tmp_path, monkeypatch):
    (tmp_path / "pilot_credentials.json").write_text(
        json.dumps({"aws_access_key_id": "AKIA"}), encoding="utf-8")
    monkeypatch.setattr(pc, "_bundle_dir", lambda: str(tmp_path))
    assert pc.load() == {}


# ── The cap ──────────────────────────────────────────────────
def test_a_pilot_build_works_until_the_cap(tmp_path, monkeypatch):
    _with_key(tmp_path, monkeypatch, cap=25.0, spent=1.20)
    creds = pc.credentials_for_use({})
    assert creds["source"] == "pilot"
    assert creds["aws_access_key_id"] == "AKIATEST"
    assert not creds["exhausted"]


def test_the_cap_refuses_the_call_rather_than_warning(tmp_path, monkeypatch):
    """An AWS budget alert tells you after the money is gone."""
    _with_key(tmp_path, monkeypatch, cap=25.0, spent=25.0)
    creds = pc.credentials_for_use({})
    assert creds["exhausted"] is True
    assert "aws_secret_access_key" not in creds


def test_spend_accumulates(tmp_path, monkeypatch):
    _with_key(tmp_path, monkeypatch, cap=1.00, spent=0.0)
    pc.record(0.08)
    pc.record(0.08)
    assert abs(pc.spent() - 0.16) < 0.001
    assert abs(pc.remaining() - 0.84) < 0.001


def test_a_negative_or_zero_amount_is_ignored(tmp_path, monkeypatch):
    _with_key(tmp_path, monkeypatch, spent=1.0)
    pc.record(0)
    pc.record(-5)
    assert pc.spent() == 1.0


def test_the_status_is_reportable(tmp_path, monkeypatch):
    _with_key(tmp_path, monkeypatch, cap=25.0, spent=3.25)
    s = pc.status()
    assert s["pilot"] and s["spent_usd"] == 3.25
    assert s["remaining_usd"] == 21.75
    assert not s["exhausted"]


# ── Whose money ──────────────────────────────────────────────
def test_a_testers_own_credentials_always_win(tmp_path, monkeypatch):
    """The bundled key is a floor, not a ceiling. Someone who has
    decided to buy should be spending their own money from that
    moment, and quietly continuing on the vendor's key would take
    that decision away from them."""
    _with_key(tmp_path, monkeypatch)
    creds = pc.credentials_for_use({"aws_access_key_id": "AKIATHEIRS",
                                    "aws_secret_access_key": "theirs"})
    assert creds["source"] == "user"
    assert creds["aws_access_key_id"] == "AKIATHEIRS"


def test_an_anthropic_key_also_wins(tmp_path, monkeypatch):
    _with_key(tmp_path, monkeypatch)
    creds = pc.credentials_for_use({"api_key": "sk-ant-theirs"})
    assert creds["source"] == "user"


def test_the_exhausted_message_points_at_the_free_half(tmp_path, monkeypatch):
    """The statutory review costs nothing and always works. A
    message that only says "you have run out" would leave a tester
    thinking the product had stopped."""
    msg = pc.exhausted_message()
    assert "statutory review still works" in msg
    assert "costs nothing" in msg
    assert "your own provider" in msg


# ── The build ────────────────────────────────────────────────
def test_the_spec_bundles_the_key_only_when_it_exists():
    spec = (ROOT / "contractshield.spec").read_text(encoding="utf-8")
    assert 'os.path.exists(_pilot)' in spec
    assert "BUILD CARRIES PILOT CREDENTIALS" in spec


def test_the_build_script_warns_before_building():
    bat = (ROOT / "MAKE_SETUP_EXE.bat").read_bytes().decode("ascii")
    assert "CARRY YOUR AWS KEY" in bat
    assert "can extract it" in bat


def test_the_setup_script_never_echoes_the_secret():
    """A key in a console history or a screenshot has already
    leaked."""
    bat = (ROOT / "SET_PILOT_KEY.bat").read_bytes().decode("ascii")
    assert "AsSecureString" in bat
    assert "set /p SECRET=" not in bat


def test_the_setup_script_says_to_use_a_separate_iam_user():
    bat = (ROOT / "SET_PILOT_KEY.bat").read_bytes().decode("ascii")
    assert "SEPARATE IAM user" in bat
    assert "never" in bat.lower()


def test_the_pilot_guide_exists_and_is_honest():
    """The guide makes claims about risk on the user's behalf, so
    the things that limit the damage have to be in it."""
    guide = (ROOT / "PILOT.md").read_text(encoding="utf-8")
    assert "can be extracted by anyone" in guide
    assert "separate iam user" in guide.lower()
    assert "Delete that IAM user" in guide
    assert "not code-signed" in guide


def test_the_guide_says_what_a_pilot_is_actually_testing():
    guide = (ROOT / "PILOT.md").read_text(encoding="utf-8")
    assert "someone prefers it to what they do now" in guide
    assert "confidently wrong finding" in guide
