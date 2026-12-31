import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


HTML_FILE = Path(__file__).with_name("index.html")
DB_FILE = Path(__file__).with_name("crm.sqlite3")


def connect_db():
    connection = sqlite3.connect(DB_FILE)
    connection.row_factory = sqlite3.Row
    connection.executescript(
        """
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            company TEXT,
            email TEXT,
            phone TEXT,
            status TEXT NOT NULL DEFAULT 'Lead'
        );
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            email TEXT,
            phone TEXT,
            role TEXT,
            FOREIGN KEY(customer_id) REFERENCES customers(id)
        );
        CREATE TABLE IF NOT EXISTS deals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            value REAL NOT NULL DEFAULT 0,
            stage TEXT NOT NULL DEFAULT 'Prospecting'
        );
        CREATE TABLE IF NOT EXISTS activities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            type TEXT NOT NULL,
            notes TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(customer_id) REFERENCES customers(id)
        );
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER,
            title TEXT NOT NULL,
            due_date TEXT,
            done INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(customer_id) REFERENCES customers(id)
        );
        """
    )
    return connection


def get_collection(db, table):
    allowed = {"customers", "contacts", "deals", "activities", "tasks"}
    if table not in allowed:
        raise ValueError("Unknown collection")
    return [dict(row) for row in db.execute(f"SELECT * FROM {table} ORDER BY id DESC")]


def insert_row(db, table, payload):
    fields = {
        "customers": ("name", "company", "email", "phone", "status"),
        "contacts": ("customer_id", "name", "email", "phone", "role"),
        "deals": ("customer_id", "title", "value", "stage"),
        "activities": ("customer_id", "type", "notes"),
        "tasks": ("customer_id", "title", "due_date", "done"),
    }
    if table not in fields:
        raise ValueError("Unknown collection")
    names = [name for name in fields[table] if name in payload]
    if not names:
        raise ValueError("No fields supplied")
    placeholders = ",".join("?" for _ in names)
    cursor = db.execute(
        f"INSERT INTO {table} ({','.join(names)}) VALUES ({placeholders})",
        [payload[name] for name in names],
    )
    db.commit()
    return cursor.lastrowid


def report(db):
    return {
        "customers": db.execute("SELECT COUNT(*) FROM customers").fetchone()[0],
        "contacts": db.execute("SELECT COUNT(*) FROM contacts").fetchone()[0],
        "deals": db.execute("SELECT COUNT(*) FROM deals").fetchone()[0],
        "open_tasks": db.execute("SELECT COUNT(*) FROM tasks WHERE done = 0").fetchone()[0],
        "pipeline_value": db.execute("SELECT COALESCE(SUM(value), 0) FROM deals").fetchone()[0],
    }


class CRMHandler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            body = HTML_FILE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/health":
            self.send_json(200, {"status": "ok"})
            return
        if path == "/api/report":
            with connect_db() as db:
                self.send_json(200, report(db))
            return
        if path.startswith("/api/"):
            table = path.removeprefix("/api/")
            try:
                with connect_db() as db:
                    self.send_json(200, get_collection(db, table))
            except ValueError as exc:
                self.send_json(404, {"error": str(exc)})
            return
        self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        path = urlsplit(self.path).path
        if not path.startswith("/api/"):
            self.send_json(404, {"error": "Not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(payload, dict):
                raise ValueError("Request body must be a JSON object")
            table = path.removeprefix("/api/")
            with connect_db() as db:
                row_id = insert_row(db, table, payload)
            self.send_json(201, {"id": row_id})
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError, sqlite3.Error) as exc:
            self.send_json(400, {"error": str(exc)})

    def log_message(self, format, *args):
        super().log_message(format, *args)


def main():
    connect_db().close()
    server = ThreadingHTTPServer(("127.0.0.1", 8081), CRMHandler)
    print("CRM app: http://127.0.0.1:8081")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
