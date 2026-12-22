import datetime
import pathlib
import zoneinfo

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

# --- Список сайтов ---
SITES = [
    {
        "name": "bls_moscow",
        "url": "https://www.blsspainrussia.ru/moscow/",
        "lang_texts": None,
        "expand": None,
        "slide_text": None,
        "click_text": None,
    },
    {
        "name": "visametric_de",
        "url": "https://www.visametric.com/Russia/Germany/ru/p/sroki-rassmotrenia",
        "lang_texts": None,
        "expand": "#collapse2",
        "slide_text": None,
        "click_text": None,
    },
    {
        "name": "Italy_1",
        "url": "https://italyvms.com/",
        "lang_texts": None,
        "expand": None,
        "slide_text": None,
        "click_text": "Да",
    },
    {
        "name": "Italy_2",
        "url": "https://visa.almaviva-russia.ru/",
        "lang_texts": ["Русский", "RU", "ru", "RUS", "Рус", "Russian"],
        "expand": None,
        "slide_text": ["Срок обработки заявок на визу", "45"],
        "click_text": None,
    },
    {
        "name": "France",
        "url": "https://france-visas.gouv.fr/ru/la-demarche",
        "lang_texts": None,
        "expand": None,
        "slide_text": None,
        "click_text": None,
    },
]

BASE_DIR = pathlib.Path("screenshots")
now = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Moscow"))
timestamp = now.strftime("%Y-%m-%d_%H-%M")

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def get_font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except OSError:
        return ImageFont.load_default()

def draw_browser_bar(img, url):
    """Добавляет сверху серую панель с адресом сайта, как в браузере."""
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
    d.text((field[0] + 16, (BAR_H - text_h) // 2 - bbox[1]), url,
           font=url_font, fill=(70, 70, 70))
    return canvas

def draw_stamp(img, text):
    """Дата и время в правом нижнем углу."""
    draw = ImageDraw.Draw(img)
    font = get_font(36)
    padding = 25
    bbox = draw.textbbox((0, 0), text, font=font)
    text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x, y = img.width - text_w - padding, img.height - text_h - padding

    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(overlay).rectangle(
        [x - 12, y - 8, x + text_w + 12, y + text_h + 8], fill=(0, 0, 0, 160))
    img = Image.alpha_composite(img.convert("RGBA"), overlay)
    ImageDraw.Draw(img).text((x, y), text, font=font, fill=(255, 255, 255))
    return img.convert("RGB")

def expand_section(page, selector):
    """Раскрывает свёрнутый блок (аккордеон) перед снимком."""
    try:
        page.click(f'a[href="{selector}"], [data-target="{selector}"]',
                   timeout=5000)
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

def select_language(page, texts):
    """Кликает по переключателю языка; кликает и по родителю, если сам текст не кликабелен."""
    page.wait_for_timeout(2000)  # даём сайту дорисоваться

    for t in texts:
        try:
            els = page.get_by_text(t, exact=True)
            for i in range(els.count()):
                el = els.nth(i)
                if el.is_visible():
                    # Пробуем кликнуть по самому элементу...
                    try:
                        el.click(timeout=2000)
                        page.wait_for_timeout(2000)
                        print(f"Выбрал язык: '{t}'")
                        return
                    except Exception:
                        # ...а если не кликабелен — по его родителю
                        try:
                            el.locator("xpath=..").click(timeout=2000)
                            page.wait_for_timeout(2000)
                            print(f"Выбрал язык через родителя: '{t}'")
                            return
                        except Exception:
                            pass
        except Exception:
            pass

    print(f"Переключатель языка не нашёл среди {texts} — надеюсь на настройки браузера")

def show_slide_with_text(page, texts, max_clicks=15):
    """Выбирает плашку карусели с нужным названием."""
    if isinstance(texts, str):
        texts = [texts]

    # 1) Пробуем кликнуть прямо по названию плашки
    for t in texts:
        try:
            el = page.get_by_text(t, exact=True).first
            if el.is_visible():
                el.click()
                page.wait_for_timeout(1500)
                print(f"Кликнул по плашке '{t}'")
                return
        except Exception:
            pass

    # 2) Листаем карусель стрелками, пока нужный текст не станет видимым
    next_selectors = [
        ".slick-next", ".owl-next", ".swiper-button-next",
        ".carousel-control-next", "[class*='next']",
    ]

    def any_text_visible():
        for t in texts:
            try:
                if page.get_by_text(t, exact=True).first.is_visible():
                    return True
            except Exception:
                pass
        return False

    for _ in range(max_clicks):
        if any_text_visible():
            print(f"Плашка с текстом {texts} видна")
            break

        clicked = False
        for sel in next_selectors:
            try:
                arrows = page.locator(sel)
                if arrows.count() == 0:
                    continue
                for i in range(arrows.count()):
                    if arrows.nth(i).is_visible():
                        arrows.nth(i).click()
                        page.wait_for_timeout(800)
                        clicked = True
                        break
            except Exception:
                continue
            if clicked:
                break

        if not clicked:
            print("Стрелок не нашёл — оставляю страницу как есть")
            break
    else:
        print(f"Текст {texts} так и не появился за {max_clicks} кликов")

def click_button_with_text(page, text):
    """Кликает по кнопке/ссылке с точным текстом (например, 'Да' в попапе)."""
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

    try:
        fallback = page.locator(f"button:has-text('{text}'), a:has-text('{text}')")
        for i in range(fallback.count()):
            el = fallback.nth(i)
            if el.is_visible():
                el.click()
                page.wait_for_timeout(2000)
                print(f"Кликнул по кнопке с '{text}' (запасной вариант)")
                return
    except Exception:
        pass

    print(f"Кнопку '{text}' не нашёл — снимаю страницу как есть")

for site in SITES:
    name, url = site["name"], site["url"]

    out_dir = BASE_DIR / name
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = out_dir / f"{name}_{timestamp}.png"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            # Говорим браузеру, что мы «русский пользователь»:
            # многие сайты выбирают язык по этим настройкам
            page = browser.new_page(
                viewport={"width": 1920, "height": 1080},
                locale="ru-RU",
                extra_http_headers={"Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8"},
            )
            page.goto(url, wait_until="networkidle", timeout=90000)

            if site.get("lang_texts"):
                select_language(page, site["lang_texts"])
            if site.get("expand"):
                expand_section(page, site["expand"])
            if site.get("click_text"):
                click_button_with_text(page, site["click_text"])
            if site.get("slide_text"):
                show_slide_with_text(page, site["slide_text"])

            # В лог: какой язык у страницы в итоге
            lang = page.evaluate("document.documentElement.lang || '(не указан)'")
            print(f"{name}: язык страницы в HTML = {lang}")

            page.screenshot(path=str(filename), full_page=True)
            browser.close()

        img = Image.open(filename).convert("RGB")
        img = draw_browser_bar(img, url)
        img = draw_stamp(img, now.strftime("%d.%m.%Y %H:%M"))
        img.save(filename)

        print(f"Скриншот сохранён: {filename}")

    except Exception as e:
        print(f"ОШИБКА на {name}: {e}")
        print("Пропускаю этот сайт, продолжаю остальные")
