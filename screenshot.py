import sys
import random
import time
import datetime
import pathlib
import zoneinfo

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

# --- Список сайтов ---
SITES = [
    {"name": "Spain", "url": "https://www.blsspainrussia.ru/moscow/", "expand": None, "click_text": None, "mode": "weekly"},
    {"name": "Germany", "url": "https://www.visametric.com/Russia/Germany/ru/p/sroki-rassmotrenia", "expand": "#collapse2", "click_text": None, "mode": "weekly"},
    {"name": "Italy_1", "url": "https://italyvms.com/", "expand": None, "click_text": "Да", "mode": "weekly"},
    {"name": "Italy_2", "url": "https://visa.almaviva-russia.ru/communications/details?id=1", "expand": None, "click_text": None, "mode": "weekly"},
    {
        "name": "France",
        # Сайт за Cloudflare, который режет запросы с серверов GitHub Actions.
        # Открываем через прокси Google-переводчика — как для UK
        "url": "https://france-visas.gouv.fr/ru/la-demarche",
        "nav_url": (
            "https://france-visas-gouv-fr.translate.goog/ru/la-demarche"
            "?_x_tr_sl=auto&_x_tr_tl=ru&_x_tr_hl=ru"
        ),
        "extra_wait": 5,
        "expand": None,
        "click_text": None,
        "mode": "weekly",
    },
    {
        "name": "Greece",
        "url": "https://ru-gr.gvcworld.eu/ru",
        "expand": None,
        "click_text": None,
        "mode": "weekly",
        "extra_wait": 10,
        "engine": "firefox",
        # Ищем именно слайд про 45 дней — а не просто упоминание срока
        "until_text": "45 ДНЕЙ",
    },
    {
        "name": "Japan",
        "url": "https://www.ru.emb-japan.go.jp/itpr_ru/visainfo.html",
        "expand": None,
        "click_text": None,
        "mode": "monthly",
        "extra_wait": 8,
        "engine": "firefox",
    },
    {
        "name": "United_Kingdom",
        # В адресной строке скриншота — оригинальный адрес,
        # открываем переведённую Google-версию
        "url": "https://www.gov.uk/standard-visitor/apply-standard-visitor-visa",
        "nav_url": (
            "https://www-gov-uk.translate.goog/standard-visitor/apply-standard-visitor-visa"
            "?_x_tr_sl=en&_x_tr_tl=ru&_x_tr_hl=ru"
        ),
        "extra_wait": 5,       # даём переводчику время отрендерить страницу
        "expand": None,
        "click_text": None,
        "mode": "monthly",
    },
]

BASE_DIR = pathlib.Path("screenshots")
now = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Moscow"))
timestamp = now.strftime("%Y-%m-%d_%H-%M")

mode = sys.argv[1] if len(sys.argv) > 1 else "weekly"
if mode not in ("weekly", "monthly"):
    raise SystemExit(f"Неизвестный режим: {mode}. Доступны: weekly, monthly")

sites = [s for s in SITES if s["mode"] == mode]

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

STEALTH_JS = """
    Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
    Object.defineProperty(navigator, 'languages', {get: () => ['ru-RU', 'ru', 'en']});
    Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
    window.chrome = {runtime: {}};
"""

def get_font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except OSError:
        return ImageFont.load_default()

