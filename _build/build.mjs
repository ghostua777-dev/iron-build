// IRON ONE · ironbuild.org — збірка сайту на Netlify.
// 1) Знімає з живого сайту всі його файли як є (сторінки, стилі, скрипти, картинки).
// 2) Додає файли з _build/managed: Iron Shop і головну сторінку (вони завжди беруться з цієї збірки, не з сайту).
// 3) За config.json додає пункт «Iron Shop» у меню і кнопку в шапку на мобільних.
// Будь-яка помилка завантаження = збірка падає, і на сайті лишається попередня версія.
import { mkdir, writeFile, readFile, readdir, stat, copyFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '..');
const DIST = path.join(ROOT, 'dist');
const MANAGED = path.join(HERE, 'managed');
const CFG = JSON.parse(await readFile(path.join(HERE, 'config.json'), 'utf8'));
const ORIGIN = (process.env.MIRROR_ORIGIN || CFG.origin || 'https://ironbuild.org').replace(/\/$/, '');
const SITE_HOSTS = new Set(['ironbuild.org', 'www.ironbuild.org', new URL(ORIGIN).host]);

const SEED_PAGES = ['/', '/production'];
const MUST_HAVE = ['/index.html', '/production.html', '/styles.css', '/metallic.css', '/production.css', '/app.js', '/production.js', '/src.js', '/metal-hero.webp'];
const EXTRAS = ['/robots.txt', '/sitemap.xml', '/favicon.ico', '/favicon.svg', '/apple-touch-icon.png', '/site.webmanifest',
  '/manifest.webmanifest', '/404.html', '/llms.txt', '/ads.txt', '/humans.txt', '/.well-known/security.txt'];
