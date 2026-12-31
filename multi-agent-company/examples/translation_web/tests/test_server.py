import json
from io import BytesIO

import pytest

import server


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        return self.payload


def test_translation_uses_provider_and_decodes_html_entities(monkeypatch):
    def fake_urlopen(request, timeout):
        assert request.full_url.startswith(server.API_URL)
        assert "langpair=vi%7Cen" in request.full_url
        assert timeout == 15
        return FakeResponse(
            {
                "responseStatus": 200,
                "responseData": {"translatedText": "Tom &amp; Jerry", "match": 0.9},
            }
        )

    monkeypatch.setattr(server, "urlopen", fake_urlopen)

    result = server.translate_text("Xin chao", "vi", "en")

    assert result == {
        "translation": "Tom & Jerry",
        "match": 0.9,
        "provider": "MyMemory",
    }


@pytest.mark.parametrize(
    ("source_language", "target_language"),
    [
        ("vi", "ja"),
        ("ja", "vi"),
        ("en", "ja"),
        ("ja", "en"),
    ],
)
def test_translation_supports_japanese_pairs(monkeypatch, source_language, target_language):
    def fake_urlopen(request, timeout):
        assert request.full_url.startswith(server.API_URL)
        assert f"langpair={source_language}%7C{target_language}" in request.full_url
        assert timeout == 15
        return FakeResponse(
            {
                "responseStatus": 200,
                "responseData": {"translatedText": "こんにちは", "match": 0.9},
            }
        )

    monkeypatch.setattr(server, "urlopen", fake_urlopen)

    result = server.translate_text("Hello", source_language, target_language)

    assert result["translation"] == "こんにちは"


@pytest.mark.parametrize(
    ("text", "source", "target", "status"),
    [
        (" ", "vi", "en", 400),
        ("Hello", "ja", "ja", 400),
        ("a" * 501, "en", "vi", 413),
    ],
)
def test_rejects_invalid_translation_requests(text, source, target, status, monkeypatch):
    def unexpected_request(*_args, **_kwargs):
        pytest.fail("Invalid input must not be sent to the provider.")

    monkeypatch.setattr(server, "urlopen", unexpected_request)

    with pytest.raises(server.AppError) as error:
        server.translate_text(text, source, target)

    assert error.value.status == status


def test_provider_errors_are_reported(monkeypatch):
    monkeypatch.setattr(
        server,
        "urlopen",
        lambda *_args, **_kwargs: FakeResponse(
            {"responseStatus": 403, "responseDetails": "Daily quota exceeded"}
        ),
    )

    with pytest.raises(server.AppError, match="Daily quota exceeded") as error:
        server.translate_text("hello", "en", "vi")

    assert error.value.status == 502


def test_consent_is_required_before_provider_request(monkeypatch):
    def unexpected_request(*_args, **_kwargs):
        pytest.fail("Text must not be sent without consent.")

    monkeypatch.setattr(server, "urlopen", unexpected_request)

    with pytest.raises(server.AppError, match="Consent is required") as error:
        server.translate_payload({"text": "private text", "source": "en", "target": "vi"})

    assert error.value.status == 400


@pytest.mark.parametrize(
    "failure",
    [ConnectionResetError("connection reset"), server.IncompleteRead(b"partial")],
)
def test_provider_io_errors_are_reported(monkeypatch, failure):
    class BrokenResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self):
            raise failure

    monkeypatch.setattr(server, "urlopen", lambda *_args, **_kwargs: BrokenResponse())

    with pytest.raises(server.AppError, match="provider is unavailable") as error:
        server.translate_text("hello", "en", "vi")

    assert error.value.status == 502
