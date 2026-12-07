"""Збільшення фото — лише у вікні виробу (рішення власника 07.12.2026).
Каталог: наведення миші на фото картки нічого не збільшує, курсор — «рука», клік відкриває виріб.
Вікно виробу: миша — збільшення під курсором, поза фото — назад; телефон: торкання вмикає й вимикає збільшення."""
import asyncio, os
from playwright.async_api import async_playwright
BASE = os.environ.get('BASE', 'http://127.0.0.1:8767')
OUT = os.environ.get('SHOTS', '/tmp/shoptest')
CARD = '#card-rack-007p'


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('CHROME') or None, headless=True, args=['--no-proxy-server'])
        errs = []
        # --- комп'ютер, миша ---
        ctx = await b.new_context(viewport={'width': 1366, 'height': 900}); page = await ctx.new_page()
        page.on('pageerror', lambda e: errs.append(str(e)))
        await page.route('**/*googletagmanager*/**', lambda r: r.abort())
        await page.goto(BASE + '/shop#order', wait_until='networkidle'); await page.wait_for_selector(CARD)
        media = page.locator(f'{CARD} .pc-media'); await media.scroll_into_view_if_needed()
        bx = await media.bounding_box()
        for dx, dy in ((.5, .5), (.3, .4), (.7, .6)):
            await page.mouse.move(bx['x'] + bx['width'] * dx, bx['y'] + bx['height'] * dy); await page.wait_for_timeout(120)
        st = await page.eval_on_selector(f'{CARD} .pc-media', 'e=>{const i=e.querySelector("img");return {inline:i.style.transform,computed:getComputedStyle(i).transform,cursor:getComputedStyle(e).cursor,zoom:e.classList.contains("is-zoom"),full:i.hasAttribute("data-full")}}')
        print('catalog hover:', st)
        await page.screenshot(path=f'{OUT}/zoom_catalog_hover.png')
        await media.click(); await page.wait_for_selector('#product-dialog[open]'); await page.wait_for_timeout(500)
        print('click on card photo -> dialog open:', await page.is_visible('#product-dialog[open]'), '| title:', await page.inner_text('#pd-title'))
        fig = page.locator('#pd-track figure').first; fb = await fig.bounding_box()
        await page.mouse.move(fb['x'] + fb['width'] * .45, fb['y'] + fb['height'] * .55); await page.wait_for_timeout(250)
        z = await page.eval_on_selector('#pd-track figure', 'e=>({inline:e.querySelector("img").style.transform,zoom:e.classList.contains("is-zoom"),cursor:getComputedStyle(e).cursor})')
        print('dialog hover:', z)
        await page.screenshot(path=f'{OUT}/zoom_dialog_hover.png')
        tb = await page.locator('#pd-title').bounding_box()
        await page.mouse.move(tb['x'] + 20, tb['y'] + 10); await page.wait_for_timeout(200)
        print('dialog mouse away:', await page.eval_on_selector('#pd-track figure', 'e=>({inline:e.querySelector("img").style.transform,zoom:e.classList.contains("is-zoom")})'))
        # --- телефон, дотик ---
        ph = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True); m = await ph.new_page()
        m.on('pageerror', lambda e: errs.append('mobile: ' + str(e)))
        await m.route('**/*googletagmanager*/**', lambda r: r.abort())
        await m.goto(BASE + '/shop#order', wait_until='networkidle'); await m.wait_for_selector(CARD)
        await m.locator(f'{CARD} .pc-media').scroll_into_view_if_needed()
        await m.tap(f'{CARD} .pc-media'); await m.wait_for_selector('#product-dialog[open]'); await m.wait_for_timeout(500)
        print('mobile: tap on card photo -> dialog open:', await m.is_visible('#product-dialog[open]'),
              '| card zoom:', await m.eval_on_selector(f'{CARD} .pc-media', 'e=>e.classList.contains("is-zoom")'))
        await m.tap('#pd-track figure:first-child'); await m.wait_for_timeout(250)
        print('mobile: tap on dialog photo -> zoom:', await m.eval_on_selector('#pd-track figure', 'e=>e.classList.contains("is-zoom")'))
        await m.screenshot(path=f'{OUT}/zoom_mobile_dialog.png')
        await m.tap('#pd-track figure:first-child'); await m.wait_for_timeout(250)
        print('mobile: second tap -> zoom:', await m.eval_on_selector('#pd-track figure', 'e=>e.classList.contains("is-zoom")'))
        print('mobile scrollWidth:', await m.evaluate('document.documentElement.scrollWidth'))
        print('errors:', errs)
        await b.close()
asyncio.run(main())
