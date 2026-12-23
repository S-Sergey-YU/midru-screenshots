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
    {
        "name": "Spain",
        "url": "https://www.blsspainrussia.ru/moscow/",
        "expand": None,
        "click_text": None,
        "mode": "weekly",
    },
    {
        "name": "Germany",
        "url": "https://www.visametric.com/Russia/Germany/ru/p/sroki-rassmotrenia",
        "expand": "#collapse2",
        "click_text": None,
        "mode": "weekly",
    },
    {
        "name": "Italy_1",
        "url": "https://italyvms.com/",
        "expand": None,
        "click_text": "Да",
        "mode": "weekly",
    },
    {
        "name": "Italy_2",
        "url": "https://visa.almaviva-russia.ru/communications/details?id=1",
        "expand": None,
        "click_text": None,
        "mode": "weekly",
    },
    {
        "name": "France",
        "url": "https://france-visas.gouv.fr/ru/la-demarche",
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
        "extra_wait": 10,      # греем паузу: WAF сайта проверяет поведение
        "engine": "firefox",   # другой TLS-отпечаток — меньше похоже на бота
        "until_text": "СРОК РАССМОТРЕНИЯ",  # листать карусель до этого текста
    },
    {
        "name": "Japan",
        "url": "https://www.ru.emb-japan.go.jp/itpr_ru/visainfo.html",
        "expand": None,
        "click_text": None,
        "mode": "monthly",
    },
    {
        "name": "United_Kingdom",
        "url": "https://www.gov.uk/standard-visitor/apply-standard-visitor-visa",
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

# Реалистичный User-Agent свежей версии Chrome под Linux
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Скрипт, маскирующий автоматизацию: убирает webdriver и прочие метки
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

def page_has_text(page, needle):
    return page.evaluate(
        "(n) => document.body && document.body.innerText.toLowerCase().includes(n.toLowerCase())",
        needle,
    )

def cycle_to_text(page, needle, max_steps=15):
    """Жмёт стрелку карусели 'вперёд', пока на странице не появится needle."""
    if page_has_text(page, needle):
        print(f"Текст '{needle}' уже на странице — карусель не трогаю")
        return

    # Типовые селекторы стрелки «вперёд» у популярных слайдеров
    next_selectors = [
        ".swiper-button-next",
        ".slick-next",
        ".owl-next",
        ".carousel-control-next",
        ".n2-ss-next",
        'button[aria-label*="next" i]',
        'a[aria-label*="next" i]',
        '[class*="next" i][class*="arrow" i]',
        '[class*="next" i][class*="btn" i]',
        '[class*="arrow" i][class*="right" i]',
    ]

    for step in range(1, max_steps + 1):
        clicked = False
        for sel in next_selectors:
            try:
                els = page.locator(sel)
                count = min(els.count(), 5)
                for i in range(count):
                    el = els.nth(i)
                    if el.is_visible():
                        el.click()
                        page.wait_for_timeout(1500)
                        clicked = True
                        break
            except Exception:
                continue
            if clicked:
                break

        if not clicked:
            # Запасной способ: стрелка вправо с клавиатуры
            try:
                page.keyboard.press("ArrowRight")
                page.wait_for_timeout(1500)
                clicked = True
            except Exception:
                pass

        if page_has_text(page, needle):
            print(f"Карусель докручена за {step} шаг(ов), текст найден")
            return
        if not clicked:
            print(f"Стрелку не нашёл и клавиша не сработала — снимаю как есть")
            return

    print(f"Прокрутил {max_steps} слайдов, но '{needle}' не нашёл — снимаю как есть")

saved_files = []

for site in sites:
    name, url = site["name"], site["url"]
    out_dir = BASE_DIR / name
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = out_dir / f"{name}_{timestamp}.png"
    engine = site.get("engine", "chromium")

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

            page.goto(url, wait_until="domcontentloaded", timeout=90000)
            human_pause(3, 6)
            page.wait_for_load_state("networkidle", timeout=60000)

            if site.get("extra_wait"):
                human_pause(site["extra_wait"], site["extra_wait"] + 5)
                page.mouse.wheel(0, 400)
                human_pause(1, 2)
                page.mouse.wheel(0, -200)

            if site.get("until_text"):
                cycle_to_text(page, site["until_text"])

            if site.get("expand"):
                expand_section(page, site["expand"])

            if site.get("click_text"):
                click_button_with_text(page, site["click_text"])

            lang = page.evaluate("document.documentElement.lang || '(не указан)'")
            title = page.title()
            print(f"{name}: язык={lang}, заголовок={title!r}")

            body_text = page.evaluate("document.body ? document.body.innerText.slice(0, 500) : ''")
            if "Web Page Blocked" in body_text or "Access Denied" in body_text:
                print(f"{name}: ПОХОЖЕ, СТРАНИЦА ЗАБЛОКИРОВАНА WAF")

            page.screenshot(path=str(filename), full_page=True)
            browser.close()

        img = Image.open(filename).convert("RGB")
        img = draw_browser_bar(img, url)
        img = draw_stamp(img, now.strftime("%d.%m.%Y %H:%M"))
        img.save(filename)
        print(f"Скриншот сохранён: {filename}")
        saved_files.append(str(filename))

    except Exception as e:
        print(f"ОШИБКА на {name}: {e}")
        print("Пропускаю этот сайт, продолжаю остальные")

with open("shots_list.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(saved_files))
print(f"Готово: {len(saved_files)} скриншотов, режим {mode}")
