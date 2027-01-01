"""Isolated panel lifecycle smoke test. Run as a standalone process."""
import os
import tempfile
import time
from pathlib import Path

with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(PANEL_DATA=tmp, BRIDGE_DATA=tmp, BRIDGE_HOST="example.com")
    Path(tmp, "key").write_bytes(os.urandom(32))
    Path(tmp, "bridge_server.json").write_text('{"users":[]}')
    import core
    import web

    web.app.testing = True
    core.put("version", "test")
    client = web.app.test_client()
    url = "https://localhost"
    with client.session_transaction(base_url=url) as session:
        session.update(user="test", csrf="test", signed_at=time.time())

    def submit(action, gb, verify=""):
        response = client.post("/do", base_url=url, data=dict(
            action=action, csrf="test", page="users", name="qa_test",
            gb=gb, days=3, verify=verify))
        assert response.status_code == 302
        assert client.get("/?p=users", base_url=url).status_code == 200
        assert client.get("/api/stats?view=users", base_url=url).status_code == 200
        return [u["quota_gb"] for u in core.users().values()]

    assert submit("create", 5) == [5]
    assert submit("create", 6) == [5]
    assert submit("edit", 9) == [9]
    assert submit("delete", 0, "wrong") == [9]
    assert submit("delete", 0, "qa_test") == []
    print("Account lifecycle passed")
