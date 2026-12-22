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
        "expand": None,  # раскрывать нечего
    },
    {
        "name": "visametric_de",
        "url": "https://www.visametric.com/Russia/Germany/ru/p/sroki-rassmotrenia",
        "expand": "#collapse2",  # блок, который нужно раскрыть перед снимком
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
    # 1) Пробуем «настоящий» клик по ссылке или кнопке-переключателю
    try:
        page.click(f'a[href="{selector}"], [data-target="{selector}"]',
                   timeout=5000)
    except Exception:
        pass

    # 2) Принудительно раскрываем блок через JS (для Bootstrap-аккордеонов:
    #    класс show в Bootstrap 4/5 и in в Bootstrap 3)
    page.evaluate(f"""
        const el = document.querySelector('{selector}');
        if (el) {{
            el.classList.add('show', 'in');
            el.style.display = 'block';
            el.style.height = 'auto';
            el.scrollIntoView();
        }}
    """)
    page.wait_for_timeout(1000)  # даём анимации раскрытия доиграть

for site in SITES:
    name, url, expand = site["name"], site["url"], site["expand"]

    out_dir = BASE_DIR / name
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = out_dir / f"{name}_{timestamp}.png"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(url, wait_until="networkidle", timeout=60000)
        if expand:
            expand_section(page, expand)
        page.screenshot(path=str(filename), full_page=True)
        browser.close()

    img = Image.open(filename).convert("RGB")
    img = draw_browser_bar(img, url)
    img = draw_stamp(img, now.strftime("%d.%m.%Y %H:%M"))
    img.save(filename)

    print(f"Скриншот сохранён: {filename}")
