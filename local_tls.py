# ══════════════════════════════════════════════════════════════
# LOCAL TLS CERTIFICATE
#
# Office refuses to load a task pane over plain HTTP. That single
# rule is what made the Word add-in sideload-only in v9: serving
# the pane meant installing npm and running a dev-cert tool by
# hand, which is not something a solo practitioner will do.
#
# So ContractShield issues its own certificate for 127.0.0.1 at
# first run, stores it in the user's own data folder, and serves
# the pane from there. The installer trusts it once.
#
# Scope of the trust, stated plainly because it matters:
#   • The certificate is valid ONLY for 127.0.0.1 and localhost.
#     It cannot be used to impersonate any public website.
#   • The private key never leaves this machine and is written
#     with owner-only permissions.
#   • It is added to the CURRENT USER's root store, not the
#     machine store, so it grants nothing to other accounts.
#   • Uninstalling removes it. See unregister_word_addin.ps1.
#
# A certificate that lived on a server, or covered a wildcard, or
# went into the machine store, would all be worse trades. This one
# is the narrowest thing that makes Office load the pane.
# ══════════════════════════════════════════════════════════════
from __future__ import annotations

import datetime
import ipaddress
import logging
import os

_log = logging.getLogger("contractshield.tls")

CERT_NAME = "contractshield-localhost.crt"
KEY_NAME = "contractshield-localhost.key"
COMMON_NAME = "ContractShield Local (127.0.0.1)"

# Long enough that a working install does not break on a user who
# opens Word twice a year, short enough to be a real expiry.
VALID_DAYS = 825


def data_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.local/share")
    d = os.path.join(base, "ContractShield", "certs")
    os.makedirs(d, exist_ok=True)
    return d


def cert_paths(directory: str = None) -> tuple:
    d = directory or data_dir()
    return os.path.join(d, CERT_NAME), os.path.join(d, KEY_NAME)


def _days_remaining(cert_path: str) -> int:
    from cryptography import x509
    with open(cert_path, "rb") as fh:
        cert = x509.load_pem_x509_certificate(fh.read())
    try:
        expiry = cert.not_valid_after_utc
        now = datetime.datetime.now(datetime.timezone.utc)
    except AttributeError:                     # cryptography < 42
        expiry = cert.not_valid_after
        now = datetime.datetime.utcnow()
    return (expiry - now).days


def ensure_certificate(directory: str = None, renew_within_days: int = 30):
    """Return (cert_path, key_path), generating or renewing as needed.

    Safe to call on every launch: it only does work when the files
    are absent or close to expiry.
    """
    cert_path, key_path = cert_paths(directory)

    if os.path.exists(cert_path) and os.path.exists(key_path):
        try:
            if _days_remaining(cert_path) > renew_within_days:
                return cert_path, key_path
            _log.info("Local certificate is near expiry, reissuing.")
        except Exception as e:
            _log.warning("Could not read the existing certificate (%s); "
                         "reissuing.", e)

    return generate_certificate(directory)


def generate_certificate(directory: str = None):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    cert_path, key_path = cert_paths(directory)

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, COMMON_NAME),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "ContractShield"),
        x509.NameAttribute(NameOID.COUNTRY_NAME, "CA"),
    ])

    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=VALID_DAYS))
        .add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName("localhost"),
                x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
                x509.IPAddress(ipaddress.IPv6Address("::1")),
            ]),
            critical=False)
        # Not a CA. It cannot sign anything else, so trusting it
        # cannot be leveraged into trusting a third certificate.
        .add_extension(x509.BasicConstraints(ca=False, path_length=None),
                       critical=True)
        .add_extension(
            x509.KeyUsage(digital_signature=True, key_encipherment=True,
                          content_commitment=False, data_encipherment=False,
                          key_agreement=False, key_cert_sign=False,
                          crl_sign=False, encipher_only=False,
                          decipher_only=False),
            critical=True)
        .add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]),
            critical=False)
        .sign(key, hashes.SHA256())
    )

    with open(cert_path, "wb") as fh:
        fh.write(cert.public_bytes(serialization.Encoding.PEM))
    with open(key_path, "wb") as fh:
        fh.write(key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption()))

    for path, mode in ((key_path, 0o600), (cert_path, 0o644)):
        try:
            os.chmod(path, mode)
        except Exception:
            pass

    _log.info("Issued local certificate valid for %d days", VALID_DAYS)
    return cert_path, key_path


def certificate_fingerprint(cert_path: str) -> str:
    """SHA-256 fingerprint, shown in the app so the user can confirm
    the certificate Windows trusts is the one we issued."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes
    with open(cert_path, "rb") as fh:
        cert = x509.load_pem_x509_certificate(fh.read())
    return cert.fingerprint(hashes.SHA256()).hex(":").upper()


def wrap_socket(httpd, cert_path: str, key_path: str):
    """Put TLS on an already-bound HTTPServer."""
    import ssl
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=cert_path, keyfile=key_path)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    httpd.socket = ctx.wrap_socket(httpd.socket, server_side=True)
    return httpd
