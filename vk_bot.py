import os
import tempfile
import logging
from dotenv import load_dotenv
from vkbottle.bot import Bot, Message
from vkbottle import DocMessagesUploader
from generate import generate_pdf

load_dotenv()

VK_TOKEN = os.getenv("VK_TOKEN")
if not VK_TOKEN:
    raise SystemExit("Переменная окружения VK_TOKEN не задана")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

bot = Bot(token=VK_TOKEN)


@bot.on.message(text=["/start", "начать", "старт"])
async def start_handler(message: Message):
    await message.answer(
        "Привет! Отправь мне Excel-файл (.xlsx) в формате dowland.xlsx — "
        "я сгенерирую PDF с этикетками и пришлю обратно."
    )


@bot.on.message(text=["/help", "помощь"])
async def help_handler(message: Message):
    await message.answer(
        "Просто отправь файл Excel (.xlsx).\n"
        "Ожидаемый формат: колонка B (Этикетка), колонка F (Ячейка), данные с 7-й строки."
    )


@bot.on.message()
async def document_handler(message: Message):
    if not message.attachments:
        return

    for attachment in message.attachments:
        if attachment.doc and getattr(attachment.doc, "ext", None) == "xlsx":
            await process_excel(message, attachment.doc)
            return

    if message.attachments:
        await message.answer("Пожалуйста, отправь файл в формате .xlsx")


async def process_excel(message: Message, doc):
    await message.answer("Получил файл, генерирую этикетки...")
    logger.info(f"Получен файл: {getattr(doc, 'title', 'unknown')}")

    xlsx_path = None
    pdf_path = None

    try:
        import aiohttp
        async with aiohttp.ClientSession() as session:
            async with session.get(doc.url) as resp:
                if resp.status != 200:
                    raise Exception("Не удалось скачать файл")
                content = await resp.read()

        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp_xlsx:
            tmp_xlsx.write(content)
            xlsx_path = tmp_xlsx.name
        logger.info(f"Файл скачан: {xlsx_path}")

        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_pdf:
            pdf_path = tmp_pdf.name
        logger.info("Начинаю генерацию PDF")
        generate_pdf(xlsx_path, pdf_path)
        logger.info("PDF сгенерирован")

        uploader = DocMessagesUploader(bot.api)
        doc_info = await uploader.upload(
            pdf_path,
            peer_id=message.peer_id,
            title="labels.pdf"
        )
        await message.answer(
            "Готово!",
            attachment=f"doc{doc_info.owner_id}_{doc_info.id}"
        )
        logger.info("PDF отправлен")

    except Exception as e:
        logger.exception("Ошибка при обработке файла")
        await message.answer(f"Ошибка при генерации: {e}")

    finally:
        for path in (xlsx_path, pdf_path):
            try:
                if path and os.path.exists(path):
                    os.unlink(path)
            except Exception:
                pass


if __name__ == "__main__":
    logger.info("VK-бот запущен")
    bot.run_forever()
