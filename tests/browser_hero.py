"""Guard against a mobile hero photograph ending above the headline.

Uses a fixture API and performs no live writes.
Run HABIB_PREVIEW_URL=http://localhost:4431 python tests/browser_hero.py.
"""
import os
import shutil
from urllib.parse import urljoin

from playwright.sync_api import expect, sync_playwright

from rpc_fixture import RPC_ORIGIN, configure


def check_hero(page):
    boxes = page.locator(".hero").evaluate("""hero => {
      const box = e => {
        const r = e.getBoundingClientRect();
        return {left:r.left, right:r.right, top:r.top, bottom:r.bottom};
      };
      return {
        hero:box(hero), photo:box(hero.querySelector('.hero-photo')),
        shade:box(hero.querySelector('.hero-shade')),
        copy:box(hero.querySelector('.hero-copy')),
        footer:box(hero.querySelector('.hero-footer')),
        fit:getComputedStyle(hero.querySelector('.hero-photo')).objectFit,
        width:document.documentElement.scrollWidth, viewport:innerWidth
      };
    }""")
    hero = boxes["hero"]
    for name in ("photo", "shade"):
        layer = boxes[name]
        assert layer["left"] <= hero["left"] + 1 and layer["right"] >= hero["right"] - 1, boxes
        assert layer["top"] <= hero["top"] + 1 and layer["bottom"] >= hero["bottom"] - 1, boxes
    assert boxes["fit"] == "cover", boxes
    assert boxes["copy"]["bottom"] <= boxes["footer"]["top"] + 1, boxes
    assert boxes["width"] <= boxes["viewport"] + 1, boxes


def main():
    base = os.environ.get("HABIB_PREVIEW_URL", "http://localhost:4431/").rstrip("/") + "/"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        page = browser.new_page(reduced_motion="reduce")
        configure(page)
        page.route(RPC_ORIGIN + "/**", lambda route: route.fulfill(json=[]))
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        for width in (320, 390, 402, 430, 650, 768, 1440):
            for height in (568, 844, 932):
                page.set_viewport_size({"width":width, "height":height})
                for language in ("", "en/"):
                    page.goto(urljoin(base, language), wait_until="domcontentloaded")
                    page.locator(".hero-photo").evaluate("image => image.decode()")
                    page.evaluate("document.fonts.ready")
                    check_hero(page)
                    if width <= 850:
                        page.locator(".menu-toggle").click()
                        expect(page.locator(".nav")).to_be_visible()
                        page.locator(".menu-toggle").click()
                        expect(page.locator(".nav")).not_to_be_visible()
                    trigger = page.locator("#price [data-booking]")
                    trigger.click()
                    expect(page.locator("dialog[open]")).to_be_visible()
                    assert page.locator("dialog[open]").evaluate("e => e.scrollWidth <= e.clientWidth+1")
                    page.keyboard.press("Escape")
                    expect(trigger).to_be_focused()
                print(f"{width}×{height}: RU/EN full hero cover, content, menu and booking OK")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    main()
