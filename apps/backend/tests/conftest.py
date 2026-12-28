import os

os.environ.setdefault(
    "OIDC_TRANSACTION_ENCRYPTION_KEY",
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
)
os.environ.setdefault(
    "AUTH_RATE_LIMIT_HMAC_KEY",
    "synthetic-pytest-only-rate-limit-key",
)
