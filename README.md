# ironbuild.org — сайт IRON ONE и магазин Iron Shop

Исходники того, что Claude добавил и ведёт на ironbuild.org: главная страница (с 05.12.2026), магазин Iron Shop, сборка сайта для Netlify и 3D-сцены, из которых сделаны фото товаров.

## Что где лежит

| Путь | Что это |
|---|---|
| `netlify.toml` | Команда сборки для Netlify (проект `zesty-elf-15ddae`, site id `63bc7565-afcd-4c7d-91d7-c1eb576fe7fc`). |
| `_build/build.mjs` | Сборка: скачивает текущий живой сайт целиком, добавляет «Iron Shop» в меню всех страниц, вносит точечные правки текста и кладёт поверх файлы из `_build/managed/`. |
| `_build/config.json` | Адрес сайта, пункт меню и `textPatches` — точечные правки текста на скачанных страницах. |
| `_build/managed/` | Файлы, которые всегда берутся отсюда: главная `index.html` + `home.css`, магазин `shop.html`, `shop/shop.js`, `shop/shop.css`, `shop/nav.css`, `shop/products.json`, `shop/img/`. |
| `_build/archive/` | Копия прежней главной (до 05.12.2026), чтобы её можно было вернуть. |
| `render/` | 3D-сцена стойки 007 (three.js, рендер в headless Chrome) и экспорт фото в WebP. |
| `tools/serve.py` | Локальный сервер для проверки (понимает адреса без `.html`). |
| `tests/` | Проверки в браузере (Playwright): главная, заказ в магазине, категории, шафа. |

## Как устроена сборка

Главная страница с 05.12.2026 лежит здесь: `_build/managed/index.html` и `_build/managed/home.css`. Остальных страниц («Наше виробництво» и т. д.) в репозитории **нет**: сайт делали в другом месте. Поэтому сборка на Netlify каждый раз скачивает живой ironbuild.org как есть и добавляет к нему наши файлы:

1. Скачиваются все страницы, стили, скрипты и картинки сайта.
2. В шапку каждой страницы добавляются пункт «Iron Shop» и кнопка магазина для телефонов (`/shop/nav.css`). Повторная сборка ничего не дублирует.
3. Применяются `textPatches` из `config.json` (например, на «Наше виробництво» токарка Ø400 вместо Ø300). Если старый текст не найден и нового тоже нет — только предупреждение в логе.
4. Поверх кладётся `_build/managed/` — главная, `/shop`, `/shop.html` и `/shop/*` всегда берутся отсюда.
5. Если что-то обязательное не скачалось, сборка падает, и на сайте остаётся прошлая версия.

**Важно:** публиковать ironbuild.org только из этого репозитория. Если кто-то выложит сайт из своей копии, магазин пропадёт до следующей публикации отсюда.

## Как опубликовать

Вариант 1 — автоматически. В Netlify: проект `zesty-elf-15ddae` → Site configuration → Build & deploy → Link repository → этот репозиторий, ветка `main`. После этого каждый push в `main` публикует сайт.

Вариант 2 — вручную:
- через Netlify-коннектор (операция `deploy-site` с site id выше), из корня репозитория;
- или Netlify CLI: `netlify deploy --build --prod --site 63bc7565-afcd-4c7d-91d7-c1eb576fe7fc`.

После публикации проверьте https://ironbuild.org/shop и https://ironbuild.org/shop/products.json.

### Каталог (с 05.12.2026)

- Все товары — одной сеткой карточек (на телефоне — по две в ряд, без описания и характеристик: они в окне товара). Категория подписана на карточке, фильтр — кнопками категорий.
- Фото увеличиваются под курсором мыши (в карточке подгружается полноразмерное фото); на телефоне в окне товара — касанием (повторное касание — обратно). Код — в `shop.js`, раздел «збільшення фото».

## Главная страница

