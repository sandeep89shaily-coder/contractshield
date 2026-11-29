# ══════════════════════════════════════════════════════════════
# FIRM POLICY & MEMORY
#
# The firm's own standard positions, and a record of what it
# actually accepted in past negotiations. This is what turns the
# product from generic legal AI into the user's system.
#
# PRIVILEGE ARCHITECTURE — non-negotiable design constraints:
#   • Everything here is LOCAL. There is no server component and no
#     sync. Negotiation history is client information.
#   • Policy values and outcome records are Fernet-encrypted at rest
#     with the same key custody as the matter database (OS vault
#     first, keyfile fallback).
#   • Nothing in this module is ever placed in a model prompt
#     verbatim except the firm's own standard positions, which are
#     the firm's own work product, never a counterparty's name or a
#     past client's terms.
#
# Learning from outcomes is deliberately NOT implemented yet. The
# data model exists so the record starts accumulating now; drawing
# conclusions from six data points would be worse than drawing none.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import json
import os
import re
import sqlite3
import time
from dataclasses import dataclass, field

from core_schema import (
    Finding, KIND_RISK, PROV_POLICY, CONF_HIGH,
    RISK_HIGH, RISK_MODERATE,
)

try:
    from cryptography.fernet import Fernet
except ImportError:                     # graceful, same posture as matter_store
    Fernet = None

try:
    import keyring
except ImportError:
    keyring = None

_KR_SERVICE = "ContractShield"
_KR_KEY     = "policy_db_key"


def _data_dir() -> str:
    base = (os.environ.get("APPDATA")
            or os.path.expanduser("~/.local/share"))
    d = os.path.join(base, "ContractShield")
    os.makedirs(d, exist_ok=True)
    return d


DB_PATH = os.environ.get("POLICY_DB_PATH",
                         os.path.join(_data_dir(), "policy.db"))

_cipher = None


def _get_cipher():
    global _cipher
    if _cipher is not None:
        return _cipher
    if Fernet is None:
        return None
    key = None
    if keyring is not None:
        try:
            key = keyring.get_password(_KR_SERVICE, _KR_KEY)
            if not key:
                key = Fernet.generate_key().decode()
                keyring.set_password(_KR_SERVICE, _KR_KEY, key)
        except Exception:
            key = None
    if not key:
        path = os.path.join(os.path.dirname(DB_PATH) or ".", ".policy_db_key")
        if os.path.exists(path):
            key = open(path, "r").read().strip()
        else:
            key = Fernet.generate_key().decode()
            with open(path, "w") as fh:
                fh.write(key)
            try:
                os.chmod(path, 0o600)
            except Exception:
                pass
    _cipher = Fernet(key.encode() if isinstance(key, str) else key)
    return _cipher


def _enc(value: str) -> str:
    c = _get_cipher()
    if not c or value is None:
        return value
    return c.encrypt(str(value).encode()).decode()


def _dec(value: str) -> str:
    c = _get_cipher()
    if not c or value is None:
        return value
    try:
        return c.decrypt(value.encode()).decode()
    except Exception:
        return value


# ══════════════════════════════════════════════════════════════
# Schema
# ══════════════════════════════════════════════════════════════
_SCHEMA = """
CREATE TABLE IF NOT EXISTS policy (
    clause_key      TEXT PRIMARY KEY,
    label           TEXT,
    preferred       TEXT,      -- encrypted
    maximum         TEXT,      -- encrypted (the walk-away)
    detect_patterns TEXT,      -- JSON list, plaintext (not client data)
    severity        TEXT,
    updated_at      REAL
);
CREATE TABLE IF NOT EXISTS outcomes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    clause_key      TEXT,
    recommended     TEXT,      -- encrypted
    final_accepted  TEXT,      -- encrypted
    accepted        INTEGER,   -- 1 = our position held
    contract_type   TEXT,
    created_at      REAL
);
CREATE INDEX IF NOT EXISTS idx_outcomes_clause ON outcomes(clause_key);
"""


def _conn():
    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _conn() as c:
        c.executescript(_SCHEMA)


