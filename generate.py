import os
import logging
import pandas as pd
import qrcode
from PIL import Image, ImageDraw, ImageFont

logger = logging.getLogger(__name__)

# ============ НАСТРОЙКИ ============
EXCEL_FILE = "dowland.xlsx"
SHEET_NAME = 0
# Из dowland.xlsx:
#   колонка B (индекс 1) — Этикетка, берём первые 13 символов → основной номер (QR)
#   колонка F (индекс 5) — Ячейка → номер для текста слева + плашка
START_ROW = 6                 # данные начинаются с Excel-строки 7 (индекс 6)
COL_MAIN_SRC = 1              # колонка B — Этикетка
COL_BLOCK_SRC = 5             # колонка F — Ячейка
OUTPUT_PDF = "labels.pdf"

QR_BOX_SIZE = 10
QR_BORDER = 2
LEFT_TEXT_WIDTH = 60      # ширина зоны для текста слева (номер из колонки B)
BOTTOM_HEIGHT = 100       # высота нижней зоны (основной номер + плашка)
FONT_PATH = None
DPI = 300
LABELS_PER_PAGE = 5
PAGE_PADDING = 20
PAGE_MARGIN = 30

# --- Размеры шрифтов ---
BOTTOM_FONT_RATIO = 0.15   # номера внизу (основной и в плашке)
LEFT_FONT_SIZE    = 14     # фиксированный размер шрифта для текста слева
# ===================================

