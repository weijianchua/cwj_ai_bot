import logging
from typing import Any

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

from config import BOT_NAME, MAX_MESSAGE_LENGTH
from openai_client import rephrase_message


logger = logging.getLogger("cwj-ai-assistant-bot.handlers")

user_states: dict[int, dict[str, Any]] = {}


PLATFORM_KEYBOARD = InlineKeyboardMarkup([
    [
        InlineKeyboardButton("Telegram", callback_data="platform:Telegram"),
        InlineKeyboardButton("WhatsApp", callback_data="platform:WhatsApp"),
    ]
])

STYLE_KEYBOARD = InlineKeyboardMarkup([
    [
        InlineKeyboardButton("Prose", callback_data="style:Prose"),
        InlineKeyboardButton("Bullet points", callback_data="style:Bullet points"),
    ],
    [
        InlineKeyboardButton("Let the bot decide", callback_data="style:Let the bot decide"),
    ],
])

EMOJI_KEYBOARD = InlineKeyboardMarkup([
    [
        InlineKeyboardButton("No emojis", callback_data="emoji:No emojis"),
        InlineKeyboardButton("Light emojis", callback_data="emoji:Light emojis"),
    ],
    [
        InlineKeyboardButton("Let the bot decide", callback_data="emoji:Let the bot decide"),
    ],
])

ACTION_KEYBOARD = InlineKeyboardMarkup([
    [
        InlineKeyboardButton("Regenerate", callback_data="action:regenerate"),
    ],
    [
        InlineKeyboardButton("Make it warmer", callback_data="action:warmer"),
        InlineKeyboardButton("Make it more concise", callback_data="action:concise"),
    ],
])


def get_user_state(user_id: int) -> dict[str, Any]:
    return user_states.setdefault(user_id, {})


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_states.pop(update.effective_user.id, None)

    await update.message.reply_text(
        f"Hi, I’m {BOT_NAME}.\n\n"
        "Send me any draft message, and I’ll help you rephrase it clearly while preserving your meaning."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        f"{BOT_NAME} helps you polish draft messages.\n\n"
        "How to use:\n"
        "1. Send me a draft message.\n"
        "2. Choose Telegram or WhatsApp.\n"
        "3. Choose prose, bullet points, or let me decide.\n"
        "4. Choose your emoji preference.\n"
        "5. I’ll return a clearer version.\n\n"
        "After that, you can regenerate it, make it warmer, or make it more concise.\n\n"
        "Use /reset to clear the current draft."
    )


async def reset(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_states.pop(update.effective_user.id, None)
    await update.message.reply_text("Your current draft and settings have been cleared.")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id

    if not update.message or not update.message.text:
        await update.message.reply_text("Please send a text message for me to rephrase.")
        return

    draft = update.message.text.strip()

    if not draft:
        await update.message.reply_text("Please send a text message for me to rephrase.")
        return

    if len(draft) > MAX_MESSAGE_LENGTH:
        await update.message.reply_text(
            f"This draft is quite long. Please keep it under {MAX_MESSAGE_LENGTH} characters for now."
        )
        return

    user_states[user_id] = {
        "original_message": draft,
        "platform": None,
        "output_style": None,
        "emoji_preference": None,
        "last_result": None,
    }

    logger.info("Draft received from user_id=%s. Message content not logged.", user_id)

    await update.message.reply_text(
        "Where will this message be sent?",
        reply_markup=PLATFORM_KEYBOARD,
    )


async def handle_unsupported_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "I can only rephrase text messages for now. Stickers, images, files, and voice messages are not supported yet."
    )


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    user_id = query.from_user.id
    state = get_user_state(user_id)

    if not state.get("original_message"):
        await query.edit_message_text(
            "I do not have a draft to work on. Please send me a message first."
        )
        return

    data = query.data or ""

    if data.startswith("platform:"):
        state["platform"] = data.split(":", 1)[1]
        await query.edit_message_text(
            "How would you like the output?",
            reply_markup=STYLE_KEYBOARD,
        )
        return

    if data.startswith("style:"):
        state["output_style"] = data.split(":", 1)[1]
        await query.edit_message_text(
            "Should emojis be used?",
            reply_markup=EMOJI_KEYBOARD,
        )
        return

    if data.startswith("emoji:"):
        state["emoji_preference"] = data.split(":", 1)[1]
        await generate_and_send(update, context)
        return

    if data.startswith("action:"):
        action = data.split(":", 1)[1]

        if action == "regenerate":
            await generate_and_send(
                update,
                context,
                task_instruction="Generate another polished version using the same settings. Preserve the original meaning.",
            )
            return

        if action == "warmer":
            await generate_and_send(
                update,
                context,
                source_message=state.get("last_result") or state["original_message"],
                task_instruction="Rewrite this version to sound warmer, while preserving the original meaning and details.",
            )
            return

        if action == "concise":
            await generate_and_send(
                update,
                context,
                source_message=state.get("last_result") or state["original_message"],
                task_instruction="Shorten this version without losing important details or changing the meaning.",
            )
            return

    await query.edit_message_text("Sorry, I could not recognise that option.")


async def generate_and_send(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    task_instruction: str = "Rephrase the message clearly and naturally without changing the meaning.",
    source_message: str | None = None,
) -> None:
    query = update.callback_query
    user_id = query.from_user.id
    state = get_user_state(user_id)

    original_message = source_message or state.get("original_message")
    platform = state.get("platform")
    output_style = state.get("output_style")
    emoji_preference = state.get("emoji_preference")

    if not all([original_message, platform, output_style, emoji_preference]):
        await query.edit_message_text("Some settings are missing. Please send your draft again.")
        return

    await query.edit_message_text("Rephrasing your message...")

    try:
        await context.bot.send_chat_action(
            chat_id=query.message.chat_id,
            action=ChatAction.TYPING,
        )

        rewritten = await rephrase_message(
            original_message=original_message,
            platform=platform,
            output_style=output_style,
            emoji_preference=emoji_preference,
            task_instruction=task_instruction,
        )

        state["last_result"] = rewritten

        await query.message.reply_text(
            f"Rephrased message:\n{rewritten}",
            reply_markup=ACTION_KEYBOARD,
        )

    except Exception:
        logger.exception("Failed to generate response for user_id=%s.", user_id)
        await query.message.reply_text(
            "Sorry, I could not rephrase the message due to a temporary error. Please try again."
        )


def register_handlers(app: Application) -> None:
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("reset", reset))

    app.add_handler(CallbackQueryHandler(handle_callback))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(~filters.TEXT & ~filters.COMMAND, handle_unsupported_message))