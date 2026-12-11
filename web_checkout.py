"""Sandbox-only Stripe Checkout and durable, single-use review claims.

No contract text, filenames or card data is stored or transmitted to Stripe.
Production fulfillment, customer recovery, refunds and webhook handling are not implemented.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from contextlib import closing
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

PRICE_ID = "price_1UlJIqRsesjebPeU7U3eqoqO"
AMOUNT = 499
ORIGIN = "https://app.contractshield.ca"
TOKEN = re.compile(r"[A-Za-z0-9_-]{43}")
SESSION = re.compile(r"cs_test_[A-Za-z0-9_]+")


def _digest(token):
    if not isinstance(token, str) or not TOKEN.fullmatch(token):
        raise ValueError("Invalid review reference.")
    return hashlib.sha256(token.encode()).hexdigest()


def _binding(token, fingerprint):
    return hmac.new(token.encode(), json.dumps(fingerprint, separators=(",", ":")).encode(), hashlib.sha256).hexdigest()


class SandboxCheckout:
    def __init__(self, key=None, db=None, api=None):
        self.key = key if key is not None else os.environ.get("CONTRACTSHIELD_STRIPE_TEST_KEY", "")
        if not self.key.startswith(("sk_test_", "rk_test_")):
            raise ValueError("A Stripe sandbox secret key is required.")
        self.db = db or "/home/app/payment-data/orders.sqlite3"
        self.api = api or self._request
        with closing(self._connect()) as con, con:
            con.execute("""CREATE TABLE IF NOT EXISTS sandbox_orders (
                token_hash TEXT PRIMARY KEY, binding TEXT NOT NULL,
                session_id TEXT NOT NULL UNIQUE, state TEXT NOT NULL
            )""")

    def _connect(self):
        return sqlite3.connect(self.db, timeout=10)

    def _request(self, path, data=None, idempotency=None):
        headers = {"Authorization": "Bearer " + self.key, "Stripe-Version": "2024-06-20"}
        if idempotency:
            headers["Idempotency-Key"] = idempotency
        payload = urlencode(data).encode() if data is not None else None
        req = Request("https://api.stripe.com/v1/" + path, data=payload, headers=headers)
        with urlopen(req, timeout=20) as response:
            return json.load(response)

    def create(self, fingerprint=None):
        price = self.api("prices/" + PRICE_ID)
        if not (price.get("id") == PRICE_ID and price.get("active") is True
                and price.get("livemode") is False and price.get("type") == "one_time"
                and price.get("unit_amount") == AMOUNT and price.get("currency") == "cad"):
            raise ValueError("Sandbox price does not match the configured offer.")
        token = secrets.token_urlsafe(32)
        token_hash = _digest(token)
        session = self.api("checkout/sessions", {
            "mode": "payment", "payment_method_types[0]": "card",
            "line_items[0][price]": PRICE_ID, "line_items[0][quantity]": "1",
            "success_url": ORIGIN + "/?review_order=" + token,
            "cancel_url": ORIGIN + "/?review_order=" + token,
            "client_reference_id": token_hash,
            "allow_promotion_codes": "false",
        }, idempotency=token_hash)
        session_id = session.get("id", "")
        url = session.get("url", "")
        if not SESSION.fullmatch(session_id) or session.get("livemode") is not False or not self._valid_url(url):
            raise ValueError("Invalid sandbox checkout response.")
        with closing(self._connect()) as con, con:
            con.execute("INSERT INTO sandbox_orders VALUES (?, ?, ?, 'pending')",
                        (token_hash, _binding(token, fingerprint) if fingerprint is not None else 'unbound', session_id))
        return token, url

    @staticmethod
    def _valid_url(url):
        parsed = urlparse(url)
        return parsed.scheme == "https" and parsed.netloc == "checkout.stripe.com"

    def _lookup(self, token):
        with closing(self._connect()) as con:
            row = con.execute("SELECT binding, session_id, state FROM sandbox_orders WHERE token_hash=?",
                              (_digest(token),)).fetchone()
        if row is None:
            raise ValueError("Unknown review reference.")
        return row

    def status(self, token, fingerprint=None):
        binding, sid, state = self._lookup(token)
        if fingerprint is not None and binding != 'unbound' and not hmac.compare_digest(binding, _binding(token, fingerprint)):
            return "different_contract", None
        if state != "pending":
            return state, None
        session = self.api("checkout/sessions/" + sid)
        if not (session.get("id") == sid and session.get("livemode") is False
                and session.get("mode") == "payment"
                and session.get("client_reference_id") == _digest(token)):
            raise ValueError("Checkout does not match this order.")
        if session.get("status") == "expired":
            return "expired", None
        if session.get("status") == "open":
            url = session.get("url", "")
            return "unpaid", url if self._valid_url(url) else None
        if not (session.get("status") == "complete" and session.get("payment_status") == "paid"
                and session.get("amount_total") == AMOUNT and session.get("currency") == "cad"):
            raise ValueError("Payment not verified.")
        lines = self.api("checkout/sessions/" + sid + "/line_items")
        items = lines.get("data", [])
        if (lines.get("has_more") is not False or len(items) != 1
                or items[0].get("quantity") != 1 or items[0].get("price", {}).get("id") != PRICE_ID):
            raise ValueError("Checkout line items do not match.")
        return "paid", None

    def claim(self, token, fingerprint):
        if fingerprint is None or self.status(token, fingerprint)[0] != "paid":
            return False
        with closing(self._connect()) as con, con:
            bound = _binding(token, fingerprint)
            result = con.execute("UPDATE sandbox_orders SET state='running', binding=? WHERE token_hash=? AND (binding=? OR binding='unbound') AND state='pending'",
                                 (bound, _digest(token), bound))
            return result.rowcount == 1

    def finish(self, token):
        with closing(self._connect()) as con, con:
            result = con.execute("UPDATE sandbox_orders SET state='consumed' WHERE token_hash=? AND state='running'", (_digest(token),))
            if result.rowcount != 1:
                raise RuntimeError("Review claim unavailable.")

    def release_failed(self, token):
        with closing(self._connect()) as con, con:
            con.execute("UPDATE sandbox_orders SET state='pending' WHERE token_hash=? AND state='running'", (_digest(token),))
