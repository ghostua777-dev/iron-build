import asyncio, sys, json, time, os
from playwright.async_api import async_playwright

PORT = int(os.environ.get('PORT', '8790'))
async def main(jobs, w, h, ss, outdir, pagefile='rack.html'):
    os.makedirs(outdir, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('CHROME') or None, headless=True,
            args=['--no-proxy-server', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        ctx = await b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=ss)
        page = await ctx.new_page()
        page.on('console', lambda m: print('console:', m.text, flush=True))
        page.on('pageerror', lambda e: print('pageerror:', e, flush=True))
        await page.goto(f'http://127.0.0.1:{PORT}/{pagefile}?w={w}&h={h}&ss={ss}')
        await page.wait_for_function('window.READY === true', timeout=120000)
        for job in jobs:
            t = time.time()
            r = await page.evaluate('(o) => window.renderView(o)', job)
            png = await page.screenshot(type='png', timeout=300000)
            name = job.get('name') or f"{job['view']}-{job.get('color', 'x')}-{job.get('support', 'feet')}"
            open(f'{outdir}/{name}.png', 'wb').write(png)
            print(name, r, round(time.time() - t, 1), 's', flush=True)
        await b.close()

if __name__ == '__main__':
    cfg = json.loads(sys.argv[1])
    asyncio.run(main(cfg['jobs'], cfg.get('w', 1200), cfg.get('h', 1600), cfg.get('ss', 1), cfg.get('out', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out')), cfg.get('page', 'rack.html')))
