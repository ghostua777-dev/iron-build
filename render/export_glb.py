# Експорт сцен three.js у glTF (.glb) + параметри кадрів для Blender.
import asyncio, base64, json, os, sys
from playwright.async_api import async_playwright
PORT = int(os.environ.get('PORT', '8790')); OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'glb')
JOBS = [('rack.html', {'what': 'studio'}, 'studio.glb'), ('rack.html', {'what': 'product', 'color': 'white', 'support': 'feet'}, 'rack.glb'),
        ('cabinet.html', {'open': False}, 'cabinet-closed.glb'), ('cabinet.html', {'open': True}, 'cabinet-open.glb')]
async def main():
    os.makedirs(OUT, exist_ok=True); views = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=os.environ.get('CHROME') or '/usr/bin/google-chrome', headless=True,
            args=['--no-proxy-server', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
        page = await (await b.new_context(viewport={'width': 600, 'height': 800})).new_page()
        page.on('pageerror', lambda e: print('pageerror:', e, flush=True))
        cur = None
        for pagefile, opts, name in JOBS:
            if cur != pagefile:
                await page.goto(f'http://127.0.0.1:{PORT}/{pagefile}?w=600&h=800'); await page.wait_for_function('window.READY === true', timeout=120000); cur = pagefile
                views[pagefile] = await page.evaluate('window.VIEWS')
            data = await page.evaluate('(o) => window.exportGLB(o)', opts)
            raw = base64.b64decode(data); open(os.path.join(OUT, name), 'wb').write(raw); print(name, len(raw) // 1024, 'KB', flush=True)
        await b.close()
    json.dump(views, open(os.path.join(OUT, 'views.json'), 'w'), indent=1); print('views.json')
asyncio.run(main())
