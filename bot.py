import os
import tempfile
import logging
from dotenv import load_dotenv
import vk_api
from vk_api.bot_longpoll import VkBotLongPoll, VkBotEventType
from generate import generate_pdf

load_dotenv()

VK_TOKEN = os.getenv("VK_TOKEN")
GROUP_ID = int(os.getenv("VK_GROUP_ID", "202066556"))

if not VK_TOKEN:
    raise SystemExit("Переменная окружения VK_TOKEN не задана")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

vk_session = vk_api.VkApi(token=VK_TOKEN)
vk = vk_session.get_api()
longpoll = VkBotLongPoll(vk_session, GROUP_ID)


def process_excel(doc_url: str, peer_id: int):
    """Скачивает Excel, генерирует PDF и отправляет ссылку."""
    xlsx_path = None
    pdf_path = None

    try:
        import requests
        logger.info("Скачиваю файл...")
        resp = requests.get(doc_url, timeout=60)
        resp.raise_for_status()

        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp_xlsx:
            tmp_xlsx.write(resp.content)
            xlsx_path = tmp_xlsx.name

        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_pdf:
            pdf_path = tmp_pdf.name

        logger.info("Генерирую PDF...")
        generate_pdf(xlsx_path, pdf_path)
        logger.info(f"PDF создан: {pdf_path}, размер: {os.path.getsize(pdf_path)} байт")

        # Загружаем на Litterbox (Catbox) и получаем ссылку
        logger.info("Загружаю PDF на Litterbox...")
        import requests
        with open(pdf_path, "rb") as f:
            resp = requests.post(
                "https://litterbox.catbox.moe/resources/internals/api.php",
                data={"reqtype": "fileupload", "time": "1h"},
                files={"fileToUpload": ("labels.pdf", f, "application/pdf")},
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=60
            )
        logger.info(f"Ответ хостинга: статус={resp.status_code}, тело={resp.text[:500]}")
        resp.raise_for_status()
        link = resp.text.strip()
        if not link.startswith("http"):
            raise Exception(f"Ошибка загрузки: {link}")
        logger.info(f"Ссылка: {link}")

        vk.messages.send(
            peer_id=peer_id,
            message=f"Готово!\nСкачать PDF: {link}\n\nСсылка одноразовая, действует ограниченное время.",
            random_id=0
        )
        logger.info("Ссылка отправлена")

    except Exception as e:
        logger.exception("Ошибка при обработке")
        vk.messages.send(
            peer_id=peer_id,
            message=f"Ошибка при генерации: {e}",
            random_id=0
        )
    finally:
        for path in (xlsx_path, pdf_path):
            try:
                if path and os.path.exists(path):
                    os.unlink(path)
            except Exception:
                pass


def main():
    logger.info("VK-бот запущен (vk_api)")
    logger.info(f"Слушаю сообщество {GROUP_ID}")

    for event in longpoll.listen():
        if event.type != VkBotEventType.MESSAGE_NEW:
            continue

        msg = event.message
        peer_id = msg.peer_id
        text = (msg.text or "").strip().lower()

        # Команды
        if text in ("/start", "начать", "старт"):
            vk.messages.send(
                peer_id=peer_id,
                message="Привет! Отправь мне Excel-файл (.xlsx) — я верну PDF с этикетками.",
                random_id=0
            )
            continue

        if text in ("/help", "помощь"):
            vk.messages.send(
                peer_id=peer_id,
                message="Просто отправь файл .xlsx.\nФормат: колонка B (Этикетка), колонка F (Ячейка), данные с 7-й строки.",
                random_id=0
            )
            continue

        # Ищем вложение-документ xlsx
        attachments = msg.attachments or []
        for att in attachments:
            if att.get("type") == "doc":
                doc = att["doc"]
                ext = doc.get("ext", "").lower()
                if ext == "xlsx":
                    vk.messages.send(
                        peer_id=peer_id,
                        message="Получил файл, генерирую этикетки...",
                        random_id=0
                    )
                    process_excel(doc["url"], peer_id)
                    break
        else:
            if attachments:
                vk.messages.send(
                    peer_id=peer_id,
                    message="Пожалуйста, отправь файл в формате .xlsx",
                    random_id=0
                )


if __name__ == "__main__":
    main()
