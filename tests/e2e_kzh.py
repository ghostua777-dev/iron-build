"""Секція пішохідного огородження Кожух під генератор КЖ: вкладка «Під замовлення», своя категорія (id — з products.json),
вікно товару (5 фото: загальний вигляд, майданчик, фасад, ззаду, габарити), кошик і текст замовлення.
Запит замовлення перехоплюється — на сервер не йде."""
import asyncio, json, re, os
from playwright.async_api import async_playwright
BASE = os.environ.get('BASE', 'http://127.0.0.1:8767'); EP = 'https://ensxnbmrcxgalvjwwzbf.supabase.co/functions/v1/site-lead'
OUT = os.environ.get('SHOTS', '/tmp/shoptest')
PID = 'gen-cover-kzh'
VIEWS = ['hero', 'wall', 'sizes']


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
            await route.fulfill(status=201, content_type='application/json', body=json.dumps({'ok': True, 'num': 'IS-TEST-11'}), headers={'access-control-allow-origin': '*'})
        await page.route(EP, handle); await page.route('**/*googletagmanager*/**', lambda r: r.abort())
        data = await (await page.request.get(BASE + '/shop/products.json')).json()
        prod = next(x for x in data['products'] if x['id'] == PID)
        cat = prod['category']; label = next(c['label'] for c in data['categories'] if c['id'] == cat)
        print('category:', cat, label, '| price:', prod['variants'][0]['price'], '| lead:', prod['availability']['leadTime'])
        t = lambda s: page.eval_on_selector(s, 'e=>e.innerText.replace(/\\n+/g," | ")')
        await page.goto(BASE + f'/shop?cat={cat}#order', wait_until='networkidle'); await page.wait_for_selector('.product-card')
        print('cats:', await t('#shop-cats'), '| tab order:', await page.get_attribute('#tab-order', 'aria-selected'))
        ids = await page.eval_on_selector_all('.product-card', 'es=>es.map(e=>e.id)')
        print('cards:', len(ids), ids)
        print('card:', await t(f'#card-{PID} .pc-body'))
        print('card img:', await page.get_attribute(f'#card-{PID} img', 'src'))
        await page.locator(f'#card-{PID}').scroll_into_view_if_needed(); await page.screenshot(path=f'{OUT}/kzh_cards.png')
        # «Усі категорії»: виріб є й там, кнопка категорії з лічильником
        await page.click('#shop-cats [data-cat=all]'); await page.wait_for_timeout(300)
        print('all cats:', await t('#shop-cats'), '| in all:', await page.locator(f'#card-{PID}').count())
        await page.click(f'#shop-cats [data-cat={cat}]'); await page.wait_for_timeout(300)
        await page.click(f'#card-{PID} .pc-actions [data-open-product]'); await page.wait_for_selector('#product-dialog[open]'); await page.wait_for_timeout(500)
        src = lambda: page.eval_on_selector_all('#pd-track img', 'es=>es.map(e=>e.getAttribute("src").split("/").pop())')
        imgs = await src()
        print('DIALOG title:', await t('#pd-title'), '| price:', await t('#pd-price'), '| stock:', await t('#pd-stock'), '| colors:', await t('#pd-colors'))
        print('DIALOG imgs:', len(imgs), imgs)
        assert [re.sub(r'^gen-cover-kzh-grey-|(-sm)?\.webp.*$', '', x) for x in imgs] == VIEWS, imgs
        print('DIALOG alts:', await page.eval_on_selector_all('#pd-track img', 'es=>es.map(e=>e.alt)'))
        await page.screenshot(path=f'{OUT}/kzh_dialog.png')
        # вибір типорозміру міняє ціну
        prices = {}
        for v in prod['variants']:
            await page.check(f'#pd-variants input[value={v["id"]}]', force=True); await page.wait_for_timeout(200)
            prices[v['id']] = await t('#pd-price'); print('size', v['id'], '→', prices[v['id']])
            assert f"{v['price']:,}".replace(',', ' ') in prices[v['id']].replace('\u00a0', ' ').replace('\u202f', ' '), prices
        assert len(set(prices.values())) == 3, prices
        await page.screenshot(path=f'{OUT}/kzh_dialog_kzh10.png')
        await page.click('#pd-add'); await page.wait_for_timeout(200)
        await page.click('#pd-added [data-open-cart]'); await page.wait_for_selector('#cart-dialog[open]')
        print('CART:', await t('#cart-items'))
        await page.fill('#co-name', 'Тест'); await page.fill('#co-phone', '+380501234567'); await page.fill('#co-city', 'Черкаси'); await page.fill('#co-branch', '1')
        await page.wait_for_timeout(3200); await page.click('#co-submit'); await page.wait_for_selector('#order-done:not([hidden])', timeout=8000)
        m = re.search(r'name="comment"\r\n\r\n(.*?)\r\n--', posted.get('body', ''), re.S); print('COMMENT:\n' + (m.group(1) if m else '-'))
        # повний текст вікна товару — для звірки з КД (нова сторінка: у старій лишилося вікно «Замовлення прийнято»)
        page = await ctx.new_page(); page.on('pageerror', lambda e: errs.append(str(e)))
        await page.goto(BASE + f'/shop?cat={cat}#order', wait_until='networkidle'); await page.wait_for_selector('.product-card')
        await page.click(f'#card-{PID} .pc-actions [data-open-product]'); await page.wait_for_selector('#product-dialog[open]'); await page.wait_for_timeout(400)
        print('DIALOG TEXT:\n' + await page.eval_on_selector('#product-dialog', 'e=>e.innerText'))
        # телефон: сторінка не ширша за екран, вікно товару відкривається
        ph = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True); m2 = await ph.new_page()
        m2.on('pageerror', lambda e: errs.append('mobile: ' + str(e)))
        await m2.goto(BASE + f'/shop?cat={cat}#order', wait_until='networkidle'); await m2.wait_for_selector('.product-card')
        print('mobile scrollWidth:', await m2.evaluate('document.documentElement.scrollWidth'))
        await m2.locator(f'#card-{PID}').scroll_into_view_if_needed(); await m2.screenshot(path=f'{OUT}/kzh_mobile_card.png')
        await m2.click(f'#card-{PID} .pc-actions [data-open-product]'); await m2.wait_for_selector('#product-dialog[open]'); await m2.wait_for_timeout(500)
        print('mobile dialog scrollWidth:', await m2.eval_on_selector('#product-dialog', 'e=>e.scrollWidth'), '/', await m2.eval_on_selector('#product-dialog', 'e=>e.clientWidth'))
        await m2.screenshot(path=f'{OUT}/kzh_mobile_dialog.png')
        print('missing images:', bad)
        print('errors:', errs)
        await b.close()
asyncio.run(main())