`_build/managed/index.html` — статическая страница, без сборщика. Стили новых блоков — `home.css` (подключён последним, после стилей живого сайта). Скрипты живого сайта подключены как были и скачиваются с ironbuild.org: `app.js` (заявка в IronFlow, спецтехника), `dxf-core.js` + `dxf-ui.js` (DXF-калькулятор), `entrance.js` (заставка), `motion.js`, `src.js` (метки рекламы). Поэтому на странице обязаны остаться элементы, которые они ищут: форма `#quote-form` со всеми полями (в том числе ловушка `_honey`), `#equipment-list`, `#privacy`, блок `#calculator`, `#brand-intro` / `#skip-intro` / `#replay-intro`, `.motion-toggle`, `.hero`.

- Факты на главной — только подтверждённые владельцем (список — в `CLAUDE.md`). Новый факт сначала согласуем.
- Фото цеха берутся с живого сайта: `/production/*.webp`.
- Вернуть прежнюю главную: скопировать `_build/archive/index-2026-12-05.html` в `_build/managed/index.html` и опубликовать.
- Если менялся `home.css`, поднимите `?v=` у него в `index.html`.

## Как добавить товар

Все товары, категории и цены — в `_build/managed/shop/products.json`.

- **Категория:** у товара поле `category` = `id` из списка `categories`. Новую категорию добавьте в `categories` (`{"id": "...", "label": "..."}`); кнопка появится сама, когда в ней будет первый товар. Товар без категории попадает в «Інше». Категорию для нового товара согласуем с владельцем при добавлении.
- **Варианты** (`variants`): `id`, `label`, `short`, `support`, `code`, `price` (грн с НДС), `dims`, `height`, `mass`, `note`.
- **Цвета** (`colors`): `id`, `label`, `hex`.
- **Наличие** (`availability`): `inStock` — список пар `[вариант, цвет]`, которые есть на складе; всё остальное считается «Під замовлення» со сроком `leadTime`.
- **Картинка карточки** на каждой вкладке (`cards.stock`, `cards.order`): пара `[вариант, цвет]`.
- **Фото** (`media`): шаблон пути `/shop/img/<товар>-{color}-{view}`, список ракурсов `views.feet` и дополнительные картинки `extra` (например, чертёж). Для каждого `view` нужны файлы `.webp` (1200 × 1600) и `-sm.webp` (640 × 853).
- **Тексты:** `tagline`, `facts`, `description`, `specs`, `kit`, `notIncluded`, `safety`.

После правок поднимите `DATA_VERSION` в `shop/shop.js`. Если менялись `shop.js` или `shop.css`, поднимите и `?v=` у них в `shop.html`, чтобы браузеры не взяли старую версию из кэша.

Заказы с сайта уходят в Supabase-функцию `site-lead`: заявка попадает в IronFlow («Заявки із сайту»), менеджеру приходит письмо. Саму функцию здесь не трогаем: она собирается в другом проекте.

## Фото товара (3D-сцена)

```bash
cd render
npm install                      # three, шрифты Manrope и Michroma
python3 ../tools/serve.py . 8790 &
# CHROME=/путь/к/chrome — если Playwright должен взять системный Chrome
python3 render.py '{"jobs":[{"view":"hero","color":"white","support":"feet","passes":48,"exposure":0.76,"name":"rack-007-white-hero"}]}'
python3 export.py out            # виньетка, зерно, WebP → _build/managed/shop/img
```

- Студия одна для всех кадров: камера стоит, стойка поворачивается, как на поворотном столе.
- Ракурсы: `hero`, `dims` (с размерами), `side`, `back`, `top`, `base`; детали — с небольшой глубиной резкости.
- Цвета: `white`, `ral7026`, `black`.
- Логотип IRON ONE вырезан лазером насквозь, поэтому на всех цветах это тёмные прорези.
- Фото стойки на колёсах не делаем: так решил владелец. Для версии на колёсах показываются те же ракурсы.
- Новые фото публикуем только после того, как их одобрит владелец.
- Шафа IRON CUSTOMS: сцена `render/cabinet.html` (`"page": "cabinet.html"` в задании для `render.py`). Прорези в накладках — настоящие контуры из `render/tex/cabinet_shapes.json`; если меняется надпись, эмблема или ручка, перегенерируйте их: `python3 cabinet_shapes.py`.

