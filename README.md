# CWJ AI Assistant Bot

CWJ AI Assistant Bot is a Telegram bot that rephrases draft messages into clearer, more polished versions while preserving the original meaning.

It supports Telegram and WhatsApp formatting, prose or bullet-point output, emoji preferences, and quick follow-up actions.

## Features

- Rephrases draft messages clearly and naturally
- Preserves original meaning
- Uses British English
- Supports Telegram and WhatsApp output
- Supports prose, bullet points, or bot-decided format
- Supports no emojis, light emojis, or bot-decided emoji use
- Lets users regenerate, make warmer, or make more concise
- Uses the OpenAI Responses API
- Uses environment variables
- Designed for Render deployment as a Background Worker

## Project structure

```text
cwj-ai-assistant-bot/
├── main.py
├── config.py
├── openai_client.py
├── bot_handlers.py
├── requirements.txt
├── .env.example
├── .gitignore
├── render.yaml
└── README.md