import json
from http.client import IncompleteRead
from html import unescape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

MAX_TEXT_BYTES = 500
MAX_BODY_BYTES = 8_192
API_URL = "https://api.mymemory.translated.net/get"
SUPPORTED_PAIRS = {
    ("vi", "en"),
    ("en", "vi"),
    ("vi", "ja"),
    ("ja", "vi"),
    ("en", "ja"),
    ("ja", "en"),
}
HTML_FILE = Path(__file__).with_name("index.html")


class AppError(Exception):
    def __init__(self, message: str, status: int):
        super().__init__(message)
        self.status = status


def translate_text(text: str, source: str, target: str) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise AppError("Enter text to translate.", 400)
    if not isinstance(source, str) or not isinstance(target, str):
        raise AppError("Source and target languages are required.", 400)
    if (source, target) not in SUPPORTED_PAIRS:
        raise AppError("Translation is supported between Vietnamese, English, and Japanese.", 400)
    if len(text.encode("utf-8")) > MAX_TEXT_BYTES:
        raise AppError(f"Text must be at most {MAX_TEXT_BYTES} UTF-8 bytes.", 413)

    query = urlencode({"q": text, "langpair": f"{source}|{target}"})
    request = Request(
        f"{API_URL}?{query}",
        headers={"User-Agent": "TranslationPractice/1.0"},
    )
    try:
        with urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise AppError(f"Translation provider returned HTTP {exc.code}.", 502) from exc
    except (TimeoutError, URLError, OSError, IncompleteRead) as exc:
        raise AppError("Translation provider is unavailable. Please try again.", 502) from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AppError("Translation provider returned an invalid response.", 502) from exc

    if not isinstance(result, dict):
        raise AppError("Translation provider returned an invalid response.", 502)
    if result.get("responseStatus") != 200:
        details = result.get("responseDetails") or "Translation provider rejected the request."
        raise AppError(str(details), 502)
    data = result.get("responseData") or {}
    if not isinstance(data, dict):
        raise AppError("Translation provider returned an invalid response.", 502)
    translated = data.get("translatedText")
    if not isinstance(translated, str) or not translated:
        raise AppError("Translation provider returned no translation.", 502)
    return {
        "translation": unescape(translated),
        "match": data.get("match"),
        "provider": "MyMemory",
    }


def translate_payload(payload: object) -> dict:
    if not isinstance(payload, dict):
        raise AppError("Request body must be a JSON object.", 400)
    if payload.get("consent") is not True:
        raise AppError("Consent is required before sending text to MyMemory.", 400)
    return translate_text(
        payload.get("text"),
        payload.get("source"),
        payload.get("target"),
    )


class TranslationRequestHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/":
            body = HTML_FILE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        elif path == "/health":
            self._send_json(200, {"status": "ok"})
        else:
            self._send_json(404, {"error": "Not found."})

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/api/translate":
            self._send_json(404, {"error": "Not found."})
            return
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"error": "Invalid Content-Length."})
            return
        if content_length <= 0 or content_length > MAX_BODY_BYTES:
            self._send_json(413, {"error": "Request body is empty or too large."})
            return
        if self.headers.get_content_type() != "application/json":
            self._send_json(415, {"error": "Content-Type must be application/json."})
            return
        try:
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Request body must be valid UTF-8 JSON."})
            return
        try:
            self._send_json(200, translate_payload(payload))
        except AppError as exc:
            self._send_json(exc.status, {"error": str(exc)})

    def log_message(self, format: str, *args) -> None:
        # Avoid logging translation request contents or client-supplied query strings.
        super().log_message("%s %s", self.command, urlsplit(self.path).path)


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 8000), TranslationRequestHandler)
    print("Translation practice app: http://127.0.0.1:8000")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping translation practice app.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