## Фото медальниц

Медальницы — 3D-рендер в Blender Cycles: стальная пластина 2 мм в RAL 7026 на стене, свет из окна. Силуэт каждого рисунка взят с фото владельца (`render/medal_src/`, чёрное изделие на белом), ширина — 450 мм.

```bash
cd render
python3 medal_trace.py medal_src medal_shapes.json          # силуэты → контуры в мм
../.bpyenv/bin/python medal_render.py '{"shapes":"medal_shapes.json","out":"out_medal","samples":24,"jobs":[{"design":"moi-peremohy","view":"hero","name":"medal-hanger-ral7026-moi-peremohy"}]}'
python3 export.py out_medal                                  # виньетка, зерно, WebP → _build/managed/shop/img
```

- Кадры на рисунок: `hero` → `medal-hanger-ral7026-<рисунок>`, `front` (с размером 450 мм) → `…-dims`, `detail` (крупный план) → `…-detail`. Один кадр — около 1,5–2 минут.
- Новый рисунок: фото в `medal_src/<slug>.jpg`, трассировка, рендер трёх кадров и вариант в `products.json` (`support` = slug, в `media.views` — три кадра).

## Фотореалистичный рендер (Blender Cycles)

Фотореалистичные фото товаров считаются в Blender: та же студия и те же ракурсы, что в three.js-сценах, но с настоящим светом, отражениями и тенями. На сайт они попадают только после одобрения владельца. Сейчас в магазине — рендеры Blender (одобрены 05.12.2026): шафа 6 кадров, стойка 18.

```bash
cd render
uv venv ../.bpyenv --python 3.13 && VIRTUAL_ENV=../.bpyenv uv pip install bpy==5.3.0 pillow
python3 ../tools/serve.py . 8790 &
python3 export_glb.py                 # сцены → glb/ (студия, стойка, шафа закрыта/открыта) + glb/views.json
../.bpyenv/bin/python blender_render.py '{"product":"cabinet","samples":40,"exposure":-0.85,"key":500,"fill":120,"top":70,"world":0.18,"ao_min":0.15,"ao_dist":0.008,"jobs":[{"view":"hero","color":"black","name":"cabinet-iron-customs-black-hero"}]}'
python3 export.py out_cycles          # виньетка, зерно, WebP → _build/managed/shop/img
python3 export.py out_cycles /tmp/prev # то же, но в отдельную папку — для превью владельцу
```

- `product`: `rack` (цвета `white`, `ral7026`, `black`; ракурсы hero, dims, side, back, top, base) или `cabinet` (`black`; hero, front, open, dims, emblem, lettering).
- Один кадр 1200 × 1600 считается около 2–3 минут на 2 ядрах процессора.
- Размеры на кадре `dims` рисуются поверх рендера (шрифт Manrope из `render/tex`).

## Проверка перед публикацией

```bash
node _build/build.mjs                       # нужен доступ к ironbuild.org
# или с локальной копией сайта: MIRROR_ORIGIN=http://127.0.0.1:8766 node _build/build.mjs
python3 tools/serve.py dist 8767 &
python3 tests/e2e_home.py                   # главная: заставка, DXF → заявка, кнопки услуг, спецтехника, отправка (запрос перехватывается)
python3 tests/e2e_medal.py                  # медальница: категория, 10 рисунков, смена фото, заказ с кодом рисунка
python3 tests/e2e_order.py                  # вкладки, карточка, корзина, заказ (запрос перехватывается, на сервер не уходит)
python3 tests/e2e_categories.py             # категории, ссылки ?cat= и #order, телефон
```
