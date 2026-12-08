import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    token: str = os.getenv("WHATSAPP_TOKEN", "")
    phone_id: str = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    verify_token: str = os.getenv("WHATSAPP_VERIFY_TOKEN", "")
    app_secret: str = os.getenv("META_APP_SECRET", "")
    graph_version: str = os.getenv("GRAPH_API_VERSION", "v22.0")
    brave_key: str = os.getenv("BRAVE_SEARCH_API_KEY", "")
    news_feeds: str = os.getenv("NEWS_FEEDS", "https://feeds.bbci.co.uk/portuguese/rss.xml")
    news_template: str = os.getenv("NEWS_TEMPLATE_NAME", "")
    news_language: str = os.getenv("NEWS_TEMPLATE_LANGUAGE", "pt_BR")
    database: str = os.getenv("DATABASE_PATH", "./data/ara27.sqlite3")
    max_media_mb: int = int(os.getenv("MAX_MEDIA_MB", "16"))


settings = Settings()
