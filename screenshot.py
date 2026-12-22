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
        "expand": None,
        "slide_text": None,
        "click_text": None,
    },
    {
        "name": "visametric_de",
        "url": "https://www.visametric.com/Russia/Germany/ru/p/sroki-rassmotrenia",
        "expand": "#collapse2",
        "slide_text": None,
        "click_text": None,
    },
    {
        "name": "Italy_1",
        "url": "https://italyvms.com/",
        "expand": None,
        "slide_text": None,
        "click_text": "Да",   # кликнуть по кнопке выбора филиала
    },
    {
        "name": "Italy_2",
        "url": "https://visa.almaviva-russia.ru/",
        "expand": None,
        "slide_text": "45",
        "click_text": None,
    },
    {
        "name": "France",
        "url": "https://france-visas.gouv.fr/ru/la-demarche",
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
    """Добавляет
