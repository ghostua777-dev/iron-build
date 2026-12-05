# Головна сторінка: заставка, DXF-калькулятор → заявка, кнопки «Розрахувати», спецтехніка, обробка даних,
# надсилання форми (запит до site-lead перехоплюється й на сервер не йде), телефон 390 px.
import asyncio, os, json
from playwright.async_api import async_playwright
BASE = os.environ.get('BASE', 'http://127.0.0.1:8767')
LEAD = '**/functions/v1/site-lead'

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('CHROME') or None, headless=True, args=['--no-proxy-server'])
        ctx = await b.new_context(viewport={'width': 1440, 'height': 900})
        page = await ctx.new_page()
        errs = []; page.on('pageerror', lambda e: errs.append(str(e)))
        await page.route('**/*googletagmanager*/**', lambda r: r.abort())
        sent = []
        async def lead(route):
            req = route.request
            sent.append(req.post_data_buffer or b'')
            await route.fulfill(status=201, content_type='application/json', body=json.dumps({'ok': True, 'num': 'T-0001'}))
        await page.route(LEAD, lead)
        await page.goto(BASE + '/', wait_until='domcontentloaded')
        print('intro shown:', await page.is_visible('#brand-intro'), '| header inert:', await page.evaluate("document.querySelector('header').inert"))
        await page.wait_for_selector('#brand-intro', state='hidden', timeout=6000)
        print('after intro: header inert =', await page.evaluate("document.querySelector('header').inert"), '| html class =', await page.evaluate('document.documentElement.className'))
        print('machinery rows:', await page.locator('#equipment-list .equipment-row').count(), '| form status hidden:', await page.is_hidden('#form-status'), '| remove-file hidden:', await page.is_hidden('#remove-file'))

        # «Розрахувати» в картці послуги обирає послугу у формі
        await page.click('.tech-card:has-text("Лазерне різання труб") >> text=Розрахувати')
        print('service after tube card:', await page.input_value('#service'))
        await page.click('.tech-chips >> text=Під флюсом')
        print('service after chip:', await page.input_value('#service'))
        await page.click('.equipment-row:has-text("KOMATSU") .text-link')
        print('machinery → task:', (await page.input_value('#task'))[:60], '| service:', await page.input_value('#service'))
        await page.fill('#task', '')

        # DXF: приклад → «Отримати ціну» → параметри й файл у заявці
        await page.click('#dxf-demo'); await page.wait_for_function("document.querySelector('#dxf-length').textContent !== '—'")
        print('dxf length:', await page.text_content('#dxf-length'), '| size:', await page.text_content('#dxf-size'))
        await page.click('#dxf-to-request'); await page.wait_for_timeout(400)
        print('after dxf: service =', await page.input_value('#service'), '| file =', await page.text_content('#file-status'))
        print('task starts:', (await page.input_value('#task')).split('\n')[0])

        # обробка даних з підвалу відкриває пояснення
        await page.click('.footer-nav a[href="#privacy"]')
        print('privacy open:', await page.evaluate("document.querySelector('#privacy').open"))

        # надсилання: телефон, затримка як у людини, запит перехоплено
        await page.fill('#phone', '+380 67 123 45 67')
        await page.wait_for_timeout(1200)
        await page.click('#send-button')
        await page.wait_for_selector('#form-status:not([hidden])', timeout=8000)
        print('status:', (await page.text_content('#form-status'))[:70])
        body = sent[0].decode('utf-8', 'replace') if sent else ''
        def field(n):
            import re
            m = re.search(r'name="%s"\r\n\r\n([^\r]*)' % n, body)
            return m.group(1) if m else None
        print('sent:', len(sent), '| service:', field('service'), '| website:', repr(field('website')), '| fillMs:', field('fillMs'), '| has calc:', field('calc') is not None, '| has file:', 'filename="pryklad-100x50.dxf"' in body, '| _honey:', '_honey' in body)

        # телефон
        m = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True, reduced_motion='reduce')
        mp = await m.new_page(); await mp.route('**/*googletagmanager*/**', lambda r: r.abort()); await mp.route(LEAD, lambda r: r.abort())
        await mp.goto(BASE + '/', wait_until='networkidle')
        print('mobile scrollWidth', await mp.evaluate('document.documentElement.scrollWidth'), '| intro hidden:', await mp.is_hidden('#brand-intro'))
        print('errors:', errs)
        await b.close()
asyncio.run(main())
