from datetime import datetime, timedelta, timezone

import pytest

from password_reset import PasswordResetService


def test_token_resets_password_once():
    service = PasswordResetService()
    token = service.issue_token("user@example.com")

    assert service.reset_password(token, "StrongerPassword123!")
    assert service.verify_password("user@example.com", "StrongerPassword123!")
    assert not service.reset_password(token, "AnotherPassword456!")


def test_expired_token_cannot_reset_password():
    service = PasswordResetService(token_ttl=timedelta(minutes=5))
    issued_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    token = service.issue_token("user@example.com", now=issued_at)

    assert not service.reset_password(
        token,
        "StrongerPassword123!",
        now=issued_at + timedelta(minutes=5),
    )
    assert not service.verify_password("user@example.com", "StrongerPassword123!")


def test_invalid_email_and_weak_password_are_rejected():
    service = PasswordResetService()

    with pytest.raises(ValueError, match="valid address"):
        service.issue_token("not-an-email")

    token = service.issue_token("user@example.com")
    with pytest.raises(ValueError, match="at least 12 characters"):
        service.reset_password(token, "short")

    assert service.reset_password(token, "StrongerPassword123!")
