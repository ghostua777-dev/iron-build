// IRON ONE · Iron Shop: каталог (вкладки «В наявності» / «Під замовлення»), кошик і оформлення замовлення.
// Замовлення йде тим самим шляхом, що й заявка з головної: функція site-lead → IronFlow («Заявки із сайту») + лист менеджеру.
// Ключів і секретів тут немає — лише публічна адреса приймання заявок.
(() => {
'use strict';
const ENDPOINT = 'https://ensxnbmrcxgalvjwwzbf.supabase.co/functions/v1/site-lead';
const DATA_VERSION = '21';
const CART_KEY = 'ironShopCart:v1', ORDER_KEY = 'ironShopOrderKey', TAB_KEY = 'ironShopTab', CAT_KEY = 'ironShopCat';
const TABS = ['stock', 'order'];
const openedAt = Date.now();
const $ = s => document.querySelector(s);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const money = n => new Intl.NumberFormat('uk-UA').format(n) + ' грн';
const cap = s => s ? s.charAt(0).toUpperCase() + s.slice(1) : '';
const lc = s => s ? s.charAt(0).toLowerCase() + s.slice(1) : '';   // «Темно-сірий RAL 7026» → «темно-сірий RAL 7026»
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
let DATA = null, cart = [], memCart = [], memKey = null, pending = false, tab = 'stock', cat = 'all';

/* ---------- сховище ---------- */
function loadCart() { try { const v = JSON.parse(localStorage.getItem(CART_KEY) || '[]'); return Array.isArray(v) ? v : []; } catch { return memCart; } }
function saveCart() { memCart = cart; try { localStorage.setItem(CART_KEY, JSON.stringify(cart)); } catch {} renderCount(); }
function orderKey() {
  let k = null; try { k = sessionStorage.getItem(ORDER_KEY); } catch {}
  k = k || memKey;
  if (!k) { k = (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(16) + Math.random().toString(16).slice(2) + Math.random().toString(16).slice(2)).replace(/[^A-Za-z0-9]/g, '').slice(0, 64); }
  memKey = k; try { sessionStorage.setItem(ORDER_KEY, k); } catch {}
  return k;
}
function resetOrderKey() { memKey = null; try { sessionStorage.removeItem(ORDER_KEY); } catch {} }

/* ---------- дані ---------- */
const product = id => DATA && DATA.products.find(p => p.id === id);
const variant = (p, id) => p.variants.find(v => v.id === id) || p.variants[0];
const color = (p, id) => (p.colors || []).find(c => c.id === id) || (p.colors || [])[0] || null;
const vatNote = () => DATA && DATA.vatIncluded ? 'з ПДВ' : '';
// Наявність комплектації: у списку inStock — «в наявності», решта — під замовлення зі строком виготовлення.
// Додаткова опція зі своїм строком (os — вибрані опції, напр. шафа-кожух до стійки 007) робить комплект «під замовлення»;
// із кількох строків (виробу й опцій) показуємо найдовший.
const days = s => Math.max(0, ...((s || '').match(/\d+/g) || []).map(Number));
function stockOf(p, vid, cid, os) {
  const a = p.availability;
  const base = !a ? { id: 'stock' } : (a.inStock || []).some(([v, c]) => v === vid && (c == null || c === cid)) ? { id: 'stock' } : { id: 'order', lead: a.leadTime || '' };
  const leads = (os || []).filter(x => x.leadTime).map(x => x.leadTime);
  if (!leads.length) return base;
  if (base.id === 'order' && base.lead) leads.push(base.lead);
  return { id: 'order', lead: leads.sort((x, y) => days(y) - days(x))[0] };
}
function stockText(s, long) {
  if (!s) return '';
  if (s.id === 'stock') return 'В наявності';
  return 'Під замовлення' + (s.lead ? (long ? ' — виготовлення ' : ' · ') + s.lead : '');
}
function combos(p, t) {
  const out = [], cols = (p.colors || []).length ? p.colors : [null];
  for (const v of p.variants) for (const c of cols) if (stockOf(p, v.id, c && c.id).id === t) out.push({ v, c });
  return out;
}
// Галерея залежить від кольору та опор: однакові ракурси для всіх кольорів.
// Якщо в кольорі знято не всі ракурси (media.colorViews: колір → список ракурсів), решту показуємо
// в базовому кольорі (media.baseColor), і підпис фото називає колір, який на ньому видно.
// Вибрана опція з фото (option.media, та сама будова) іде першою, далі — фото самого виробу.
function frames(p, m, cid, support, name, pre) {
  const c = color(p, cid), sup = m.views[support] ? support : 'feet';
  const own = c && m.colorViews && m.colorViews[c.id], base = m.baseColor ? color(p, m.baseColor) : c;
  const path = (cc, view) => m.path.replace('{color}', cc ? cc.id : '').replace('{view}', view);
  return (m.views[sup] || []).map(([view, alt]) => {
    const cc = !own || own.includes(view) ? c : base;
    return { key: pre + view, src: path(cc, view) + '.webp', sm: path(cc, view) + '-sm.webp', w: m.w || 1200, h: m.h || 1600,
      alt: `${name}${cc ? ', ' + lc(cc.label) : ''} — ${alt}` };
  });
}
function gallery(p, cid, support, os) {
  const m = p.media; if (!m) return p.images || [];
  const sup = m.views[support] ? support : 'feet';
  const pre = (os || []).filter(o => o.media).flatMap(o => frames(p, o.media, cid, support, o.title || o.label, o.id + ':'));
  return pre.concat(frames(p, m, cid, support, p.name, ''), (m.extra && m.extra[sup]) || []);
}
const heroOf = (p, cid, support, os) => gallery(p, cid, support, os)[0] || {};
// Опції виробу (products.json → options): ціна додається до ціни комплектації.
const optsOf = (p, ids) => (ids || []).map(id => (p.options || []).find(o => o.id === id)).filter(Boolean);
const unitPrice = (v, os) => v.price == null || os.some(o => o.price == null) ? null : v.price + os.reduce((a, o) => a + o.price, 0);
const optSplit = (p, v, os) => os.length && v.price != null ? `${p.short || 'виріб'} ${money(v.price)} + ${os.map(o => (o.short || lc(o.label)) + ' ' + money(o.price)).join(' + ')}` : '';

/* ---------- каталог ---------- */
function setTab(t, fromUser) {
  tab = TABS.includes(t) ? t : 'stock';
  document.querySelectorAll('[data-tab]').forEach(b => { const on = b.dataset.tab === tab; b.setAttribute('aria-selected', String(on)); b.tabIndex = on ? 0 : -1; });
  $('#product-grid').setAttribute('aria-labelledby', 'tab-' + tab);
  try { sessionStorage.setItem(TAB_KEY, tab); } catch {}
  if (fromUser) history.replaceState(null, '', tab === 'order' ? '#order' : location.pathname + location.search);
  renderGrid();
}
/* ---------- категорії ---------- */
// Категорію задаємо кожному виробу в products.json (поле category = id з categories); без категорії виріб іде в «Інше».
const OTHER = { id: 'other', label: 'Інше' };
const cats = () => (DATA && DATA.categories) || [];
const catOf = p => cats().find(c => c.id === p.category) || OTHER;
function usedCats() {   // категорії, у яких є вироби, у порядку з products.json; «Інше» — в кінці
  const ids = new Set(DATA.products.map(p => catOf(p).id));
  return cats().concat(OTHER).filter(c => ids.has(c.id));
}
function setCat(id, fromUser) {
  cat = id === 'all' || (DATA && usedCats().some(c => c.id === id)) ? id : 'all';
  try { sessionStorage.setItem(CAT_KEY, cat); } catch {}
  if (fromUser) {
    const u = new URL(location.href);
    if (cat === 'all') u.searchParams.delete('cat'); else u.searchParams.set('cat', cat);
    history.replaceState(null, '', u.pathname + u.search + u.hash);
  }
  renderGrid();
}
function renderCats() {
  const box = $('#shop-cats'), used = usedCats();
  if (!cats().length) { box.hidden = true; box.innerHTML = ''; return; }
  const n = id => DATA.products.filter(p => (id === 'all' || catOf(p).id === id) && combos(p, tab).length).length;
  box.innerHTML = [{ id: 'all', label: 'Усі категорії' }].concat(used.filter(c => c.id === cat || n(c.id) > 0))   // порожні на цій вкладці не показуємо
    .map(c => `<button type="button" data-cat="${esc(c.id)}" aria-pressed="${c.id === cat}">${esc(c.label)} <span>${n(c.id)}</span></button>`).join('');
  box.hidden = false;
}
function renderGrid() {
  const g = $('#product-grid'), note = $('#tab-note');
  if (!DATA || !DATA.products.length) { g.innerHTML = '<p class="shop-empty">Вироби скоро з’являться. Зателефонуйте: <a href="tel:+380730020111">+380 73 002 01 11</a>.</p>'; return; }
  renderCats();
  const T = (DATA.tabs || {})[tab] || {};
  note.textContent = T.note || ''; note.hidden = !T.note;
  const list = DATA.products.filter(p => cat === 'all' || catOf(p).id === cat).map(p => ({ p, cs: combos(p, tab) })).filter(x => x.cs.length);
  if (!list.length) {
    const other = tab === 'stock' ? 'Під замовлення' : 'В наявності';
    g.innerHTML = `<p class="shop-empty">${cat === 'all' ? (tab === 'stock' ? 'Зараз готових виробів на складі немає.' : 'Зараз усі вироби є в наявності.') : 'У цій категорії тут поки немає виробів.'} Дивіться вкладку «${other}»${cat === 'all' ? '' : ' або інші категорії'}.</p>`;
    return;
  }
  // одна сітка карток; у «Усіх категоріях» — у порядку категорій, назва категорії є на кожній картці
  const order = cats().map(c => c.id), rank = p => { const i = order.indexOf(catOf(p).id); return i < 0 ? 999 : i; };
  if (cat === 'all') list.sort((a, b) => rank(a.p) - rank(b.p));
  g.innerHTML = list.map(({ p, cs }) => cardHtml(p, cs)).join('');
}
function cardHtml(p, cs) {
  const pref = p.cards && p.cards[tab];
  const pick = (pref && cs.find(x => x.v.id === pref[0] && (!x.c || x.c.id === pref[1]))) || cs[0];
  const cid = pick.c ? pick.c.id : '', img = heroOf(p, cid, pick.v.support), n = gallery(p, cid, pick.v.support).length;
  const prices = cs.map(x => x.v.price).filter(x => typeof x === 'number');
  const pr = prices.length ? Math.min(...prices) : null, same = prices.every(x => x === prices[0]);
  const prTxt = pr == null ? 'Ціна за запитом' : (same ? '' : 'від ') + money(pr);
  const s = stockOf(p, pick.v.id, cid);
  const total = (p.colors || []).length;
  const avail = p.variants.filter(v => cs.some(x => x.v.id === v.id));
  // один колір і багато варіантів (медальниця: 10 малюнків) — не перелічуємо кожен, а пишемо колір і кількість
  const single = total === 1 && avail.length > 2 ? `<li><b>Колір</b><span><i class="dot" style="background:${esc(p.colors[0].hex)}" aria-hidden="true"></i>${esc(lc(p.colors[0].label))}</span></li><li><b>${esc(p.variantTitle || 'Варіанти')}</b><span>${avail.length} на вибір</span></li>` : '';
  const opts = single || avail.map(v => ({ v, cols: cs.filter(x => x.v.id === v.id).map(x => x.c).filter(Boolean) }))
    .map(({ v, cols }) => {
      const dot = c => `<i class="dot" style="background:${esc(c.hex)}" title="${esc(c.label)}" aria-hidden="true"></i>`;
      const txt = cols.length === total && total > 2 ? cols.map(dot).join('') + 'усі кольори' : cols.map(c => dot(c) + esc(lc(c.label))).join(', ');
      if (!txt) return '';
      return `<li><b>${esc(p.variants.length > 1 ? cap(v.short || v.label) : 'Колір')}</b><span>${txt}</span></li>`;
    }).join('');
  const extra = (p.options || []).map(o => `<li><b>Опція</b><span>${esc(lc(o.label))}${o.price == null ? '' : ' · +' + esc(money(o.price))}</span></li>`).join('');
  const heights = [...new Set(cs.map(x => x.v.height).filter(Boolean))];
  const facts = [...(p.facts || [])]; if (heights.length) facts.splice(1, 0, 'висота ' + heights.join(' або '));
  const open = `data-open-product="${esc(p.id)}" data-v="${esc(pick.v.id)}" data-c="${esc(cid)}"`;
  return `<article class="product-card" id="card-${esc(p.id)}">
      <button type="button" class="pc-media" ${open} aria-label="Фото й деталі: ${esc(p.name)}">
        <img src="${esc(img.sm || img.src)}" data-full="${esc(img.src || '')}" alt="${esc(img.alt)}" width="${+(p.media && p.media.smW) || 640}" height="${+(p.media && p.media.smH) || 853}" loading="eager">
        <span class="pc-count">${n} фото ↗</span></button>
      <div class="pc-body">
        <p class="pc-kicker">${cats().length ? `<span class="pc-cat">${esc(catOf(p).label)}</span>` : ''}${esc(p.model)}</p>
        <h3>${esc(p.name)}</h3>
        <p class="pc-tag">${esc(p.tagline)}</p>
        <p class="pc-stock is-${s.id}">${esc(stockText(s))}</p>
        <ul class="pc-facts">${facts.map(f => `<li>${esc(f)}</li>`).join('')}</ul>
        ${opts + extra ? `<ul class="pc-opts" aria-label="Комплектації">${opts + extra}</ul>` : ''}
        <p class="pc-price"><b>${esc(prTxt)}</b>${pr == null ? '' : `<span>${vatNote()}</span>`}</p>
        <div class="pc-actions">
          <button type="button" class="button primary" ${open}>Обрати й замовити</button>
        </div>
      </div></article>`;
}

/* ---------- картка виробу ---------- */
let cur = null;   // {p, vid, cid, opts, view, imgs}
function openProduct(id, o = {}, push = true) {
  const p = product(id); if (!p) return;
  const v0 = (o.vid && p.variants.find(v => v.id === o.vid)) || p.variants[0];
  const c0 = (o.cid && (p.colors || []).find(c => c.id === o.cid)) || (p.colors || [])[0] || null;
  cur = { p, vid: v0.id, cid: c0 ? c0.id : null, opts: [], view: null, imgs: [] };
  $('#pd-model').textContent = p.model;
  $('#pd-title').textContent = p.name;
  $('#pd-variants-title').textContent = p.variantTitle || 'Варіант';
  $('#pd-variants-box').hidden = p.variants.length < 2;   // один розмір — вибирати нічого
  $('#pd-variants').innerHTML = p.variants.map(v => `<label class="chip"><input type="radio" name="pd-variant" value="${esc(v.id)}"${v.id === cur.vid ? ' checked' : ''}>${esc(v.label)}</label>`).join('');
  $('#pd-colors').closest('fieldset').hidden = !(p.colors || []).length;
  renderColorChips();
  $('#pd-desc').innerHTML = (p.description || []).map(t => `<p>${esc(t)}</p>`).join('');
  $('#pd-specs').innerHTML = (p.specs || []).map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('');
  $('#pd-kit').innerHTML = (p.kit || []).map(k => `<li>${esc(k)}</li>`).join('');
  $('#pd-kit-title').hidden = $('#pd-kit').hidden = !(p.kit || []).length;
  $('#pd-not').textContent = p.notIncluded ? 'Не входить у комплект: ' + p.notIncluded : '';
  $('#pd-safety').textContent = p.safety || '';
  renderOptions(); renderInputs();
  $('#pd-optinfo').innerHTML = (p.options || []).map(x => `<section class="pd-optinfo" id="opt-${esc(x.id)}" tabindex="-1">
      <h3>${esc(x.title || x.label)}${x.price == null ? '' : ` <span>+${esc(money(x.price))} ${esc(vatNote())}</span>`}</h3>
      <div class="pd-desc">${(x.description || []).map(t => `<p>${esc(t)}</p>`).join('')}</div>
      ${(x.specs || []).length ? `<dl class="pd-specs">${x.specs.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>` : ''}
      ${(x.kit || []).length ? `<h4>${esc(x.kitTitle || 'Комплектація')}</h4><ul class="pd-kit">${x.kit.map(k => `<li>${esc(k)}</li>`).join('')}</ul>` : ''}
      ${x.notIncluded ? `<p class="pd-note">Не входить: ${esc(x.notIncluded)}</p>` : ''}${x.safety ? `<p class="pd-note">${esc(x.safety)}</p>` : ''}</section>`).join('');
  $('#pd-qty').value = 1;
  $('#pd-added').hidden = true;
  const d = $('#product-dialog');
  if (!d.open) d.showModal();
  d.scrollTop = 0;
  renderGallery(true);
  updateProductPrice();
  if (push) history.replaceState(null, '', '#' + p.id);
}
function renderOptions() {
  const p = cur.p, os = p.options || [];
  $('#pd-options-box').hidden = !os.length;
  $('#pd-options').innerHTML = os.map(o => {
    const v = variant(p, cur.vid), hero = o.media ? frames(p, o.media, cur.cid, v.support || 'feet', o.title || o.label, '')[0] : null;
    return `<label class="opt-check"><input type="checkbox" name="pd-opt" value="${esc(o.id)}"${cur.opts.includes(o.id) ? ' checked' : ''}>${hero ? `<img src="${esc(hero.sm)}" alt="" width="48" height="64">` : ''}<span class="oc-text"><b>${esc(o.label)}${o.price == null ? '' : ` <span class="oc-price">+${esc(money(o.price))}</span>`}</b>${o.hint ? `<small>${esc(o.hint)}</small>` : ''}${o.leadTime ? `<small class="chip-stock is-order">під замовлення · ${esc(o.leadTime)}</small>` : ''}</span></label>`;
  }).join('');
  $('#pd-opt-more').hidden = !os.some(o => (o.description || []).length || (o.specs || []).length);
  $('#pd-opt-more').textContent = os.length > 1 ? 'Детальніше про опції ↓' : 'Детальніше про опцію ↓';
}
// Напис під замовника (products.json → inputs: {title, note, error, fields:[{id, label, placeholder, max, required}]}),
// напр. номер будинку й вулиця на адресній табличці. Текст іде в рядок кошика й у замовлення.
function renderInputs() {
  const I = cur.p.inputs;
  $('#pd-inputs-box').hidden = !I; $('#pd-inputs-err').hidden = true;
  if (!I) { $('#pd-inputs').innerHTML = ''; return; }
  $('#pd-inputs-title').textContent = I.title || 'Напис';
  $('#pd-inputs').innerHTML = I.fields.map(f => `<div class="pd-input"><label for="pd-in-${esc(f.id)}">${esc(f.label)} ${f.required ? '<span class="required">*</span>' : '<span class="optional">необов’язково</span>'}</label><input id="pd-in-${esc(f.id)}" type="text" data-in="${esc(f.id)}" maxlength="${+f.max || 40}" placeholder="${esc(f.placeholder || '')}" autocomplete="off"${f.required ? ' required' : ''}></div>`).join('');
  $('#pd-inputs-note').textContent = I.note || '';
  $('#pd-inputs-err').textContent = I.error || 'Заповніть обов’язкові поля напису.';
}
function readInputs() {
  const I = cur.p.inputs; if (!I) return { ok: true, texts: null };
  const texts = {}; let bad = null;
  I.fields.forEach(f => {
    const el = document.querySelector(`[data-in="${f.id}"]`), v = (el.value || '').replace(/\s+/g, ' ').trim().slice(0, +f.max || 40);
    el.value = v; if (v) texts[f.id] = v;
    const miss = f.required && !v; el.setAttribute('aria-invalid', miss ? 'true' : 'false'); if (miss && !bad) bad = el;
  });
  $('#pd-inputs-err').hidden = !bad;
  return { ok: !bad, bad, texts: Object.keys(texts).length ? texts : null };
}
const textsOf = (p, texts) => texts && p.inputs ? p.inputs.fields.filter(f => texts[f.id]).map(f => [f.label, texts[f.id]]) : [];
function syncOptionThumbs() {   // мініатюра опції — у вибраному кольорі (без перемальовування прапорців)
  const p = cur.p, v = variant(p, cur.vid);
  document.querySelectorAll('#pd-options .opt-check').forEach(l => {
    const o = (p.options || []).find(x => x.id === l.querySelector('input').value), img = l.querySelector('img');
    const f = o && o.media && img && frames(p, o.media, cur.cid, v.support || 'feet', '', '')[0];
    if (f) img.src = f.sm;
  });
}
function renderColorChips() {
  const p = cur.p, os = optsOf(p, cur.opts);
  $('#pd-colors').innerHTML = (p.colors || []).map(c => {
    const s = stockOf(p, cur.vid, c.id, os);
    return `<label class="chip"><input type="radio" name="pd-color" value="${esc(c.id)}"${c.id === cur.cid ? ' checked' : ''}><span class="dot" style="background:${esc(c.hex)}"></span><span class="chip-text">${esc(c.label)}<small class="chip-stock is-${s.id}">${s.id === 'stock' ? 'в наявності' : 'під замовлення'}</small></span></label>`;
  }).join('');
}
function renderGallery(reset) {
  zoomOff();
  const v = variant(cur.p, cur.vid), imgs = gallery(cur.p, cur.cid, v.support || 'feet', optsOf(cur.p, cur.opts)), track = $('#pd-track');
  let idx = 0;
  if (!reset && cur.view) { const k = imgs.findIndex(im => (im.key || im.src) === cur.view); if (k >= 0) idx = k; }
  track.innerHTML = imgs.map((im, i) => `<figure${im.drawing ? ' class="is-drawing"' : ''}><img src="${esc(im.src)}" alt="${esc(im.alt)}" width="${+im.w || 1200}" height="${+im.h || 1600}" loading="${Math.abs(i - idx) <= 1 ? 'eager' : 'lazy'}" decoding="async"></figure>`).join('');
  $('#pd-thumbs').innerHTML = imgs.map((im, i) => `<button type="button" data-thumb="${i}" aria-label="Фото ${i + 1}: ${esc(im.alt)}" aria-current="${i === idx}"><img src="${esc(im.sm || im.src)}" alt="" loading="lazy"></button>`).join('');
  cur.imgs = imgs; cur.view = imgs[idx] ? (imgs[idx].key || imgs[idx].src) : null;
  track.style.scrollBehavior = 'auto'; track.scrollLeft = idx * track.clientWidth; track.style.scrollBehavior = '';
}
function updateProductPrice() {
  if (!cur) return;
  const os = optsOf(cur.p, cur.opts), v = variant(cur.p, cur.vid), s = stockOf(cur.p, cur.vid, cur.cid, os), st = $('#pd-stock');
  const price = unitPrice(v, os), split = optSplit(cur.p, v, os);
  $('#pd-price').textContent = price == null ? 'Ціна за запитом' : money(price);
  $('#pd-vat').textContent = price == null ? '' : vatNote();
  $('#pd-split').textContent = split ? cap(split) : ''; $('#pd-split').hidden = !split;
  st.textContent = stockText(s, true); st.className = 'pd-stock is-' + s.id; st.hidden = false;
}
function syncThumbs() {
  if (!cur) return;
  const t = $('#pd-track'); const i = Math.round(t.scrollLeft / Math.max(1, t.clientWidth));
  document.querySelectorAll('#pd-thumbs button').forEach((b, k) => b.setAttribute('aria-current', String(k === i)));
  const im = cur.imgs[i]; if (im) cur.view = im.key || im.src;
}

/* ---------- кошик ---------- */
// Рядок кошика: виріб + комплектація + колір + вибрані опції (opts) + напис (texts) — останні два лише якщо є.
function addToCart(pid, vid, cid, qty, opts, texts) {
  opts = [...(opts || [])].sort();
  const k = x => [x.pid, x.vid, x.cid, (x.opts || []).join('+'), JSON.stringify(x.texts || null)].join('|'), key = k({ pid, vid, cid, opts, texts });
  const ex = cart.find(x => k(x) === key);
  if (ex) { ex.qty = Math.min(999, ex.qty + qty); saveCart(); return; }
  const item = { pid, vid, cid, qty };
  if (opts.length) item.opts = opts;
  if (texts) item.texts = texts;
  cart.push(item); saveCart();
}
function lines() {
  return cart.map(x => {
    const p = product(x.pid); if (!p) return null;
    const v = variant(p, x.vid), c = color(p, x.cid), os = optsOf(p, x.opts), unit = unitPrice(v, os);
    return { x, p, v, c, os, tx: textsOf(p, x.texts), s: stockOf(p, v.id, c && c.id, os), unit, sum: unit == null ? null : unit * x.qty };
  }).filter(Boolean);
}
function renderCount() {
  const n = cart.reduce((a, x) => a + x.qty, 0);
  document.querySelectorAll('[data-cart-count]').forEach(e => { e.textContent = n; });
}
function renderCart() {
  const L = lines(), box = $('#cart-items');
  $('#order-done').hidden = true;
  if (!L.length) {
    box.innerHTML = '<p class="cart-empty">Кошик порожній. <a class="link-btn" href="#catalog" data-close>Перейти до виробів</a></p>';
    $('#cart-total').hidden = true; $('#checkout').hidden = true; return;
  }
  box.innerHTML = L.map(({ x, p, v, c, os, tx, s, unit, sum }, i) => `<div class="cart-item">
      <img src="${esc(heroOf(p, c && c.id, v.support, os).sm || '')}" alt="">
      <div><p class="ci-name">${esc(p.name)}</p>
      <p class="ci-opt">${esc(v.label)}${c ? ' · ' + esc(lc(c.label)) : ''}${os.map(o => ' · + ' + esc(lc(o.label))).join('')} · ${unit == null ? 'ціна за запитом' : money(unit)}</p>
      ${tx.length ? `<p class="ci-text">Напис: ${tx.map(([, t]) => esc(t)).join(' / ')}</p>` : ''}
      <p class="ci-stock is-${s.id}">${esc(stockText(s))}</p>
      <div class="ci-row"><div class="qty small"><button type="button" data-cq="${i}" data-d="-1" aria-label="Менше">−</button><input type="number" min="1" max="999" value="${x.qty}" data-cqi="${i}" aria-label="Кількість, шт."><button type="button" data-cq="${i}" data-d="1" aria-label="Більше">+</button></div>
      <span class="ci-sum">${sum == null ? '—' : money(sum)}</span></div>
      <button type="button" class="ci-remove" data-rm="${i}">Прибрати</button></div></div>`).join('');
  const known = L.every(l => l.sum != null), total = L.reduce((a, l) => a + (l.sum || 0), 0);
  $('#cart-total').innerHTML = `<span>Разом${known ? '' : ' (без позицій за запитом)'}</span><b>${money(total)}</b>`;
  $('#cart-total').hidden = false; $('#checkout').hidden = false;
}
function openCart() {
  const pd = $('#product-dialog'); if (pd.open) pd.close();
  renderCart();
  const d = $('#cart-dialog'); if (!d.open) d.showModal();
  history.replaceState(null, '', '#cart');
}

/* ---------- оформлення ---------- */
function renderPay() {
  const P = (DATA && DATA.payments) || {};
  $('#co-pay').innerHTML = ['card', 'invoice'].filter(k => P[k]).map((k, i) => `<label class="radio"><input type="radio" name="pay" value="${k}"${i ? '' : ' checked'}><span><b>${esc(P[k].label)}</b><small>${esc(P[k].hint || '')}</small></span></label>`).join('');
}
function syncDelivery() {
  const np = (document.querySelector('input[name=delivery]:checked') || {}).value === 'np';
  $('#np-fields').hidden = !np;
  $('#co-city').required = np; $('#co-branch').required = np;
}
function orderText(f) {
  const L = lines(), P = DATA.payments || {};
  const known = L.every(l => l.sum != null), total = L.reduce((a, l) => a + (l.sum || 0), 0);
  const out = ['IRON SHOP — замовлення з сайту', 'Товари:'];
  L.forEach(({ x, p, v, c, os, tx, s, unit, sum }, i) => {
    const split = optSplit(p, v, os);
    out.push(`${i + 1}. ${p.name} (${v.code ? v.code + ', ' : ''}${lc(v.label)}${c ? ', колір: ' + lc(c.label) : ''}, ${s.id === 'stock' ? 'в наявності' : 'під замовлення' + (s.lead ? ', ' + s.lead : '')})${os.map(o => ` + опція: ${lc(o.label)}${o.code ? ' (' + o.code + ')' : ''}`).join('')}${tx.length ? ` — напис: ${tx.map(([l, t]) => `${lc(l)} «${t}»`).join(', ')}` : ''} — ${x.qty} шт. × ${unit == null ? 'ціна за запитом' : money(unit)}${split ? ' (' + split + ')' : ''}${sum == null ? '' : ' = ' + money(sum)}`);
  });
  out.push(`Разом: ${money(total)}${DATA.vatIncluded ? ' з ПДВ' : ''}${known ? '' : ' + позиції за запитом'}`);
  out.push(f.delivery === 'np' ? `Доставка: Нова пошта — ${f.city}, ${f.branch}` : 'Доставка: самовивіз з виробництва');
  const pay = P[f.pay] || {};
  out.push(`Оплата: ${pay.label || f.pay}${f.pay === 'card' && pay.mode !== 'online' ? ' (надіслати посилання на оплату)' : ''}`);
  if (f.org) out.push(`Покупець — компанія, потрібен рахунок з ПДВ: ${f.org}`);
  if (f.comment) out.push(`Коментар: ${f.comment}`);
  return out.join('\n').slice(0, 3900);
}
function status(msg) { const s = $('#co-status'); s.textContent = msg; s.hidden = !msg; if (msg) s.focus({ preventScroll: false }); }

async function submitOrder(e) {
  e.preventDefault(); if (pending) return;
  status('');
  const form = $('#checkout');
  const val = n => (form.elements[n] && form.elements[n].value || '').trim();
  const f = { name: val('name'), phone: val('phone'), email: val('email'), city: val('city'), branch: val('branch'), org: val('org'), comment: val('comment'),
    delivery: (form.querySelector('input[name=delivery]:checked') || {}).value || 'np', pay: (form.querySelector('input[name=pay]:checked') || {}).value || 'invoice' };
  const digits = f.phone.replace(/\D/g, '');
  $('#co-phone').setCustomValidity(digits.length >= 10 && digits.length <= 15 && !/^(\d)\1+$/.test(digits) ? '' : 'Вкажіть номер телефону: від 10 до 15 цифр.');
  $('#co-name').setCustomValidity(f.name ? '' : 'Вкажіть ім’я.');
  if (!form.reportValidity()) return;
  if (val('website')) return;
  if (!lines().length) { renderCart(); return; }
  const data = new FormData();
  data.append('idempotencyKey', orderKey());
  data.append('service', 'other');
  data.append('phone', f.phone);
  data.append('name', f.name);
  if (f.email) data.append('email', f.email);
  data.append('comment', orderText(f));
  data.append('website', '');
  data.append('fillMs', String(Date.now() - openedAt));
  data.append('page', location.href.slice(0, 300));
  try { const s = window.IRONONE_SRC && window.IRONONE_SRC(); if (s) data.append('src', s); } catch {}
  data.append('lang', 'uk');
  pending = true; const btn = $('#co-submit'); btn.disabled = true; btn.textContent = 'Надсилаємо…';
  let response = null, result = null;
  try {
    for (let attempt = 0; attempt < 3; attempt++) {
      const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 30000);
      try { response = await fetch(ENDPOINT, { method: 'POST', body: data, signal: ctl.signal }); result = await response.json().catch(() => null); }
      catch { response = null; result = null; }
      finally { clearTimeout(t); }
      if (response && response.status < 500) break;
      await new Promise(r => setTimeout(r, 1500 * (attempt + 1)));
    }
    if (response && (response.status === 201 || response.status === 200) && result && result.ok) {
      const anyOrder = lines().some(l => l.s.id === 'order');
      resetOrderKey(); cart = []; saveCart(); form.reset(); syncDelivery(); renderPay();
      $('#cart-items').innerHTML = ''; $('#cart-total').hidden = true; form.hidden = true;
      const when = anyOrder ? 'підтвердить строк виготовлення' : 'підтвердить наявність і строк';
      const next = f.pay === 'card'
        ? `Менеджер зателефонує протягом 24 годин, ${when}, а потім надішле посилання на оплату карткою.`
        : `Менеджер зателефонує протягом 24 годин, ${when} та надішле рахунок або оформить накладений платіж.`;
      const done = $('#order-done');
      done.innerHTML = `<h3>Замовлення <span>${esc(result.num)}</span> прийнято</h3><p>${esc(next)}</p><p>Питання — за телефоном <a href="tel:+380730020111">+380 73 002 01 11</a>.</p>`;
      done.hidden = false; done.focus();
      try { if (typeof window.gtag_report_conversion === 'function') window.gtag_report_conversion(); } catch {}
      return;
    }
    if (result && result.retryable === false && result.code !== 'spam') resetOrderKey();
    if (result && result.field === 'phone') { $('#co-phone').setCustomValidity(result.message); $('#co-phone').reportValidity(); }
    status(result && result.message ? result.message + ' Дані залишилися у формі.'
      : response ? 'Не вдалося надіслати замовлення. Дані залишилися у формі. Повторіть спробу або зателефонуйте +380 73 002 01 11.'
      : 'Немає з’єднання із сервером. Перевірте інтернет і повторіть спробу. Дані залишилися у формі.');
  } finally { pending = false; btn.disabled = false; btn.textContent = 'Оформити замовлення'; }
}

/* ---------- події ---------- */
document.addEventListener('click', e => {
  const t = e.target;
  const tb = t.closest('[data-tab]'); if (tb) { setTab(tb.dataset.tab, true); return; }
  const ct = t.closest('[data-cat]'); if (ct) { setCat(ct.dataset.cat, true); return; }
  const op = t.closest('[data-open-product]'); if (op) { e.preventDefault(); openProduct(op.dataset.openProduct, { vid: op.dataset.v, cid: op.dataset.c }); return; }
  if (t.closest('[data-open-cart]')) { e.preventDefault(); openCart(); return; }
  const cl = t.closest('[data-close]'); if (cl) { const d = cl.closest('dialog'); if (d) d.close(); return; }
  const th = t.closest('[data-thumb]'); if (th) { const tr = $('#pd-track'); tr.scrollTo({ left: tr.clientWidth * +th.dataset.thumb, behavior: reduced() ? 'auto' : 'smooth' }); return; }
  const q = t.closest('[data-qty]'); if (q) { const i = $('#pd-qty'); i.value = Math.min(999, Math.max(1, (parseInt(i.value, 10) || 1) + +q.dataset.qty)); return; }
  const cq = t.closest('[data-cq]'); if (cq) { const x = cart[+cq.dataset.cq]; if (x) { x.qty = Math.min(999, Math.max(1, x.qty + +cq.dataset.d)); saveCart(); renderCart(); } return; }
  const rm = t.closest('[data-rm]'); if (rm) { cart.splice(+rm.dataset.rm, 1); saveCart(); renderCart(); return; }
  if (t.id === 'pd-add') {
    const qty = Math.min(999, Math.max(1, parseInt($('#pd-qty').value, 10) || 1));
    const r = readInputs(); if (!r.ok) { $('#pd-added').hidden = true; r.bad.focus(); return; }
    addToCart(cur.p.id, cur.vid, cur.cid, qty, cur.opts, r.texts); $('#pd-added').hidden = false; return;
  }
  if (t.closest('#pd-opt-more')) { const s = document.querySelector('.pd-optinfo'); if (s) { s.scrollIntoView({ behavior: reduced() ? 'auto' : 'smooth', block: 'start' }); s.focus({ preventScroll: true }); } return; }
  if (t.tagName === 'DIALOG') { const b = t.getBoundingClientRect(); if (e.clientX < b.left || e.clientX > b.right || e.clientY < b.top || e.clientY > b.bottom) t.close(); }
});
document.addEventListener('keydown', e => {
  const tb = e.target.closest && e.target.closest('[data-tab]'); if (!tb) return;
  const k = e.key; if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(k)) return;
  e.preventDefault();
  const i = TABS.indexOf(tb.dataset.tab), n = TABS.length;
  const next = TABS[k === 'Home' ? 0 : k === 'End' ? n - 1 : (i + (k === 'ArrowRight' ? 1 : -1) + n) % n];
  setTab(next, true); const b = document.querySelector(`[data-tab="${next}"]`); if (b) b.focus();
});
document.addEventListener('change', e => {
  const t = e.target;
  if (t.name === 'pd-variant') { cur.vid = t.value; renderColorChips(); renderGallery(false); updateProductPrice(); $('#pd-added').hidden = true; }
  if (t.name === 'pd-color') { cur.cid = t.value; renderGallery(false); updateProductPrice(); syncOptionThumbs(); $('#pd-added').hidden = true; }
  if (t.name === 'pd-opt') {   // опція змінює ціну, строк і фото: показуємо галерею з першого кадру (фото опції)
    cur.opts = [...document.querySelectorAll('input[name=pd-opt]:checked')].map(i => i.value);
    renderColorChips(); renderGallery(true); updateProductPrice(); $('#pd-added').hidden = true;
  }
  if (t.name === 'delivery') syncDelivery();
  if (t.dataset && t.dataset.cqi !== undefined) { const x = cart[+t.dataset.cqi]; if (x) { x.qty = Math.min(999, Math.max(1, parseInt(t.value, 10) || 1)); saveCart(); renderCart(); } }
  if (t.id === 'pd-qty') t.value = Math.min(999, Math.max(1, parseInt(t.value, 10) || 1));
});
document.addEventListener('input', e => {
  if (e.target.id === 'co-phone' || e.target.id === 'co-name') e.target.setCustomValidity('');
  if (e.target.dataset && e.target.dataset.in != null) { e.target.setAttribute('aria-invalid', 'false'); $('#pd-added').hidden = true; }
});
$('#pd-track').addEventListener('scroll', () => { zoomOff(); requestAnimationFrame(syncThumbs); }, { passive: true });

/* ---------- збільшення фото ---------- */
// Миша/тачпад: фото збільшується під курсором (у картці каталогу — зображення у високій якості).
// Дотик: у вікні виробу торкання вмикає збільшення в цій точці, повторне — вимикає.
const ZOOM_SEL = '.pc-media, #pd-track figure:not(.is-drawing)';
let zoomBox = null;
function zoomOff() { if (!zoomBox) return; const i = zoomBox.querySelector('img'); if (i) { i.style.transform = ''; i.style.transformOrigin = ''; } zoomBox.classList.remove('is-zoom'); zoomBox = null; }
function zoomAt(box, x, y) {
  const img = box.querySelector('img'); if (!img) return;
  if (zoomBox && zoomBox !== box) zoomOff();
  if (img.dataset.full && !img.dataset.hi) { img.dataset.hi = '1'; const hi = new Image(); hi.onload = () => { img.src = img.dataset.full; }; hi.src = img.dataset.full; }
  const r = box.getBoundingClientRect();
  img.style.transformOrigin = `${Math.min(100, Math.max(0, (x - r.left) / r.width * 100))}% ${Math.min(100, Math.max(0, (y - r.top) / r.height * 100))}%`;
  img.style.transform = `scale(${box.classList.contains('pc-media') ? 2 : 2.3})`;
  box.classList.add('is-zoom'); zoomBox = box;
}
document.addEventListener('pointermove', e => {
  if (e.pointerType !== 'mouse') return;
  const box = e.target.closest && e.target.closest(ZOOM_SEL);
  if (!box) { zoomOff(); return; }
  zoomAt(box, e.clientX, e.clientY);
}, { passive: true });
document.documentElement.addEventListener('pointerleave', zoomOff);
let tap = null;   // лише короткий дотик без зсуву: свайп між фото не вмикає збільшення
$('#pd-track').addEventListener('pointerdown', e => { if (e.pointerType !== 'mouse') tap = { x: e.clientX, y: e.clientY, t: Date.now() }; });
$('#pd-track').addEventListener('pointerup', e => {
  if (e.pointerType === 'mouse' || !tap) return;
  const ok = Math.hypot(e.clientX - tap.x, e.clientY - tap.y) < 10 && Date.now() - tap.t < 450; tap = null; if (!ok) return;
  const box = e.target.closest('#pd-track figure:not(.is-drawing)'); if (!box) return;
  if (zoomBox === box) zoomOff(); else zoomAt(box, e.clientX, e.clientY);
});
$('#pd-track').addEventListener('keydown', e => {
  const tr = e.currentTarget; if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
  e.preventDefault(); tr.scrollBy({ left: (e.key === 'ArrowRight' ? 1 : -1) * tr.clientWidth });
});
['product-dialog', 'cart-dialog'].forEach(id => $('#' + id).addEventListener('close', () => {
  zoomOff();
  if (location.hash && location.hash !== '#catalog') history.replaceState(null, '', tab === 'order' ? '#order' : location.pathname + location.search);
}));
$('#checkout').addEventListener('submit', submitOrder);
function route() {
  const h = decodeURIComponent(location.hash.slice(1));
  if (TABS.includes(h)) { if (h !== tab) setTab(h, false); return; }
  if (h === 'cart') openCart(); else if (h && product(h)) openProduct(h, {}, false);
}
window.addEventListener('hashchange', route);

/* ---------- старт ---------- */
cart = loadCart();
renderCount();
{
  const h = location.hash.slice(1); let saved = null; try { saved = sessionStorage.getItem(TAB_KEY); } catch {}
  tab = TABS.includes(h) ? h : TABS.includes(saved) ? saved : 'stock';
  let sc = null; try { sc = sessionStorage.getItem(CAT_KEY); } catch {}
  cat = new URLSearchParams(location.search).get('cat') || sc || 'all';
  document.querySelectorAll('[data-tab]').forEach(b => { const on = b.dataset.tab === tab; b.setAttribute('aria-selected', String(on)); b.tabIndex = on ? 0 : -1; });
}
fetch('/shop/products.json?v=' + DATA_VERSION, { cache: 'no-cache' })
  .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
  .then(d => { DATA = d; cart = cart.filter(x => product(x.pid)); saveCart(); if (cat !== 'all' && !usedCats().some(c => c.id === cat)) cat = 'all'; setTab(tab, false); renderPay(); syncDelivery(); route(); })
  .catch(() => { $('#product-grid').innerHTML = '<p class="shop-empty">Не вдалося завантажити вироби. Оновіть сторінку або зателефонуйте: <a href="tel:+380730020111">+380 73 002 01 11</a>.</p>'; });
})();
