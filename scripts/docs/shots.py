"""Screenshots of the demo site for report section 5.1.

usage: shots.py [OUT_DIR]   (starts its own demo server on a free port; needs Playwright)
"""
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from deadline_engine.web import create_server  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "docs" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)

server = create_server(None, 0)
threading.Thread(target=server.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{server.server_address[1]}"


def scenario(page, label, confirm=True):
    page.goto(BASE + "/?demo")
    page.get_by_role("button", name=label).click()
    if confirm:
        page.check("#confirmed")


def hide_demo(page):
    page.evaluate("const d = document.getElementById('demo'); if (d) d.hidden = true")


def snap(page, name, full=True):
    hide_demo(page)
    page.wait_for_timeout(300)
    page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
    print("saved", name)


with sync_playwright() as p:
    browser = p.chromium.launch()
    ctx = browser.new_context(viewport={"width": 1200, "height": 900}, device_scale_factor=1.5, locale="tr-TR")
    page = ctx.new_page()

    page.goto(BASE + "/")
    snap(page, "01_okuma_ayari")

    scenario(page, "T-07 İstinaf + adli tatil")
    snap(page, "02_bilgileri_dogrula")
    page.get_by_role("button", name="Son günü hesapla").click()
    page.wait_for_selector("#step3:not([hidden])")
    snap(page, "03_sonuc_istinaf_adli_tatil")

    scenario(page, "T-01 Ödeme emri")
    page.fill("#today", "2026-12-10")
    page.get_by_role("button", name="Son günü hesapla").click()
    page.wait_for_selector("#step3:not([hidden])")
    snap(page, "04_sonuc_sure_yaklasiyor")

    scenario(page, "T-21 Tebliğ tarihi yok")
    page.get_by_role("button", name="Son günü hesapla").click()
    page.wait_for_selector("#step3:not([hidden])")
    snap(page, "05_eksik_tarih")

    scenario(page, "T-30 Süre geçmiş")
    page.get_by_role("button", name="Son günü hesapla").click()
    page.wait_for_selector("#step3:not([hidden])")
    snap(page, "06_sure_gecmis_yonlendirme")

    page.goto(BASE + "/adli-yardim")
    snap(page, "07_adli_yardim")

    # 60+ age range -> very large text, plus high contrast.
    page.goto(BASE + "/")
    page.evaluate("localStorage.clear()")
    page.goto(BASE + "/")
    page.get_by_text("60 ve üzeri").click()
    page.get_by_text("Yüksek kontrast (siyah zemin, sarı yazı)").click()
    snap(page, "08_buyuk_yazi_yuksek_kontrast", full=False)
    page.evaluate("localStorage.clear()")

    mob = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="tr-TR")
    m = mob.new_page()
    m.goto(BASE + "/?demo")
    m.get_by_role("button", name="T-03 Kambiyo + yılbaşı").click()
    m.check("#confirmed")
    m.get_by_role("button", name="Son günü hesapla").click()
    m.wait_for_selector("#step3:not([hidden])")
    m.evaluate("document.getElementById('demo').hidden = true; window.scrollTo(0, 0)")
    m.wait_for_timeout(300)
    m.screenshot(path=str(OUT / "09_mobil_kambiyo.png"), full_page=False)
    print("saved 09_mobil_kambiyo")
    browser.close()

server.shutdown()
server.server_close()
