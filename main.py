import logging
from telegram.ext import Application

from config import TELEGRAM_BOT_TOKEN
from bot_handlers import register_handlers


logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger("cwj-ai-assistant-bot")


def main() -> None:
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is missing.")

    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()
    register_handlers(app)

    logger.info("CWJ AI Assistant Bot is running.")
    app.run_polling(allowed_updates=["message", "callback_query"])


if __name__ == "__main__":
    main()