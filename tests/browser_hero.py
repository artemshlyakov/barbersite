"""Guard the complete source photo, mobile transparent header and unmasked image.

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
        return {left:r.left, right:r.right, top:r.top, bottom:r.bottom,
          width:r.width, height:r.height};
      };
      const photo=hero.querySelector('.hero-photo');
      return {
        hero:box(hero), photo:box(photo),
        copy:box(hero.querySelector('.hero-copy')),
        footer:box(hero.querySelector('.hero-footer')),
        header:box(document.querySelector('.site-header')),
        fit:getComputedStyle(photo).objectFit,
        mobile:matchMedia('(max-width:850px)').matches,
        mask:getComputedStyle(photo).maskImage,
        shade:getComputedStyle(hero.querySelector('.hero-shade')).display,
        headerColor:getComputedStyle(document.querySelector('.site-header')).backgroundColor,
        ratio:photo.naturalWidth/photo.naturalHeight,
        width:document.documentElement.scrollWidth, viewport:innerWidth
      };
    }""")
    hero, photo = boxes["hero"], boxes["photo"]
    assert boxes["fit"] == "contain" and boxes["mask"] == "none", boxes
    assert abs(photo["width"] / photo["height"] - boxes["ratio"]) < .01, boxes
    assert photo["left"] >= hero["left"] - 1 and photo["right"] <= hero["right"] + 1, boxes
    assert photo["top"] >= hero["top"] - 1 and photo["bottom"] <= hero["bottom"] + 1, boxes
    if boxes["mobile"]:
        assert abs(photo["width"] - hero["width"]) <= 1, boxes
        assert abs(photo["top"] - hero["top"]) <= 1, boxes
        assert 24 <= boxes["copy"]["top"] - photo["bottom"] <= 28, boxes
        assert boxes["shade"] == "none", boxes
        assert boxes["header"]["top"] == photo["top"], boxes
        assert boxes["headerColor"] == "rgba(0, 0, 0, 0)", boxes
    else:
        assert abs(photo["width"] - min(hero["width"] / 2, 960)) <= 1, boxes
    assert boxes["copy"]["bottom"] <= boxes["footer"]["top"] + 1, boxes
    assert boxes["width"] <= boxes["viewport"] + 1, boxes


def main():
    base = os.environ.get("HABIB_PREVIEW_URL", "http://localhost:4431/").rstrip("/") + "/"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        errors = []
        for width in (320, 390, 402, 650, 768, 1024, 1440, 1920):
            for height in (568, 844, 932):
                page = browser.new_page(viewport={"width":width, "height":height}, reduced_motion="reduce")
                configure(page)
                page.route(RPC_ORIGIN + "/**", lambda route: route.fulfill(json=[]))
                page.on("pageerror", lambda error: errors.append(str(error)))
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
                page.close()
                print(f"{width}×{height}: RU/EN complete photograph, content, menu and booking OK")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    main()
