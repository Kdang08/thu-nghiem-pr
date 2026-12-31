import os
import tempfile

import server


def setup_module():
    server.DB_FILE = tempfile.NamedTemporaryFile(suffix=".sqlite3", delete=False).name
    server.connect_db().close()


def teardown_module():
    import gc
    gc.collect()
    if os.path.exists(server.DB_FILE):
        os.unlink(server.DB_FILE)


def test_customer_insert_and_report():
    with server.connect_db() as db:
        customer_id = server.insert_row(
            db,
            "customers",
            {"name": "Nguyen An", "company": "An Corp", "email": "an@example.com", "status": "Lead"},
        )
        deal_id = server.insert_row(
            db,
            "deals",
            {"customer_id": customer_id, "title": "Annual contract", "value": 500000, "stage": "Proposal"},
        )
        assert customer_id > 0
        assert deal_id > 0
        customers = server.get_collection(db, "customers")
        report = server.report(db)

    assert customers[0]["name"] == "Nguyen An"
    assert report["customers"] == 1
    assert report["deals"] == 1
    assert report["pipeline_value"] == 500000


def test_unknown_collection_is_rejected():
    with server.connect_db() as db:
        try:
            server.get_collection(db, "secrets")
        except ValueError as exc:
            assert "Unknown collection" in str(exc)
        else:
            raise AssertionError("Unknown collection should be rejected")