def draw_browser_bar(img, url):
    BAR_H = 64
    canvas = Image.new("RGB", (img.width, img.height + BAR_H), (222, 225, 230))
    canvas.paste(img, (0, BAR_H))
    d = ImageDraw.Draw(canvas)
    for i, color in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        x0 = 20 + i * 30
        d.ellipse([x0, BAR_H // 2 - 8, x0 + 16, BAR_H // 2 + 8], fill=color)
    url_font = get_font(24)
    field = [140, 12, canvas.width - 140, BAR_H - 12]
    d.rounded_rectangle(field, radius=16, fill=(255, 255, 255))
    bbox = d.textbbox((0, 0), url, font=url_font)
    text_h = bbox[3] - bbox[1]
    d.text((field[0] + 16, (BAR_H - text_h) // 2 - bbox[1]), url, font=url_font, fill=(70, 70, 70))
    return canvas

def draw_stamp(img, text):
    draw = ImageDraw.Draw(img)
    font = get_font(36)
    padding = 25
    bbox = draw.textbbox((0, 0), text, font=font)
    text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x, y = img.width - text_w - padding, img.height - text_h - padding
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(overlay).rectangle([x - 12, y - 8, x + text_w + 12, y + text_h + 8], fill=(0, 0, 0, 160))
    img = Image.alpha_composite(img.convert("RGBA"), overlay)
    ImageDraw.Draw(img).text((x, y), text, font=font, fill=(255, 255, 255))
    return img.convert("RGB")

def cleanup_dir(dir_path: pathlib.Path, keep: int = 5):
    if not dir_path.exists():
        return
    files = sorted(
        list(dir_path.glob("*.png")) + list(dir_path.glob("*.jpg")),
        key=lambda f: f.stat().st_mtime,
    )
    to_delete = files[:-keep] if len(files) > keep else []
    for f in to_delete:
        try:
            f.unlink()
            print(f"[{dir_path.name}] удалён: {f.name}")
        except Exception as e:
            print(f"[{dir_path.name}] не удалось удалить {f.name}: {e}")

def expand_section(page, selector):
    try:
        page.click(f'a[href="{selector}"], [data-target="{selector}"]', timeout=5000)
    except Exception:
        pass
    page.evaluate(f"""
        const el = document.querySelector('{selector}');
        if (el) {{
            el.classList.add('show', 'in');
            el.style.display = 'block';
            el.style.height = 'auto';
            el.scrollIntoView();
        }}
    """)
    page.wait_for_timeout(1000)

def click_button_with_text(page, text):
    page.wait_for_timeout(2000)
    try:
        candidates = page.get_by_text(text, exact=True)
        for i in range(candidates.count()):
            el = candidates.nth(i)
            if el.is_visible():
                el.click()
                page.wait_for_timeout(2000)
                print(f"Кликнул по '{text}'")
                return
    except Exception:
        pass
    print(f"Кнопку '{text}' не нашёл — снимаю как есть")

def human_pause(lo=1.0, hi=3.0):
    time.sleep(random.uniform(lo, hi))

# --- Распознавание страницы проверки Cloudflare ---
CHALLENGE_MARKERS = [
    "one moment please",
    "just a moment",
    "erreur 503",
    "checking if the site connection is secure",
    "подтвердите, что вы человек",
]

def page_is_challenge(page):
    try:
        body = page.evaluate("document.body ? document.body.innerText.toLowerCase() : ''")
    except Exception:
        return False
    return any(m in body for m in CHALLENGE_MARKERS)

def try_pass_cloudflare(page, name, max_wait=90):
    """Если сайт отдал страницу проверки Cloudflare — ждём автопрохождения
    и пробуем кликнуть чекбокс Turnstile. Возвращает True, если проверка позади."""
    if not page_is_challenge(page):
        return True

    print(f"{name}: Cloudflare-проверка — жду до {max_wait} с и пробую кликнуть чекбокс")
    deadline = time.time() + max_wait
    clicked = False

    while time.time() < deadline:
        if not clicked:
            try:
                for frame_el in page.query_selector_all("iframe"):
                    box = frame_el.bounding_box()
                    if not box:
                        continue
                    # виджет проверки — маленький прямоугольник
                    if 150 <= box["width"] <= 400 and 40 <= box["height"] <= 220:
                        page.mouse.click(box["x"] + 30, box["y"] + box["height"] / 2)
                        clicked = True
                        print(f"{name}: клик по области проверки ({box['width']:.0f}x{box['height']:.0f})")
                        break
            except Exception as e:
                print(f"{name}: клик по чекбоксу не вышел: {e}")

        page.wait_for_timeout(5000)
        if not page_is_challenge(page):
            print(f"{name}: проверка Cloudflare пройдена")
            return True

    print(f"{name}: Cloudflare не пройден за {max_wait} с")
    return False

# Текст верхней полосы страницы — ТОЛЬКО реально видимые элементы.
# checkVisibility отсекает opacity:0 / visibility:hidden / display:none,
# проверка по left/right отсекает слайды, сдвинутые transform'ом за экран.
BAND_TEXT_JS = """
() => {
    const parts = [];
    const all = document.querySelectorAll('body *');
    for (const el of all) {
        const r = el.getBoundingClientRect();
        if (r.top < -10 || r.top > 170) continue;
        if (r.height <= 0 || r.width <= 0) continue;
        if (r.right <= 0 || r.left >= window.innerWidth) continue;
        let visible = true;
        if (el.checkVisibility) {
            visible = el.checkVisibility({
                opacityProperty: true,
                visibilityProperty: true,
                contentVisibilityAuto: true,
            });
        } else {
            const style = window.getComputedStyle(el);
            visible = style.display !== 'none'
                && style.visibility !== 'hidden'
                && parseFloat(style.opacity || '1') > 0.05;
        }
        if (!visible) continue;
        const t = (el.textContent || '').trim();
        if (t && el.children.length === 0) {
            parts.push(t);
        }
    }
    return parts.join(' | ').slice(0, 2000);
}
"""

def band_text(page):
    return page.evaluate(BAND_TEXT_JS)

def band_has_text(page, needle):
    return needle.lower() in (band_text(page) or "").lower()

# Ищем маленькие кликабельные элементы у краёв верхней части страницы —
# стрелки ленты объявлений, независимо от того, как они названы в коде
ARROW_JS = """
() => {
    const out = [];
    const all = document.querySelectorAll('a, button, div, span, i, svg');
    for (const el of all) {
        const r = el.getBoundingClientRect();
        if (r.width < 8 || r.height < 8 || r.width > 90 || r.height > 90) continue;
        if (r.top < -50 || r.top > 350) continue;
        const nearLeft = r.left <= 120;
        const nearRight = (window.innerWidth - r.right) <= 120;
        if (!nearLeft && !nearRight) continue;
        const cls = (typeof el.className === 'string' ? el.className : (el.className && el.className.baseVal) || '');
        const id = el.id || '';
        const aria = el.getAttribute('aria-label') || '';
        const mark = (cls + ' ' + id + ' ' + aria).toLowerCase();
        if (/next|prev|arrow|carousel|slider|slide|chevron|control|nav|angle|left|right/i.test(mark)
            || el.tagName === 'BUTTON' || el.tagName === 'A') {
            out.push({
                x: Math.round(r.left + r.width / 2),
                y: Math.round(r.top + r.height / 2),
                cls: ((cls || el.tagName) + '|' + id + '|' + aria).slice(0, 80),
            });
        }
    }
    return out;
}
"""

# Останавливаем автопрокрутку каруселей (Swiper и похожие), чтобы найденный
# слайд не сменился, пока делается скриншот
PAUSE_CAROUSEL_JS = """
() => {
    let stopped = 0;
    for (const el of document.querySelectorAll('[class*="swiper"], [class*="carousel"], [class*="slider"]')) {
        if (el.swiper && el.swiper.autoplay) {
            try { el.swiper.autoplay.stop(); stopped += 1; } catch (e) {}
        }
    }
    return stopped;
}
"""

def pause_carousels(page):
    try:
        stopped = page.evaluate(PAUSE_CAROUSEL_JS)
        if stopped:
            print(f"Автопрокрутка остановлена у {stopped} каруселей")
    except Exception:
        pass

def cycle_to_text(page, needle, max_steps=30):
    """Кликает стрелку 'вперёд', пока в верхней полосе не появится needle."""
    if band_has_text(page, needle):
        print(f"Текст '{needle}' уже в ленте — снимаем сразу")
        pause_carousels(page)
        page.wait_for_timeout(2000)
        return True

    for step in range(1, max_steps + 1):
        points = page.evaluate(ARROW_JS)
        print(f"Шаг {step}: стрелок найдено {len(points)}"
              + (": " + "; ".join(p["cls"] for p in points[:8]) if points else ""))
        print(f"  лента сейчас: {band_text(page)[:150]!r}")

        moved = False
        width = page.viewport_size["width"]

        # Сначала стрелки справа («вперёд»), затем слева
        for side in ("right", "left"):
            for p in points:
                if side == "right" and p["x"] <= width / 2:
                    continue
                if side == "left" and p["x"] > width / 2:
                    continue
                try:
                    page.mouse.click(p["x"], p["y"])
                    page.wait_for_timeout(2000)
                    if band_has_text(page, needle):
                        print(f"Целевой слайд в ленте найден на шаге {step} (клик по {p['cls']})")
                        pause_carousels(page)
                        page.wait_for_timeout(2000)  # даём анимации слайда доиграть
                        return True
                    moved = True
                    break
                except Exception:
                    continue
            if moved:
                break

        # Запасной способ — клавиатура
        if not moved:
            try:
                page.keyboard.press("ArrowRight")
                page.wait_for_timeout(2000)
                if band_has_text(page, needle):
                    print(f"Целевой слайд в ленте найден на шаге {step} (ArrowRight)")
                    pause_carousels(page)
                    page.wait_for_timeout(2000)
                    return True
                moved = True
            except Exception:
                pass

        if not moved:
            print("Стрелки не нашлись — снимаю страницу как есть")
            return False

    print(f"Прошёл {max_steps} шагов, но '{needle}' в ленте не появился — снимаю как есть")
    return False

saved_files = []

for site in sites:
    name, url = site["name"], site["url"]
    out_dir = BASE_DIR / name
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = out_dir / f"{name}_{timestamp}.png"
    engine = site.get("engine", "chromium")
    # Открываем nav_url, если задан (например, Google-перевод), иначе оригинал
    nav_url = site.get("nav_url", url)

    try:
        with sync_playwright() as p:
            if engine == "firefox":
                browser = p.firefox.launch(headless=True)
            else:
                browser = p.chromium.launch(
                    headless=True,
                    args=[
                        "--disable-blink-features=AutomationControlled",
                        "--no-sandbox",
                        "--disable-dev-shm-usage",
                    ],
                )
            page = browser.new_page(
                viewport={"width": 1920, "height": 1080},
                locale="ru-RU",
                user_agent=USER_AGENT,
                extra_http_headers={"Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8"},
            )
            page.add_init_script(STEALTH_JS)

            page.goto(nav_url, wait_until="domcontentloaded", timeout=90000)
            human_pause(3, 6)

            # Сайт за Cloudflare (как france-visas.gouv.fr) может отдать страницу
            # проверки вместо контента. Ждём и пробуем пройти её до ожидания сети.
            if not try_pass_cloudflare(page, name):
                print(f"{name}: на скрине будет страница проверки Cloudflare")

            # Сеть на некоторых сайтах (например, france-visas.gouv.fr) постоянно
            # шумит фоновыми запросами, и networkidle может не наступить вовсе.
            # Не падаем: если за 30 секунд «тишина» не случилась — снимаем как есть.
            try:
                page.wait_for_load_state("networkidle", timeout=30000)
            except Exception:
                print(f"{name}: networkidle не дождались (фон сайта шумит) — снимаем как есть")

            if site.get("extra_wait"):
                human_pause(site["extra_wait"], site["extra_wait"] + 5)
                page.mouse.wheel(0, 400)
                human_pause(1, 2)
                page.mouse.wheel(0, -200)
                # после скролла вернуть вид в самое начало,
                # чтобы верх страницы был в кадре
                page.evaluate("window.scrollTo(0, 0)")
                page.wait_for_timeout(1000)

            if site.get("until_text"):
                cycle_to_text(page, site["until_text"])

            if site.get("expand"):
                expand_section(page, site["expand"])

            if site.get("click_text"):
                click_button_with_text(page, site["click_text"])

            lang = page.evaluate("document.documentElement.lang || '(не указан)'")
            title = page.title()
            print(f"{name}: язык={lang}, заголовок={title!r}")

            body_text = page.evaluate("document.body ? document.body.innerText.slice(0, 600) : ''")
            if "Access Denied" in body_text or "Web Page Blocked" in body_text:
                print(f"{name}: ПОХОЖЕ, СТРАНИЦА ЗАБЛОКИРОВАНА WAF")

            # Диагностика перевода: печатаем начало текста страницы
            if site.get("nav_url"):
                print(f"{name}: начало текста страницы: {body_text[:150]!r}")

            page.screenshot(path=str(filename), full_page=True)
            browser.close()

        if not filename.exists():
            print(f"{name}: файл не создан — пропускаем")
            continue

        img = Image.open(filename).convert("RGB")
        img = draw_browser_bar(img, url)   # в адресной строке — оригинальный URL
        img = draw_stamp(img, now.strftime("%d.%m.%Y %H:%M"))
        img.save(filename)
        print(f"Скриншот сохранён: {filename}")

        # Длинные страницы дают огромный PNG. Если файл подступает к лимиту
        # Telegram (50 МБ), пересохраняем в JPEG — размер падает в разы
        if filename.stat().st_size > 40 * 1024 * 1024:
            jpg = filename.with_suffix(".jpg")
            img.save(jpg, quality=80, optimize=True)
            filename.unlink()
            filename = jpg
            print(f"PNG больше 40 МБ — пересохранил в JPEG: {jpg.name} "
                  f"({jpg.stat().st_size / (1024 * 1024):.1f} МБ)")

        saved_files.append(str(filename))
        cleanup_dir(out_dir, keep=5)  # оставляем 5 самых свежих скринов

    except Exception as e:
        print(f"ОШИБКА на {name}: {e}")
        print("Пропускаю этот сайт, продолжаю остальные")

with open("shots_list.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(saved_files))
print(f"Готово: {len(saved_files)} скриншотов, режим {mode}")
