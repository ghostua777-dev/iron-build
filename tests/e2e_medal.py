# Медальниця: категорія «Декор з металу», картка (колір + «10 на вибір»), вибір малюнка міняє фото,
# кошик і текст замовлення з кодом малюнка. Запит до site-lead перехоплюється й на сервер не йде.
import asyncio, json, re, os
from playwright.async_api import async_playwright
BASE = os.environ.get('BASE', 'http://127.0.0.1:8767'); EP = 'https://ensxnbmrcxgalvjwwzbf.supabase.co/functions/v1/site-lead'
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('CHROME') or None, headless=True, args=['--no-proxy-server'])
        ctx = await b.new_context(viewport={'width': 1366, 'height': 900}); page = await ctx.new_page()
        errs = []; page.on('pageerror', lambda e: errs.append(str(e)))
        posted = {}
        async def handle(route):
            posted['body'] = route.request.post_data_buffer.decode('utf-8', 'replace')
            await route.fulfill(status=201, content_type='application/json', body=json.dumps({'ok': True, 'num': 'IS-TEST-9'}), headers={'access-control-allow-origin': '*'})
        await page.route(EP, handle); await page.route('**/*googletagmanager*/**', lambda r: r.abort())
        t = lambda s: page.eval_on_selector(s, 'e=>e.innerText.replace(/\\n+/g," | ")')
        await page.goto(BASE + '/shop?cat=decor', wait_until='networkidle'); await page.wait_for_selector('.product-card')
        print('cats:', await t('#shop-cats'), '| cards:', await page.locator('.product-card').count())
        print('card:', await t('#card-medal-hanger .pc-body'))
        print('card img:', (await page.get_attribute('#card-medal-hanger img', 'src')).split('/')[-1])
        await page.click('#card-medal-hanger .pc-actions [data-open-product]'); await page.wait_for_selector('#product-dialog[open]'); await page.wait_for_timeout(300)
        print('legend:', await t('#pd-variants-title'), '| chips:', await page.locator('#pd-variants .chip').count(), '| price:', await t('#pd-price'), '| stock:', await t('#pd-stock'))
        imgs = lambda: page.eval_on_selector_all('#pd-track img', 'es=>es.map(e=>e.getAttribute("src").split("/").pop())')
        print('imgs md-01:', await imgs())
        await page.click('#pd-variants .chip:has-text("Сила в мені")'); await page.wait_for_timeout(300)
        print('imgs after «Сила в мені»:', await imgs())
        await page.click('#pd-add'); await page.wait_for_timeout(200)
        await page.click('#pd-added [data-open-cart]'); await page.wait_for_selector('#cart-dialog[open]')
        print('cart:', await t('#cart-items'))
        await page.fill('#co-name', 'Тест'); await page.fill('#co-phone', '+380501234567'); await page.fill('#co-city', 'Черкаси'); await page.fill('#co-branch', '1')
        await page.wait_for_timeout(3200); await page.click('#co-submit'); await page.wait_for_selector('#order-done:not([hidden])', timeout=8000)
        m = re.search(r'name="comment"\r\n\r\n(.*?)\r\n--', posted.get('body', ''), re.S); print('order text:\n' + (m.group(1) if m else '-'))
        mp = await (await b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)).new_page()
        await mp.route('**/*googletagmanager*/**', lambda r: r.abort())
        await mp.goto(BASE + '/shop?cat=decor#medal-hanger', wait_until='networkidle'); await mp.wait_for_selector('#product-dialog[open]'); await mp.wait_for_timeout(300)
        print('mobile scrollWidth', await mp.evaluate('document.documentElement.scrollWidth'))
        await mp.screenshot(path='/tmp/shoptest/medal_mobile.png')
        print('errors:', errs)
        await b.close()
asyncio.run(main())
