"""Exercise account dialogs in Chromium against an isolated Flask test client."""
import os
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as driver:
    os.environ.update(PANEL_DATA=tmp, BRIDGE_DATA=tmp, BRIDGE_HOST="example.org")
    Path(tmp, "key").write_bytes(os.urandom(32))
    Path(tmp, "bridge_server.json").write_text('{"users":[]}')
    import core
    import web
    web.app.testing = True
    core.put("version", "test")
    base = "https://panel.test"
    client = web.app.test_client()
    with client.session_transaction(base_url=base) as s:
        s.update(user="test", csrf="test", signed_at=time.time())

    def local(route):
        r = route.request
        url = urlsplit(r.url)
        if url.hostname != "panel.test":
            return route.abort()
        if url.path.startswith("/qr/"):
            return route.fulfill(status=204)
        resp = client.open(r.url, method=r.method, data=r.post_data_buffer,
                           content_type=r.headers.get("content-type"))
        headers = {k:v for k,v in resp.headers.items() if k.lower() in ("content-type","location")}
        route.fulfill(status=resp.status_code, headers=headers, body=resp.data)

    browser = driver.chromium.launch(channel="chrome")
    for width in (360, 1280):
        page = browser.new_page(viewport=dict(width=width, height=640))
        page.set_default_timeout(5000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/*", local)
        page.goto(base+"/?p=users")
        page.locator('[data-open=create]').click()
        expect(page.locator("#create")).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.locator("#create")).to_be_hidden()
        page.locator('[data-open=create]').click()
        for name, value in dict(phone=f"0912000{width:04d}", gb="8", days="30").items():
            page.locator(f'#create [name={name}]').fill(value)
        page.locator("#create form button").click()
        expect(page.locator(".credentials input")).to_have_count(3)
        page.locator(".credentials a").click()
        for key in ("edit1","qr1","edit1"):
            page.locator(f'[data-open={key}]').click()
            modal = page.locator("#"+key)
            expect(modal).to_be_visible()
            if key == "edit1":
                modal.locator("summary").last.click()
                modal.locator("[name=verify]").scroll_into_view_if_needed()
            assert modal.evaluate("d => d.scrollWidth <= d.clientWidth + 1")
            modal.locator(".close").click()
            expect(modal).to_be_hidden()
        assert not errors, errors
        page.close()
    browser.close()
