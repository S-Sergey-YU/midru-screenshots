import datetime
import pathlib
import zoneinfo

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

URL = "https://www.visametric.com/Russia/Germany/ru/p/sroki-rassmotrenia#collapse2"
SAVE_DIR = pathlib.Path("screenshots")
SAVE_DIR.mkdir(exist_ok=True)

now = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Moscow"))
timestamp = now.strftime("%Y-%m-%d_%H-%M")
filename = SAVE_DIR / f"bls_{timestamp}.png"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    page.goto(URL, wait_until="networkidle", timeout=60000)
    page.screenshot(path=str(filename), full_page=True)
    browser.close()

print(f"Скриншот сохранён: {filename}")

FONT_PATH = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

def get_font(size):
    try:
        return ImageFont.truetype(FONT_PATH, size)
    except OSError:
        return ImageFont.load_default()

# --- 1. Адресная строка в стиле браузера сверху ---
BAR_H = 64
img = Image.open(filename).convert("RGB")

canvas = Image.new("RGB", (img.width, img.height + BAR_H), (222, 225, 230))
canvas.paste(img, (0, BAR_H))
d = ImageDraw.Draw(canvas)

# Три «кнопки окна» слева, как в браузере
for i, color in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
    x0 = 20 + i * 30
    d.ellipse([x0, BAR_H // 2 - 8, x0 + 16, BAR_H // 2 + 8], fill=color)

# Светлое поле с адресом
url_font = get_font(24)
field = [140, 12, canvas.width - 140, BAR_H - 12]
d.rounded_rectangle(field, radius=16, fill=(255, 255, 255))
bbox = d.textbbox((0, 0), URL, font=url_font)
text_h = bbox[3] - bbox[1]
d.text((field[0] + 16, (BAR_H - text_h) // 2 - bbox[1]), URL,
       font=url_font, fill=(70, 70, 70))

img = canvas

# --- 2. Дата и время в правом нижнем углу ---
stamp_text = now.strftime("%d.%m.%Y %H:%M")
draw = ImageDraw.Draw(img)
stamp_font = get_font(36)

padding = 25
bbox = draw.textbbox((0, 0), stamp_text, font=stamp_font)
text_w = bbox[2] - bbox[0]
text_h = bbox[3] - bbox[1]
x = img.width - text_w - padding
y = img.height - text_h - padding

overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
ovd = ImageDraw.Draw(overlay)
ovd.rectangle([x - 12, y - 8, x + text_w + 12, y + text_h + 8], fill=(0, 0, 0, 160))
img = Image.alpha_composite(img.convert("RGBA"), overlay)

ImageDraw.Draw(img).text((x, y), stamp_text, font=stamp_font, fill=(255, 255, 255))

img.convert("RGB").save(filename)
print(f"Адресная строка и дата нанесены: {stamp_text}")
