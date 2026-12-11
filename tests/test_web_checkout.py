from concurrent.futures import ThreadPoolExecutor

import pytest

from web_checkout import AMOUNT, PRICE_ID, SandboxCheckout

FINGERPRINT = ("hash", "sample.txt", "Buyer / customer", "Ontario", "")


class FakeStripe:
    def __init__(self):
        self.session = {"id": "cs_test_demo", "livemode": False, "mode": "payment",
                        "status": "open", "payment_status": "unpaid", "amount_total": AMOUNT,
                        "currency": "cad", "url": "https://checkout.stripe.com/c/pay/test"}
        self.price = {"id": PRICE_ID, "active": True, "livemode": False, "type": "one_time",
                      "unit_amount": AMOUNT, "currency": "cad"}
        self.lines = {"has_more": False, "data": [{"quantity": 1, "price": {"id": PRICE_ID}}]}

    def __call__(self, path, data=None, idempotency=None):
        if path.startswith("prices/"):
            return self.price
        if path == "checkout/sessions":
            assert data["line_items[0][price]"] == PRICE_ID
            assert "sample.txt" not in str(data)
            assert data["mode"] == "payment"
            assert data["client_reference_id"] == idempotency
            self.session["client_reference_id"] = data["client_reference_id"]
            return self.session
        if path.endswith("/line_items"):
            return self.lines
        return self.session

    def pay(self):
        self.session.update(status="complete", payment_status="paid")


@pytest.fixture
def checkout(tmp_path):
    fake = FakeStripe()
    store = SandboxCheckout("sk_test_fake", str(tmp_path / "orders.db"), fake)
    token, url = store.create(FINGERPRINT)
    assert url.startswith("https://checkout.stripe.com/")
    return store, fake, token


def test_unpaid_or_wrong_contract_cannot_claim(checkout):
    store, fake, token = checkout
    assert store.status(token, FINGERPRINT)[0] == "unpaid"
    assert not store.claim(token, FINGERPRINT)
    fake.pay()
    assert not store.claim(token, FINGERPRINT + ("different",))
    assert store.claim(token, FINGERPRINT)
    store.finish(token)
    assert not store.claim(token, FINGERPRINT)


def test_atomic_claim_across_connections_and_restart(checkout):
    store, fake, token = checkout
    fake.pay()
    another = SandboxCheckout("sk_test_fake", store.db, fake)
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(lambda s: s.claim(token, FINGERPRINT), [store, another]))
    assert sorted(claims) == [False, True]
    another.finish(token)
    restarted = SandboxCheckout("sk_test_fake", store.db, fake)
    assert restarted.status(token, FINGERPRINT)[0] == "consumed"
    assert not restarted.claim(token, FINGERPRINT)


def test_failed_review_can_retry_same_order(checkout):
    store, fake, token = checkout
    fake.pay()
    assert store.claim(token, FINGERPRINT)
    store.release_failed(token)
    assert store.claim(token, FINGERPRINT)
    store.finish(token)
    store.release_failed(token)
    assert not store.claim(token, FINGERPRINT)


@pytest.mark.parametrize("changes", [{"amount_total": 1}, {"currency": "usd"}, {"livemode": True},
                                     {"client_reference_id": "wrong"}, {"payment_status": "unpaid"}])
def test_mismatched_payment_fails_closed(checkout, changes):
    store, fake, token = checkout
    fake.pay()
    fake.session.update(changes)
    with pytest.raises(ValueError):
        store.claim(token, FINGERPRINT)


def test_wrong_line_item_fails_closed(checkout):
    store, fake, token = checkout
    fake.pay()
    fake.lines["data"][0]["price"]["id"] = "price_wrong"
    with pytest.raises(ValueError):
        store.claim(token, FINGERPRINT)


def test_live_key_rejected(tmp_path):
    with pytest.raises(ValueError):
        SandboxCheckout("sk_live_fake", str(tmp_path / "orders.db"), FakeStripe())


def test_wrong_price_cannot_create_checkout(tmp_path):
    fake = FakeStripe()
    fake.price["unit_amount"] = 1
    store = SandboxCheckout("sk_test_fake", str(tmp_path / "orders.db"), fake)
    with pytest.raises(ValueError):
        store.create(FINGERPRINT)


def test_pay_first_binds_only_on_first_claim(tmp_path):
    fake = FakeStripe()
    store = SandboxCheckout("sk_test_fake", str(tmp_path / "orders.db"), fake)
    token, _ = store.create()
    assert store.status(token)[0] == "unpaid"
    assert not store.claim(token, FINGERPRINT)
    fake.pay()
    assert store.status(token)[0] == "paid"
    assert not store.claim(token, None)
    other = FINGERPRINT + ("other",)
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(lambda fp: store.claim(token, fp), [FINGERPRINT, other]))
    assert sorted(claims) == [False, True]
    winner, loser = (FINGERPRINT, other) if claims[0] else (other, FINGERPRINT)
    store.release_failed(token)
    assert not store.claim(token, loser)
    assert store.claim(token, winner)
    store.finish(token)
    assert not store.claim(token, winner)


def test_payment_first_hides_upload_before_verified_payment(monkeypatch, tmp_path):
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    import web_checkout
    fake = FakeStripe()
    store = SandboxCheckout("sk_test_fake", str(tmp_path / "ui.db"), fake)
    monkeypatch.setattr(web_checkout, "SandboxCheckout", lambda: store)
    monkeypatch.setenv("CONTRACTSHIELD_LOCAL_NO_PASSWORD", "1")
    monkeypatch.setenv("CONTRACTSHIELD_STRIPE_SANDBOX", "1")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "offline-test-key")
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "web_app.py")).run()
    app.checkbox(key="preview_consent").check().run()
    assert not app.exception
    assert not app.get("file_uploader")
    next(b for b in app.button if b.label == "Create CA$4.99 test checkout").click().run()
    assert not app.exception
    assert not app.get("file_uploader")
    fake.pay()
    app.run()
    assert not app.exception
    assert any(h.value == "Upload your contract" for h in app.header)
    assert next(b for b in app.button if b.label == "Analyze my contract").disabled