# ---------- QR с скруглёнными углами ----------
def make_qr(data: str) -> Image.Image:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=QR_BOX_SIZE,
        border=QR_BORDER,
    )
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGBA")

    # Скругление внешних углов QR (12% от ширины)
    radius = int(img.size[0] * 0.12)
    mask = Image.new("L", img.size, 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle(
        (0, 0, img.size[0], img.size[1]),
        radius=radius,
        fill=255
    )
    img.putalpha(mask)
    # Накладываем на белый фон, чтобы при вставке не было чёрных углов
    return Image.alpha_composite(Image.new("RGBA", img.size, "white"), img).convert("RGB")

# ---------- Шрифт ----------
def get_font(size: int, bold: bool = False):
    if FONT_PATH and os.path.exists(FONT_PATH):
        return ImageFont.truetype(FONT_PATH, size)
    candidates = [
        "arialbd.ttf" if bold else "arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
    ]
    for c in candidates:
        try:
            return ImageFont.truetype(c, size)
        except Exception:
            continue
    return ImageFont.load_default()

# ---------- Сборка одной этикетки ----------
def build_label(main_number: str, block_number: str) -> Image.Image:
    # Только один QR — основной номер (колонка A), размещён по центру
    qr = make_qr(main_number)

    qr_size = qr.size[0]
    # Ширина: левая зона текста + QR + симметричная правая зона (для баланса)
    total_width  = LEFT_TEXT_WIDTH * 2 + qr_size
    total_height = qr_size + BOTTOM_HEIGHT

    canvas = Image.new("RGB", (total_width, total_height), "white")

    # QR по центру этикетки
    qr_x = (total_width - qr_size) // 2
    canvas.paste(qr, (qr_x, 0))

    draw = ImageDraw.Draw(canvas)

    # --- Цифры слева (колонка B) — горизонтально, НЕ жирные, размер 14 ---
    font_left = get_font(LEFT_FONT_SIZE, bold=False)
    bbox = draw.textbbox((0, 0), block_number, font=font_left)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]

    x = max(0, (LEFT_TEXT_WIDTH - tw) // 2)
    y = (qr_size - th) // 2 - bbox[1]
    draw.text((x, y), block_number, fill="black", font=font_left)

    # --- Нижняя часть: основной номер + чёрная плашка с номером блока ---
    font_num = get_font(int(qr_size * BOTTOM_FONT_RATIO), bold=True)

    # 1. Размеры основного номера
    bbox_main = draw.textbbox((0, 0), main_number, font=font_num)
    main_w = bbox_main[2] - bbox_main[0]
    main_h = bbox_main[3] - bbox_main[1]

    # 2. Размеры номера блока
    bbox_block = draw.textbbox((0, 0), block_number, font=font_num)
    block_w = bbox_block[2] - bbox_block[0]
    block_h = bbox_block[3] - bbox_block[1]

    # Отступы внутри чёрной плашки
    pad_x = int(qr_size * 0.05)
    pad_y = int(qr_size * 0.02)

    # Общая ширина: основной номер + плашка с паддингами
    total_text_w = main_w + (block_w + pad_x * 2)

    # Центрируем весь блок по горизонтали
    start_x = (total_width - total_text_w) // 2
    text_y = qr_size + (BOTTOM_HEIGHT - main_h) // 2 - bbox_main[1] - pad_y // 2

    # Рисуем основной номер
    draw.text((start_x, text_y), main_number, fill="black", font=font_num)

    # Координаты для чёрной плашки
    block_x = start_x + main_w
    block_y = text_y + bbox_main[1] - pad_y

    rect_coords = [
        block_x,
        block_y,
        block_x + block_w + pad_x * 2,
        block_y + block_h + pad_y * 2
    ]

    # Радиус скругления — 30% от высоты плашки (эффект «капсулы»)
    radius = int((block_h + pad_y * 2) * 0.3)

    # Рисуем скруглённый чёрный прямоугольник
    draw.rounded_rectangle(rect_coords, radius=radius, fill="black")

    # Рисуем белый текст внутри плашки
    draw.text(
        (block_x + pad_x, block_y + pad_y),
        block_number,
        fill="white",
        font=font_num
    )

    return canvas

# ---------- Страница из N этикеток ----------
def build_page(labels: list[Image.Image]) -> Image.Image:
    label_w, label_h = labels[0].size
    n = len(labels)
    page_w = label_w + PAGE_MARGIN * 2
    page_h = n * label_h + (n - 1) * PAGE_PADDING + PAGE_MARGIN * 2
    page = Image.new("RGB", (page_w, page_h), "white")
    y = PAGE_MARGIN
    for label in labels:
        page.paste(label, (PAGE_MARGIN, y))
        y += label_h + PAGE_PADDING
    return page

# ---------- Чтение Excel (dowland.xlsx) ----------
def load_rows(path: str) -> list[tuple[str, str]]:
    df = pd.read_excel(path, sheet_name=SHEET_NAME, header=None, dtype=str)
    if df.shape[1] <= COL_BLOCK_SRC:
        raise ValueError(f"В файле недостаточно колонок (нужна минимум колонка F / индекс {COL_BLOCK_SRC})")

    rows = []
    data = df.iloc[START_ROW:]
    for _, row in data.iterrows():
        # Колонка B: Этикетка — берём первые 13 символов до перевода строки
        raw_main = row.iloc[COL_MAIN_SRC] if COL_MAIN_SRC < len(row) else None
        if pd.isna(raw_main) or not str(raw_main).strip():
            continue
        main = str(raw_main).split("\n")[0].strip()[:13]

        # Колонка F: Ячейка
        raw_blk = row.iloc[COL_BLOCK_SRC] if COL_BLOCK_SRC < len(row) else None
        if pd.isna(raw_blk) or not str(raw_blk).strip():
            continue
        blk = str(raw_blk).strip()

        if main and blk:
            rows.append((main, blk))
    return rows

# ---------- Генерация PDF ----------
def generate_pdf(excel_path: str, output_path: str = None) -> str:
    """Генерирует PDF из Excel-файла. Возвращает путь к созданному PDF."""
    if output_path is None:
        output_path = OUTPUT_PDF

    print(">>> generate_pdf: старт", flush=True)
    logger.info("Загрузка данных из Excel")
    rows = load_rows(excel_path)
    print(f">>> generate_pdf: найдено строк {len(rows)}", flush=True)
    logger.info(f"Найдено строк: {len(rows)}")
    if not rows:
        raise ValueError("В файле не найдено подходящих данных (проверьте формат и колонки)")

    # Генерируем этикетки по одной и сразу собираем страницы, не держа всё в памяти
    pages = []
    current_chunk = []
    total = len(rows)

    for i, (main, blk) in enumerate(rows, start=1):
        print(f">>> этикетка {i}/{total}", flush=True)
        logger.info(f"Создаю этикетку {i}/{total}: {main}")
        label = build_label(main, blk)
        current_chunk.append(label)

        # Когда набрали страницу — собираем её и очищаем чанк
        if len(current_chunk) == LABELS_PER_PAGE or i == total:
            print(f">>> собираю страницу из {len(current_chunk)} этикеток", flush=True)
            logger.info(f"Собираю страницу из {len(current_chunk)} этикеток")
            pages.append(build_page(current_chunk))
            current_chunk = []  # освобождаем память

    print(f">>> страниц: {len(pages)}, сохраняю PDF", flush=True)
    logger.info(f"Страниц собрано: {len(pages)}, сохраняю PDF")

    if not pages:
        raise ValueError("Не удалось создать ни одной страницы")

    first, rest = pages[0], pages[1:]
    first.save(output_path, "PDF", resolution=DPI,
               save_all=True, append_images=rest)
    print(">>> PDF сохранён", flush=True)
    logger.info("PDF сохранён")
    return output_path


# ---------- main ----------
def main():
    if not os.path.exists(EXCEL_FILE):
        print(f"❌ Файл {EXCEL_FILE} не найден.")
        return

    try:
        pdf_path = generate_pdf(EXCEL_FILE)
        print(f"🎉 Готово: {pdf_path}")
    except Exception as e:
        print(f"❌ Ошибка: {e}")

if __name__ == "__main__":
    main()
