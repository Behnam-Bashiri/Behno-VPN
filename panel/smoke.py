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
            action=action, csrf="test", page="users", name="989120000000",
            gb=gb, phone="09120000000", days=3, verify=verify))
        assert response.status_code in (200,302)
        assert client.get("/?p=users", base_url=url).status_code == 200
        assert client.get("/api/stats?view=users", base_url=url).status_code == 200
        return [u["quota_gb"] for u in core.users().values()]

    assert submit("create", 5) == [5]
    assert submit("create", 6) == [5]
    assert submit("edit", 9) == [9]
    import re
    data = dict(action="mobile", csrf="test", page="users", name="989120000000",phone="09120000000")
    issued = client.post("/do",base_url=url,data=data)
    assert issued.status_code == 200
    secret = re.findall('readonly dir="ltr" value="([^"]+)"',issued.text)[-1]
    assert len(secret)>=16
    public = web.app.test_client()
    def login(password):
        return public.post("/api/mobile/login", base_url=url,
                           json=dict(phone="+989120000000", password=password))
    assert login("wrong").status_code == 401
    response = login(secret)
    assert response.status_code == 200 and response.json["username"] == "989120000000"
    assert "no-store" in response.headers["Cache-Control"]
    assert public.get("/?p=users", base_url=url).status_code == 302
    assert submit("toggle", 0) == [9]
    assert login(secret).status_code == 401
    assert submit("toggle", 0) == [9]
    import bot
    from unittest.mock import patch
    bot.token = "test-token"
    core.put("token", bot.token)
    with core.db() as db:
        db.execute("INSERT INTO owners VALUES(?,?)", ("989120000000", "123"))
    with patch.object(bot, "api") as api, patch.object(bot.requests, "post") as post:
        bot.dispatch("123", text="/apps")
        assert "Behno-VPN.apk" in str(api.call_args)
        bot.dispatch("123", cb="my:989120000000")
        assert "profiles:989120000000" in str(api.call_args)
        bot.dispatch("456", cb="file:989120000000:wireguard")
        post.assert_not_called()
        with patch.object(bot.mobile, "profiles", return_value={
                "wireguard":"test", "vless":"test", "openvpn":"test", "trojan":"test"}):
            for kind in ("wireguard","vless","trojan","openvpn"):
                bot.dispatch("123", cb="file:989120000000:"+kind)
                assert kind in post.call_args.kwargs['files']['document'][0]
        bot.dispatch("123", cb="contact:989120000000")
        bot.handle_contact("123", dict(user_id=456,phone_number="989120000000"))
        assert login(secret).status_code == 200
        bot.handle_contact("123", dict(user_id=123,phone_number="989120000000"))
        assert login(secret).status_code == 401
    assert submit("delete", 0, "wrong") == [9]
    assert submit("delete", 0, "989120000000") == []
    assert login(secret).status_code == 401
    print("Account lifecycle passed")
