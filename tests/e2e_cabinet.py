import asyncio, json, re, os
from playwright.async_api import async_playwright
BASE=os.environ.get('BASE', 'http://127.0.0.1:8767'); EP='https://ensxnbmrcxgalvjwwzbf.supabase.co/functions/v1/site-lead'
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('CHROME') or None, headless=True, args=['--no-proxy-server'])
        ctx = await b.new_context(viewport={'width':1366,'height':900}); page = await ctx.new_page()
        errs=[]; page.on('pageerror', lambda e: errs.append(str(e)))
        posted={}
        async def handle(route):
            posted['body']=route.request.post_data_buffer.decode('utf-8','replace')
            await route.fulfill(status=201, content_type='application/json', body=json.dumps({'ok':True,'num':'IS-TEST-8'}), headers={'access-control-allow-origin':'*'})
        await page.route(EP, handle); await page.route('**/*googletagmanager*/**', lambda r: r.abort())
        t = lambda s: page.eval_on_selector(s, 'e=>e.innerText.replace(/\\n+/g," | ")')
        await page.goto(BASE+'/shop', wait_until='networkidle'); await page.wait_for_selector('.product-card')
        print('STOCK tab cats:', await t('#shop-cats'), '| cards:', await page.locator('.product-card').count())
        await page.click('#tab-order')
        print('ORDER tab cats:', await t('#shop-cats'), '| groups:', await page.locator('.cat-group .cat-title').all_inner_texts())
        print('CAB card:', await t('#card-cabinet-iron-customs .pc-body'))
        print('CAB img:', await page.get_attribute('#card-cabinet-iron-customs img','src'))
        await page.locator('#card-cabinet-iron-customs').scroll_into_view_if_needed(); await page.screenshot(path='/tmp/shoptest/cab_card.png')
        await page.click('#card-cabinet-iron-customs .pc-actions [data-open-product]'); await page.wait_for_selector('#product-dialog[open]'); await page.wait_for_timeout(400)
        imgs = await page.eval_on_selector_all('#pd-track img','es=>es.map(e=>e.getAttribute("src").split("/").pop())')
        print('DIALOG variants box hidden:', await page.eval_on_selector('#pd-variants-box','e=>e.hidden'), '| kit hidden:', await page.eval_on_selector('#pd-kit-title','e=>e.hidden'))
        print('DIALOG price:', await t('#pd-price'), '| stock:', await t('#pd-stock'), '| colors:', await t('#pd-colors'))
        print('DIALOG imgs:', imgs)
        await page.screenshot(path='/tmp/shoptest/cab_dialog.png')
        await page.click('#pd-add'); await page.wait_for_timeout(200)
        await page.click('#pd-added [data-open-cart]'); await page.wait_for_selector('#cart-dialog[open]')
        print('CART:', await t('#cart-items'))
        await page.fill('#co-name','Тест'); await page.fill('#co-phone','+380501234567'); await page.fill('#co-city','Черкаси'); await page.fill('#co-branch','1')
        await page.wait_for_timeout(3200); await page.click('#co-submit'); await page.wait_for_selector('#order-done:not([hidden])', timeout=8000)
        m=re.search(r'name="comment"\r\n\r\n(.*?)\r\n--', posted.get('body',''), re.S); print('COMMENT:\n'+(m.group(1) if m else '-'))
        # rack dialog still shows its variant chooser and kit
        await page.goto(BASE+'/shop#rack-007', wait_until='networkidle'); await page.wait_for_selector('#product-dialog[open]')
        print('RACK legend:', await t('#pd-variants-title'), '| box hidden:', await page.eval_on_selector('#pd-variants-box','e=>e.hidden'), '| kit hidden:', await page.eval_on_selector('#pd-kit-title','e=>e.hidden'))
        print('errors:', errs)
        await b.close()
asyncio.run(main())