# ══════════════════════════════════════════════════════════════
# Firm standard positions
# ══════════════════════════════════════════════════════════════
@dataclass
class PolicyItem:
    clause_key: str
    label: str = ""
    preferred: str = ""
    maximum: str = ""
    detect_patterns: list = field(default_factory=list)
    severity: str = RISK_HIGH

    def to_dict(self):
        return {"clause_key": self.clause_key, "label": self.label,
                "preferred": self.preferred, "maximum": self.maximum,
                "detect_patterns": self.detect_patterns,
                "severity": self.severity}


# A starter set so the feature is useful on first run. These are
# ordinary commercial positions, not advice, and the user is
# expected to edit them to their own practice.
DEFAULT_POLICY = [
    PolicyItem("limitation_of_liability", "Liability cap",
               preferred="12 months of fees paid",
               maximum="24 months of fees paid",
               detect_patterns=[r"unlimited liability",
                                r"no (?:cap|limit) on liability",
                                r"liability shall not be limited"]),
    PolicyItem("indemnity", "Indemnity",
               preferred="Mutual indemnity",
               maximum="One-way indemnity capped at the liability cap",
               detect_patterns=[r"indemnif\w+ and hold harmless",
                                r"shall indemnify"]),
    PolicyItem("termination", "Termination notice",
               preferred="30 days for convenience, either party",
               maximum="60 days",
               detect_patterns=[r"terminate .{0,40}? (?:at any time|without notice)",
                                r"sole discretion .{0,30}? terminat"]),
    PolicyItem("ip_ownership", "IP ownership",
               preferred="Client owns paid deliverables on payment",
               maximum="Licence in lieu of assignment where fees unpaid",
               detect_patterns=[r"all intellectual property .{0,40}? shall (?:be|vest)",
                                r"assigns? all right, title"]),
    PolicyItem("payment_terms", "Payment terms",
               preferred="Net 30 from invoice",
               maximum="Net 60",
               detect_patterns=[r"net (?:sixty|60|90|ninety)",
                                r"within (?:sixty|60|90|ninety) days"],
               severity=RISK_MODERATE),
    PolicyItem("auto_renewal", "Auto-renewal",
               preferred="No automatic renewal without written confirmation",
               maximum="Auto-renewal with 60 days' notice window",
               detect_patterns=[r"automatically renew",
                                r"shall renew for successive"],
               severity=RISK_MODERATE),
]


def seed_defaults(overwrite: bool = False):
    init_db()
    with _conn() as c:
        for item in DEFAULT_POLICY:
            if not overwrite:
                row = c.execute("SELECT 1 FROM policy WHERE clause_key=?",
                                (item.clause_key,)).fetchone()
                if row:
                    continue
            _upsert(c, item)


def _upsert(c, item: PolicyItem):
    c.execute("""INSERT INTO policy
                 (clause_key,label,preferred,maximum,detect_patterns,severity,updated_at)
                 VALUES (?,?,?,?,?,?,?)
                 ON CONFLICT(clause_key) DO UPDATE SET
                   label=excluded.label, preferred=excluded.preferred,
                   maximum=excluded.maximum,
                   detect_patterns=excluded.detect_patterns,
                   severity=excluded.severity, updated_at=excluded.updated_at""",
              (item.clause_key, item.label, _enc(item.preferred),
               _enc(item.maximum), json.dumps(item.detect_patterns),
               item.severity, time.time()))


def set_policy(item: PolicyItem):
    init_db()
    with _conn() as c:
        _upsert(c, item)


def get_policy() -> list:
    init_db()
    with _conn() as c:
        rows = c.execute("SELECT * FROM policy ORDER BY clause_key").fetchall()
    out = []
    for r in rows:
        try:
            pats = json.loads(r["detect_patterns"] or "[]")
        except Exception:
            pats = []
        out.append(PolicyItem(
            clause_key=r["clause_key"], label=r["label"] or "",
            preferred=_dec(r["preferred"]) or "", maximum=_dec(r["maximum"]) or "",
            detect_patterns=pats, severity=r["severity"] or RISK_HIGH))
    return out


def delete_policy(clause_key: str):
    init_db()
    with _conn() as c:
        c.execute("DELETE FROM policy WHERE clause_key=?", (clause_key,))


