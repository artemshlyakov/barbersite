"""Exercise the RU/EN booking dialog with deterministic API responses.

Run against a local static server using HABIB_PREVIEW_URL; requests are intercepted.
"""
import os
import shutil
from urllib.parse import urljoin, urlparse

from playwright.sync_api import expect, sync_playwright

from rpc_fixture import ANON_KEY, RPC_ORIGIN, configure


def run(page, base, language):
    key = ANON_KEY if language else ""
    submissions = []
    flags = {"error": True, "slots": "available"}
    service = dict(id=1, name_ru="Стрижка", name_en="Haircut", active=True,
                   price=1000, minutes=30, description_ru="", description_en="")
    def respond(route):
        request = route.request
        url = urlparse(request.url)
        path = url.path
        assert request.method == "POST"
        assert request.headers.get("apikey") == (key or None)
        assert "authorization" not in request.headers
        if path.endswith("/habib_services"):
            return route.fulfill(json=[service])
        if path.endswith("/habib_slots"):
            day = request.post_data_json["day"]
            if flags["slots"] == "error":
                return route.fulfill(status=503, json={"message": "database_unavailable"})
            return route.fulfill(json=[] if flags["slots"] == "closed" else [{"starts_at": day + "T13:00:00+03:00"}])
        if path.endswith("/habib_reserve"):
            submissions.append(request.post_data_json)
            if flags["error"]:
                return route.fulfill(status=503, json={"code": "PGRST000", "message": "database_unavailable"})
            return route.fulfill(json={"id": 123})
        raise ValueError(path)

    configure(page, key)
    page.route(RPC_ORIGIN + "/rest/v1/rpc/**", respond)
    page.goto(urljoin(base, language), wait_until="domcontentloaded")
    expect(page.locator("#booking-prices")).to_contain_text(service["name_en" if language else "name_ru"])
    page.locator("#price [data-booking]").click()
    dialog = page.get_by_role("dialog")
    expect(dialog.locator(".bk-times button")).to_have_count(0)
    dialog.locator('[name="service"]').select_option("1")
    expect(dialog.locator(".bk-times button")).to_have_count(35)
    expect(dialog.locator(".bk-times button:disabled")).to_have_count(34)
    expect(dialog.locator(".bk-times button").first).to_have_text("10:00")
    expect(dialog.locator(".bk-times button").last).to_have_text("18:30")
    flags["slots"] = "closed"
    dialog.locator('[name="service"]').select_option("")
    expect(dialog.locator(".bk-times button")).to_have_count(0)
    dialog.locator('[name="service"]').select_option("1")
    expect(dialog.locator(".bk-times button:disabled")).to_have_count(35)
    expect(dialog.locator(".bk-times button:enabled")).to_have_count(0)
    flags["slots"] = "error"
    dialog.locator('[name="service"]').select_option("")
    dialog.locator('[name="service"]').select_option("1")
    expect(dialog.locator(".bk-times button")).to_have_count(0)
    expect(dialog.locator("[data-slots]")).to_contain_text("Could not" if language else "Не удалось")
    flags["slots"] = "available"
    dialog.locator('[name="service"]').select_option("")
    dialog.locator('[name="service"]').select_option("1")
    dialog.locator(".bk-times button:enabled").first.click()
    dialog.locator('[name="name"]').fill("QA")
    dialog.locator('[name="phone"]').fill("123")
    submit = dialog.locator('button[type="submit"]')
    submit.click()
    expect(dialog.locator('[name="phone"]')).to_be_focused()
    assert not submissions
    dialog.locator('[name="phone"]').fill("+1 202 555 0142")
    submit.click()
    expect(dialog.locator("[data-result]")).to_contain_text("confirm" if language else "не получено")
    expect(dialog.locator("form")).to_be_visible()
    assert len(submissions) == 1
    flags["error"] = False
    submit.click()
    expect(dialog.locator("[data-result]")).to_contain_text("Request received" if language else "Заявка получена")
    assert len(submissions) == 2 and submissions[0] == submissions[1]
    assert submissions[1]["phone"] == "+12025550142" and submissions[1]["token"]
    expect(dialog.locator("form")).not_to_be_visible()
    print(f"{language or 'ru'}: service, date/time, validation, 503 recovery, idempotent retry, confirmed success OK")


def main():
    base = os.environ.get("HABIB_PREVIEW_URL","http://localhost:4173/").rstrip("/") + "/"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        for language, width in [("", 390), ("en/", 1440)]:
            page = browser.new_page(viewport={"width":width, "height":820}, reduced_motion="reduce")
            page.clock.install(time="2026-12-03T06:00:00Z")
            run(page, base, language)
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
