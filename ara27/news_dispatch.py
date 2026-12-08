"""Run from a scheduler to send opted-in filtered news via an approved template."""

import asyncio
import sqlite3

from .meta import send
from .services import news
from .settings import settings
from .store import connection


async def dispatch():
    if not settings.news_template:
        raise RuntimeError("NEWS_TEMPLATE_NAME deve ser um modelo aprovado com {{1}} título e {{2}} link")
    with connection() as conn:
        subscriptions = conn.execute("SELECT phone,topic,last_guid FROM subscriptions WHERE enabled=1").fetchall()
    for phone, topic, last_guid in subscriptions:
        hits = await news(topic, 1)
        if not hits or hits[0]["guid"] == last_guid:
            continue
        item = hits[0]
        template = {"name": settings.news_template, "language": {"code": settings.news_language}, "components": [{"type": "body", "parameters": [{"type": "text", "text": item["title"][:250]}, {"type": "text", "text": item["link"][:500]}]}]}
        try:
            await send(phone, "template", template)
        except Exception as error:
            print(f"Falha no envio para {phone[-4:]}: {type(error).__name__}")
            continue
        with connection() as conn:
            conn.execute("UPDATE subscriptions SET last_guid=? WHERE phone=? AND enabled=1", (item["guid"], phone))


def main():
    asyncio.run(dispatch())


if __name__ == "__main__":
    main()