const ASSET_RE = /\.(?:js|mjs|css|webp|png|jpe?g|gif|svg|ico|avif|json|dxf|woff2?|ttf|otf|eot|txt|xml|webmanifest|mp4|webm|pdf|html?)$/i;
const JS_REF_RE = /(["'`])((?:\.{0,2}\/)?[A-Za-z0-9_\-./%]+?\.(?:webp|png|jpe?g|gif|svg|ico|avif|json|dxf|woff2?|ttf|otf|css|js|txt|xml|pdf|mp4|webm))(?:\?[^"'`\s]*)?\1/g;

const isManaged = p => p === '/shop' || p === '/shop.html' || p.startsWith('/shop/');
// розділи, які віддає інший проєкт Netlify через проксі (netlify.toml): не зеркалимо, щоб файли не перекрили проксі
const PROXIED = ['/citadel'];
const isProxied = p => PROXIED.some(x => p === x || p.startsWith(x + '/'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const log = (...a) => console.log('[ironone-build]', ...a);
const fail = msg => { console.error('[ironone-build] FAILED:', msg); process.exit(1); };

const saved = new Map();      // site path -> {file, bytes, type}
const warnings = [];
const queue = [];             // {p, kind:'page'|'asset', required, from}
const seen = new Set();

async function fetchPath(p) {
  const url = new URL(p, ORIGIN + '/').toString();
  let last = '';
  for (let a = 1; a <= 4; a++) {
    try {
      const r = await fetch(url, { redirect: 'manual', headers: { 'user-agent': 'ironone-site-build/1 (netlify)', 'cache-control': 'no-cache' } });
      if (r.status === 200) return { status: 200, buf: Buffer.from(await r.arrayBuffer()), type: r.headers.get('content-type') || '' };
      if ([301, 302, 307, 308].includes(r.status)) return { status: r.status, location: r.headers.get('location') || '' };
      if (r.status === 404 || r.status === 410) return { status: r.status };
      last = 'HTTP ' + r.status;
    } catch (e) { last = String(e && e.message || e); }
    await sleep(700 * a);
  }
  return { status: 0, error: last };
}

function toSitePath(ref, basePath) {
  if (!ref) return null;
  ref = ref.trim().replace(/&amp;/g, '&');
  if (/^(?:data:|blob:|mailto:|tel:|javascript:|#|about:)/i.test(ref)) return null;
  let u;
  try { u = new URL(ref, ORIGIN + basePath); } catch { return null; }
  if (!/^https?:$/.test(u.protocol) || !SITE_HOSTS.has(u.host)) return null;
  let p;
  try { p = decodeURI(u.pathname); } catch { p = u.pathname; }
  return p.replace(/\/{2,}/g, '/');
}

function enqueue(p, kind, required, from) {
  if (!p || isManaged(p) || isProxied(p)) return;
  if (kind === 'asset' && !ASSET_RE.test(p)) kind = 'page';
  const key = kind + ':' + p;
  if (seen.has(key)) return;
  seen.add(key);
  queue.push({ p, kind, required, from });
}

function scanHtml(html, basePath) {
  const refs = [];
  for (const m of html.matchAll(/<(a|link|script|img|source|video|audio|iframe|use|image|meta)\b([^>]*)>/gi)) {
    const tag = m[1].toLowerCase(), attrs = m[2];
    for (const a of attrs.matchAll(/\b(href|src|poster|data-src|xlink:href|content|srcset|data-srcset)\s*=\s*(["'])(.*?)\2/gi)) {
      const name = a[1].toLowerCase(), val = a[3];
      if (name === 'srcset' || name === 'data-srcset') { val.split(',').forEach(s => refs.push({ ref: s.trim().split(/\s+/)[0], tag })); continue; }
      if (name === 'content') { if (/^(?:https?:)?\/\//i.test(val) || val.startsWith('/')) refs.push({ ref: val, tag: 'meta' }); continue; }
      refs.push({ ref: val, tag });
    }
  }
  for (const m of html.matchAll(/url\(\s*(['"]?)([^'")]+)\1\s*\)/gi)) refs.push({ ref: m[2], tag: 'style' });
  for (const r of refs) {
    const p = toSitePath(r.ref, basePath);
    if (!p) continue;
    if (r.tag === 'a' || r.tag === 'iframe') enqueue(p, ASSET_RE.test(p) ? 'asset' : 'page', false, basePath);
    else enqueue(p, 'asset', true, basePath);
  }
  for (const m of html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)) scanJs(m[1], basePath);
}

function scanCss(css, basePath) {
  for (const m of css.matchAll(/url\(\s*(['"]?)([^'")]+)\1\s*\)/gi)) { const p = toSitePath(m[2], basePath); if (p) enqueue(p, 'asset', true, basePath); }
  for (const m of css.matchAll(/@import\s+(['"])([^'"]+)\1/gi)) { const p = toSitePath(m[2], basePath); if (p) enqueue(p, 'asset', true, basePath); }
}

function scanJs(js, basePath) {
  for (const m of js.matchAll(JS_REF_RE)) {
    const ref = m[2];
    if (!/[A-Za-z]/.test(ref) || ref.includes('//')) continue;
    const p = toSitePath(ref, '/');
    if (p) enqueue(p, 'asset', false, basePath + ' (script)');
  }
}

function fileFor(p, kind, redirectedTo) {
  if (kind === 'page') {
    if (p === '/' || p.endsWith('/')) return p + 'index.html';
    if (/\.html?$/i.test(p)) return p;
    return redirectedTo === p + '/' ? p + '/index.html' : p + '.html';
  }
  return p;
}

const typeOk = (p, type) => {
  const t = type.toLowerCase();
  if (/\.html?$/i.test(p)) return t.includes('html');
  if (/\.css$/i.test(p)) return t.includes('css');
  if (/\.m?js$/i.test(p)) return t.includes('javascript') || t.includes('ecmascript');
  if (/\.(webp|png|jpe?g|gif|avif|ico)$/i.test(p)) return t.startsWith('image/');
  if (/\.svg$/i.test(p)) return t.includes('svg') || t.includes('xml');
  return !t.includes('text/html');
};

async function save(p, file, buf, type) {
  const out = path.join(DIST, file);
  await mkdir(path.dirname(out), { recursive: true });
  await writeFile(out, buf);
  saved.set(p, { file, bytes: buf.length, type });
}

async function crawl() {
  for (const p of SEED_PAGES) enqueue(p, 'page', true, 'seed');
  for (const p of EXTRAS) enqueue(p, 'asset', false, 'extra');
  let pages = 0;
  while (queue.length) {
    const batch = queue.splice(0, 8);
    await Promise.all(batch.map(async item => {
      const { p, kind, required, from } = item;
      if (kind === 'page' && ++pages > 40) { warnings.push('page limit reached, skipped ' + p); return; }
      let r = await fetchPath(p);
      let redirectedTo = '';
      if (kind === 'page' && [301, 302, 307, 308].includes(r.status)) {
        const loc = toSitePath(r.location, p);
        if (loc && loc === p + '/') { redirectedTo = loc; r = await fetchPath(loc); }
        else { if (loc) enqueue(loc, 'page', false, p); warnings.push(`page ${p} redirects to ${r.location}`); return; }
      }
      if (r.status === 0) {
        if (required) fail(`could not download ${p} (from ${from}): ${r.error}`);
        warnings.push(`could not download optional ${p}: ${r.error}`); return;
      }
      if (r.status !== 200) {
        if (required) warnings.push(`${p} is referenced by ${from} but answers ${r.status} on the live site too`);
        return;
      }
      if (!typeOk(kind === 'page' ? '/x.html' : p, r.type)) fail(`${p} came back as ${r.type}`);
      const file = fileFor(p, kind, redirectedTo);
      await save(p, file, r.buf, r.type);
      const text = () => r.buf.toString('utf8');
      if (kind === 'page' || /\.html?$/i.test(p)) scanHtml(text(), p.endsWith('/') ? p : p.replace(/[^/]*$/, ''));
      else if (/\.css$/i.test(p)) scanCss(text(), p.replace(/[^/]*$/, ''));
      else if (/\.m?js$/i.test(p)) scanJs(text(), p);
    }));
  }
}

const NAV_LINK = '<a class="nav-shop" href="/shop">Iron Shop</a>';
const PILL = '<a class="shop-pill" href="/shop" aria-label="Iron Shop — магазин виробів"><svg class="shop-pill-icon" viewBox="0 0 16 16" aria-hidden="true" focusable="false"><path d="M2.8 5.2h10.4l-.9 8.8H3.7z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round"/><path d="M5.6 5.2V4.3a2.4 2.4 0 0 1 4.8 0v.9" fill="none" stroke="currentColor" stroke-width="1.4"/></svg><span class="shop-pill-text"><span class="shop-pill-full">Iron&nbsp;</span>Shop</span></a>';
const CITADEL_LINK = '<a class="nav-citadel" href="/citadel/">CITADEL</a>';
const NAV_CSS = '<link rel="stylesheet" href="/shop/nav.css?v=' + CFG.navCssVersion + '">';

function patchPage(html, file) {
  let s = html; const done = [];
  if (!s.includes('/shop/nav.css')) {
    if (!/<\/head>/i.test(s)) return { s, done, problem: 'no </head>' };
    s = s.replace(/<\/head>/i, NAV_CSS + '</head>'); done.push('nav.css');
  }
  const header = s.match(/<header\b[\s\S]*?<\/header>/i);
  if (!header) return { s, done, problem: 'no <header>' };
  let h = header[0];
  const nav = h.match(/(<nav\b[^>]*>)([\s\S]*?)(<\/nav>)/i);
  if (!nav) return { s, done, problem: 'no <nav> in header' };
  if (!/href=["']\/shop["']/.test(nav[2])) {
    const prod = /(<a\b[^>]*href=["'][^"']*production["'][^>]*>[\s\S]*?<\/a>)/i;
    const inner = prod.test(nav[2]) ? nav[2].replace(prod, '$1' + NAV_LINK) : nav[2] + NAV_LINK;
    h = h.replace(nav[0], nav[1] + inner + nav[3]); done.push('nav link');
  }
  const nav2 = h.match(/(<nav\b[^>]*>)([\s\S]*?)(<\/nav>)/i);
  if (!/href=["']\/citadel\/?["']/.test(nav2[2])) {
    const inner2 = nav2[2].includes(NAV_LINK) ? nav2[2].replace(NAV_LINK, NAV_LINK + CITADEL_LINK) : nav2[2] + CITADEL_LINK;
    h = h.replace(nav2[0], nav2[1] + inner2 + nav2[3]); done.push('citadel link');
  }
  if (!h.includes('class="shop-pill"')) {
    const phone = /<a\b[^>]*class=["']header-phone["'][^>]*>/i;
    if (phone.test(h)) { h = h.replace(phone, m => PILL + m); done.push('mobile button'); }
    else return { s, done, problem: 'no header phone link for the mobile button' };
  }
  s = s.replace(header[0], h);
  const links = (s.match(/<header\b[\s\S]*?<\/header>/i)[0].match(/href=["']\/shop["']/g) || []).length;
  if (links !== 2) return { s, done, problem: `expected 2 shop links in header, found ${links}` };
  return { s, done };
}

async function copyManaged(dir = MANAGED, rel = '') {
  for (const e of await readdir(path.join(dir, rel), { withFileTypes: true })) {
    const r = path.posix.join(rel, e.name);
    if (e.isDirectory()) { await copyManaged(dir, r); continue; }
    const out = path.join(DIST, r);
    await mkdir(path.dirname(out), { recursive: true });
    await copyFile(path.join(dir, r), out);
    saved.set('/' + r, { file: '/' + r, bytes: (await stat(out)).size, type: 'managed' });
  }
}

log('mirror from', ORIGIN, '· nav link:', CFG.navLink ? 'on' : 'off');
await mkdir(DIST, { recursive: true });
await crawl();
for (const p of MUST_HAVE) {
  const found = [...saved.values()].some(v => v.file === p);
  if (!found) fail(`required file ${p} was not mirrored`);
}

if (CFG.navLink) {
  for (const [p, v] of saved) {
    if (!/\.html?$/i.test(v.file) || v.file === '/404.html') continue;
    const fp = path.join(DIST, v.file);
    const { s, done, problem } = patchPage(await readFile(fp, 'utf8'), v.file);
    if (problem) {
      if (['/index.html', '/production.html'].includes(v.file)) fail(`${v.file}: ${problem}`);
      warnings.push(`${v.file}: ${problem} — left unchanged`); continue;
    }
    if (done.length) { await writeFile(fp, s); log(`patched ${v.file}: ${done.join(', ')}`); }
  }
  const sm = path.join(DIST, 'sitemap.xml');
  if (saved.has('/sitemap.xml')) {
    let x = await readFile(sm, 'utf8');
    if (!x.includes('/shop<') && x.includes('</urlset>')) {
      x = x.replace('</urlset>', '  <url><loc>https://ironbuild.org/shop</loc><changefreq>weekly</changefreq></url>\n</urlset>');
      await writeFile(sm, x); log('sitemap.xml: added /shop');
    }
  }
}

// Точкові правки тексту на скачаних сторінках (config.json → textPatches): факти, які підтвердив власник.
// Знайшли старий текст — замінюємо; бачимо вже новий — нічого не робимо; інакше лише попередження.
for (const tp of CFG.textPatches || []) {
  const v = [...saved.values()].find(x => x.file === tp.file);
  if (!v) { warnings.push(`text patch: ${tp.file} was not mirrored`); continue; }
  const fp = path.join(DIST, v.file);
  const s = await readFile(fp, 'utf8');
  const re = new RegExp(tp.find, 'g');
  if (re.test(s)) { await writeFile(fp, s.replace(new RegExp(tp.find, 'g'), tp.replace)); log(`text patch ${tp.file}: ${tp.note}`); }
  else if (tp.done && s.includes(tp.done)) log(`text patch ${tp.file}: already applied`);
  else warnings.push(`text patch ${tp.file}: text not found (${tp.note})`);
}

await copyManaged();
if (!saved.has('/shop.html')) fail('managed shop.html missing');

const total = [...saved.values()].reduce((a, v) => a + v.bytes, 0);
log(`files: ${saved.size}, ${(total / 1048576).toFixed(2)} MB`);
for (const [p, v] of [...saved].sort()) log(`  ${v.file}  ${v.bytes} B  ${v.type}`);
for (const w of warnings) log('warning:', w);
await writeFile(path.join(DIST, 'shop', 'build.json'), JSON.stringify({ at: new Date().toISOString(), origin: ORIGIN, files: saved.size, navLink: !!CFG.navLink }, null, 1));
log('done');
