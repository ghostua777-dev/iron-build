"""Фітинг здвоєний: категорія «Комплектуючі для контейнерів», вкладка «В наявності», картка, вікно товару (8 фото),
кошик і текст замовлення. Запит замовлення перехоплюється — на сервер не йде."""
import asyncio, json, re, os
from playwright.async_api import async_playwright
BASE = os.environ.get('BASE', 'http://127.0.0.1:8767'); EP = 'https://ensxnbmrcxgalvjwwzbf.supabase.co/functions/v1/site-lead'
OUT = os.environ.get('SHOTS', '/tmp/shoptest')


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('CHROME') or None, headless=True, args=['--no-proxy-server'])
        ctx = await b.new_context(viewport={'width': 1366, 'height': 900}); page = await ctx.new_page()
        errs = []; page.on('pageerror', lambda e: errs.append(str(e)))
        bad = []; page.on('response', lambda r: bad.append(r.url) if r.status >= 400 and '/shop/img/' in r.url else None)
        posted = {}

        async def handle(route):
            posted['body'] = route.request.post_data_buffer.decode('utf-8', 'replace')
            await route.fulfill(status=201, content_type='application/json', body=json.dumps({'ok': True, 'num': 'IS-TEST-7'}), headers={'access-control-allow-origin': '*'})
        await page.route(EP, handle); await page.route('**/*googletagmanager*/**', lambda r: r.abort())
        t = lambda s: page.eval_on_selector(s, 'e=>e.innerText.replace(/\\n+/g," | ")')
        await page.goto(BASE + '/shop?cat=containers' + os.environ.get('FIT_TAB', ''), wait_until='networkidle'); await page.wait_for_selector('.product-card')
        print('cats:', await t('#shop-cats'), '| stock tab:', await page.get_attribute('#tab-stock', 'aria-selected'), '| order tab:', await page.get_attribute('#tab-order', 'aria-selected'))
        print('cards:', await page.locator('.product-card').count(), '| fitting card:', await t('#card-fitting-twin .pc-body'))
        print('fitting img:', await page.get_attribute('#card-fitting-twin img', 'src'))
        await page.click('#card-fitting-twin .pc-actions [data-open-product]'); await page.wait_for_selector('#product-dialog[open]'); await page.wait_for_timeout(500)
        src = lambda: page.eval_on_selector_all('#pd-track img', 'es=>es.map(e=>e.getAttribute("src").split("/").pop())')
        imgs = await src()
        print('DIALOG price:', await t('#pd-price'), '| stock:', await t('#pd-stock'), '| colors:', await t('#pd-colors'))
        print('DIALOG imgs:', len(imgs), imgs)
        await page.screenshot(path=f'{OUT}/fit_dialog.png')
        await page.click('#pd-add'); await page.wait_for_timeout(200)
        await page.click('#pd-added [data-open-cart]'); await page.wait_for_selector('#cart-dialog[open]')
        print('CART:', await t('#cart-items'))
        await page.fill('#co-name', 'Тест'); await page.fill('#co-phone', '+380501234567'); await page.fill('#co-city', 'Черкаси'); await page.fill('#co-branch', '1')
        await page.wait_for_timeout(3200); await page.click('#co-submit'); await page.wait_for_selector('#order-done:not([hidden])', timeout=8000)
        m = re.search(r'name="comment"\r\n\r\n(.*?)\r\n--', posted.get('body', ''), re.S); print('COMMENT:\n' + (m.group(1) if m else '-'))
        # телефон: сторінка не ширша за екран, вікно товару відкривається
        ph = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True); m2 = await ph.new_page()
        m2.on('pageerror', lambda e: errs.append('mobile: ' + str(e)))
        await m2.goto(BASE + '/shop?cat=containers' + os.environ.get('FIT_TAB', ''), wait_until='networkidle'); await m2.wait_for_selector('.product-card')
        print('mobile scrollWidth:', await m2.evaluate('document.documentElement.scrollWidth'))
        await m2.locator('#card-fitting-twin').scroll_into_view_if_needed(); await m2.screenshot(path=f'{OUT}/fit_mobile_card.png')
        await m2.click('#card-fitting-twin .pc-actions [data-open-product]'); await m2.wait_for_selector('#product-dialog[open]'); await m2.wait_for_timeout(500)
        await m2.screenshot(path=f'{OUT}/fit_mobile_dialog.png')
        print('missing images:', bad)
        print('errors:', errs)
        await b.close()
asyncio.run(main())
