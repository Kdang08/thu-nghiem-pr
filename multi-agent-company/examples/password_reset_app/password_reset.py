from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets


class PasswordResetService:
    """In-memory teaching example; production apps need durable storage and email delivery."""

    def __init__(self, token_ttl: timedelta = timedelta(minutes=30)):
        if token_ttl <= timedelta(0):
            raise ValueError("token_ttl must be positive")
        self._token_ttl = token_ttl
        self._tokens: dict[str, tuple[str, datetime]] = {}
        self._password_hashes: dict[str, tuple[bytes, bytes]] = {}

    def issue_token(self, email: str, now: datetime | None = None) -> str:
        if not email or "@" not in email or any(char.isspace() for char in email):
            raise ValueError("email must be a valid address")
        issued_at = self._utc_time(now)
        token = secrets.token_urlsafe(32)
        token_digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        self._tokens[token_digest] = (email, issued_at + self._token_ttl)
        return token

    def reset_password(
        self, token: str, new_password: str, now: datetime | None = None
    ) -> bool:
        if len(new_password) < 12:
            raise ValueError("new_password must contain at least 12 characters")

        current_time = self._utc_time(now)
        token_digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        token_record = self._tokens.pop(token_digest, None)
        if token_record is None:
            return False

        email, expires_at = token_record
        if current_time >= expires_at:
            return False

        salt = secrets.token_bytes(16)
        password_hash = hashlib.pbkdf2_hmac(
            "sha256", new_password.encode("utf-8"), salt, 100_000
        )
        self._password_hashes[email] = (salt, password_hash)
        return True

    def verify_password(self, email: str, password: str) -> bool:
        stored = self._password_hashes.get(email)
        if stored is None:
            return False
        salt, expected_hash = stored
        actual_hash = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
        return hmac.compare_digest(actual_hash, expected_hash)

    @staticmethod
    def _utc_time(value: datetime | None) -> datetime:
        current = value or datetime.now(timezone.utc)
        if current.tzinfo is None or current.utcoffset() is None:
            raise ValueError("time must include a timezone")
        return current.astimezone(timezone.utc)
