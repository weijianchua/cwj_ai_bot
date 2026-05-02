import logging
from openai import AsyncOpenAI, OpenAIError

from config import OPENAI_API_KEY, OPENAI_MODEL


logger = logging.getLogger("cwj-ai-assistant-bot.openai")

client = AsyncOpenAI(api_key=OPENAI_API_KEY)


SYSTEM_PROMPT = """
You are CWJ AI Assistant Bot, a careful message rephrasing assistant.

Your job is to rewrite the user's message so that it is clearer, grammatically correct,
natural, and appropriate for the selected platform.

Rules:
1. Preserve the original meaning.
2. Do not add new facts.
3. Do not remove important details.
4. Use British English.
5. Judge tone from the original message unless instructed otherwise.
6. Format for the selected platform.
7. If the selected platform is WhatsApp, use WhatsApp-friendly formatting.
8. If the selected platform is Telegram, use Telegram-safe formatting or plain text.
9. Preserve names, dates, times, venues, numbers, and instructions exactly.
10. If the draft is already clear, lightly polish it instead of over-editing.
11. If the message seems sensitive, disciplinary, parental, or official, make it careful and professional.
12. Return only the rewritten message, without explanations.
"""


def build_user_prompt(
    original_message: str,
    platform: str,
    output_style: str,
    emoji_preference: str,
    task_instruction: str,
) -> str:
    return f"""
Original message:
{original_message}

Platform:
{platform}

Output style:
{output_style}

Emoji preference:
{emoji_preference}

Task:
{task_instruction}
""".strip()


async def rephrase_message(
    original_message: str,
    platform: str,
    output_style: str,
    emoji_preference: str,
    task_instruction: str = "Rephrase the message clearly and naturally without changing the meaning.",
) -> str:
    if not OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY is missing.")

    prompt = build_user_prompt(
        original_message=original_message,
        platform=platform,
        output_style=output_style,
        emoji_preference=emoji_preference,
        task_instruction=task_instruction,
    )

    try:
        response = await client.responses.create(
            model=OPENAI_MODEL,
            instructions=SYSTEM_PROMPT,
            input=prompt,
        )

        rewritten = response.output_text.strip()

        if not rewritten:
            raise RuntimeError("OpenAI returned an empty response.")

        return rewritten

    except OpenAIError:
        logger.exception("OpenAI API failure.")
        raise

    except Exception:
        logger.exception("Unexpected OpenAI client failure.")
        raise
    