# ══════════════════════════════════════════════════════════════
# Evaluation — policy deviations become Findings
# ══════════════════════════════════════════════════════════════
class PolicyStore:
    """Adapter the CoreService talks to."""

    def __init__(self, items: list = None):
        self._items = items

    def items(self) -> list:
        if self._items is not None:
            return self._items
        try:
            return get_policy()
        except Exception:
            return []

    def prompt_block(self) -> str:
        """Firm positions for the drafting prompt. Own work product only."""
        lines = []
        for it in self.items():
            lines.append(f"- {it.label or it.clause_key}: preferred "
                         f"{it.preferred}"
                         + (f"; maximum acceptable {it.maximum}"
                            if it.maximum else ""))
        return "\n".join(lines)

    def evaluate(self, text: str, contract_type: str = "") -> list:
        low = (text or "").lower()
        out = []
        for it in self.items():
            hit = None
            for pat in it.detect_patterns:
                try:
                    m = re.search(pat, low)
                except re.error:
                    continue
                if m:
                    hit = m
                    break
            if not hit:
                continue
            start = max(0, hit.start() - 80)
            end = min(len(text), hit.end() + 200)
            out.append(Finding(
                clause_key=it.clause_key,
                clause_label=it.label or it.clause_key.replace("_", " ").title(),
                kind=KIND_RISK,
                risk=it.severity,
                provenance=PROV_POLICY,
                confidence=CONF_HIGH,
                finding=(f"Departs from your standard position on "
                         f"{it.label or it.clause_key}."),
                rationale=("Detected in the document by your own firm policy "
                           "rule, not by statute or model inference."),
                business_consequence=("Signing on these terms sets a precedent "
                                      "against your standard position."),
                recommended_position=it.preferred,
                fallback_position=it.maximum,
                policy_deviation=(f"Preferred: {it.preferred}"
                                  + (f" | Maximum: {it.maximum}"
                                     if it.maximum else "")),
                source_module="policy_store",
            ).add_evidence(quote=text[start:end].strip(),
                           char_start=start, char_end=end))
        return out


# ══════════════════════════════════════════════════════════════
# Outcome memory — recorded now, analysed later
# ══════════════════════════════════════════════════════════════
def record_outcome(clause_key: str, recommended: str, final_accepted: str,
                   accepted: bool, contract_type: str = ""):
    init_db()
    with _conn() as c:
        c.execute("""INSERT INTO outcomes
                     (clause_key,recommended,final_accepted,accepted,
                      contract_type,created_at)
                     VALUES (?,?,?,?,?,?)""",
                  (clause_key, _enc(recommended), _enc(final_accepted),
                   1 if accepted else 0, contract_type, time.time()))


def outcome_history(clause_key: str = "", limit: int = 100) -> list:
    init_db()
    with _conn() as c:
        if clause_key:
            rows = c.execute("""SELECT * FROM outcomes WHERE clause_key=?
                                ORDER BY created_at DESC LIMIT ?""",
                             (clause_key, limit)).fetchall()
        else:
            rows = c.execute("""SELECT * FROM outcomes
                                ORDER BY created_at DESC LIMIT ?""",
                             (limit,)).fetchall()
    return [{"clause_key": r["clause_key"],
             "recommended": _dec(r["recommended"]),
             "final_accepted": _dec(r["final_accepted"]),
             "accepted": bool(r["accepted"]),
             "contract_type": r["contract_type"],
             "created_at": r["created_at"]} for r in rows]


MIN_OUTCOMES_FOR_PATTERN = 20


def outcome_summary(clause_key: str) -> str:
    """Honest about sample size. Says nothing until it can say something."""
    hist = outcome_history(clause_key, limit=500)
    n = len(hist)
    if n < MIN_OUTCOMES_FOR_PATTERN:
        return (f"{n} recorded outcome{'s' if n != 1 else ''} for this clause. "
                f"Not enough to describe a pattern "
                f"(need {MIN_OUTCOMES_FOR_PATTERN}).")
    held = sum(1 for h in hist if h["accepted"])
    return (f"Your position held in {held} of {n} recorded negotiations "
            f"({held / n:.0%}) on this clause.")
