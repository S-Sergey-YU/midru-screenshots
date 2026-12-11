import datetime
import pathlib
import zoneinfo

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

URL = "https://www.blsspainrussia.ru/moscow/"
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

# --- Наносим дату и время в правый нижний угол ---
stamp_text = now.strftime("%d.%m.%Y %H:%M")

img = Image.open(filename).convert("RGB")
draw = ImageDraw.Draw(img)

try:
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36)
except OSError:
    font = ImageFont.load_default()

padding = 25
bbox = draw.textbbox((0, 0), stamp_text, font=font)
text_w = bbox[2] - bbox[0]
text_h = bbox[3] - bbox[1]
x = img.width - text_w - padding
y = img.height - text_h - padding

overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
ovd = ImageDraw.Draw(overlay)
ovd.rectangle([x - 12, y - 8, x + text_w + 12, y + text_h + 8], fill=(0, 0, 0, 160))
img = Image.alpha_composite(img.convert("RGBA"), overlay)

ImageDraw.Draw(img).text((x, y), stamp_text, font=font, fill=(255, 255, 255))

img.convert("RGB").save(filename)
print(f"Дата и время нанесены: {stamp_text}")
