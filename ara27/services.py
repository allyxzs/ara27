import asyncio
import io
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import feedparser
import httpx
from PIL import Image, ImageOps

from .settings import settings


async def wiki(query: str) -> str:
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "ARA27/0.1 (contact: allyxzs on GitHub)"}) as client:
        response = await client.get("https://pt.wikipedia.org/w/api.php", params={"action": "query", "list": "search", "srsearch": query, "srlimit": 3, "format": "json"})
        response.raise_for_status()
        titles = [item["title"] for item in response.json()["query"]["search"]]
        if not titles:
            return "Nenhum verbete encontrado."
        response = await client.get("https://pt.wikipedia.org/w/api.php", params={"action": "query", "prop": "extracts|info", "inprop": "url", "explaintext": 1, "exchars": 3000, "titles": "|".join(titles), "format": "json", "redirects": 1})
        response.raise_for_status()
        pages = response.json()["query"]["pages"].values()
        return "\n\n".join(f"*{p['title']}*\n{p.get('extract', '')[:2600]}\nFonte: {p.get('fullurl', '')}" for p in pages if "missing" not in p)


async def web(query: str) -> str:
    if not settings.brave_key:
        return "Configure BRAVE_SEARCH_API_KEY para ativar a pesquisa na web."
    async with httpx.AsyncClient(timeout=15) as client:
        response = await client.get("https://api.search.brave.com/res/v1/web/search", headers={"X-Subscription-Token": settings.brave_key, "Accept": "application/json"}, params={"q": query, "count": 5, "country": "BR", "search_lang": "pt"})
        response.raise_for_status()
        hits = response.json().get("web", {}).get("results", [])
        return "\n\n".join(f"*{h['title']}*\n{h.get('description', '')}\n{h['url']}" for h in hits) or "Nenhum resultado encontrado."


async def news(topic: str, limit: int = 5) -> list[dict]:
    entries = []
    urls = [url.strip() for url in settings.news_feeds.split(",") if url.strip()]
    async with httpx.AsyncClient(timeout=15, follow_redirects=True) as client:
        for url in urls:
            if urlparse(url).scheme != "https":
                continue
            try:
                response = await client.get(url)
                response.raise_for_status()
                feed = feedparser.parse(response.content)
                for item in feed.entries:
                    if topic.lower() in (item.get("title", "") + " " + item.get("summary", "")).lower():
                        entries.append({"title": item.get("title", "Sem título"), "link": item.get("link", ""), "guid": item.get("id", item.get("link", "")), "published": item.get("published_parsed")})
            except (httpx.HTTPError, ValueError):
                continue
    entries.sort(key=lambda item: item["published"] or (), reverse=True)
    return entries[:limit]


def sticker(image_data: bytes) -> bytes:
    with Image.open(io.BytesIO(image_data)) as source:
        image = ImageOps.exif_transpose(source).convert("RGBA")
        image.thumbnail((512, 512))
        canvas = Image.new("RGBA", (512, 512), (0, 0, 0, 0))
        canvas.alpha_composite(image, ((512 - image.width) // 2, (512 - image.height) // 2))
        for quality in (80, 65, 50, 35, 20, 10):
            out = io.BytesIO()
            canvas.save(out, format="WEBP", quality=quality, method=6)
            if out.tell() <= 100_000:
                return out.getvalue()
        raise ValueError("Imagem complexa demais para o limite de figurinha estática")


def remove_background(image_data: bytes) -> bytes:
    try:
        from rembg import remove
    except ImportError as error:
        raise RuntimeError("Instale o extra: pip install 'ara27[background]'") from error
    result = remove(image_data)
    with Image.open(io.BytesIO(result)) as image:
        out = io.BytesIO()
        image.convert("RGBA").save(out, format="PNG", optimize=True)
        return out.getvalue()


def video_frame_and_audio(video_data: bytes) -> tuple[bytes, bytes]:
    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "source.mp4"
        source.write_bytes(video_data)
        frame = Path(directory) / "frame.png"
        audio = Path(directory) / "audio.mp3"
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(source), "-frames:v", "1", str(frame)], check=True, timeout=60)
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(source), "-vn", "-codec:a", "libmp3lame", "-q:a", "5", str(audio)], check=True, timeout=90)
        return frame.read_bytes(), audio.read_bytes()


DOMAINS = {
    "yt": {"youtube.com", "youtu.be"},
    "tiktok": {"tiktok.com"},
    "twitter": {"twitter.com", "x.com"},
}


def download(source: str, kind: str, link: str) -> tuple[bytes, str, str]:
    parsed = urlparse(link)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not any(host == domain or host.endswith("." + domain) for domain in DOMAINS[source]):
        raise ValueError("Link HTTPS do serviço informado é necessário.")
    if kind not in {"mp3", "mp4"}:
        raise ValueError("Escolha mp3 ou mp4.")
    with tempfile.TemporaryDirectory() as directory:
        template = str(Path(directory) / "media.%(ext)s")
        command = [sys.executable, "-m", "yt_dlp", "--no-playlist", "--no-warnings", "--restrict-filenames", "-o", template]
        command += ["-x", "--audio-format", "mp3"] if kind == "mp3" else ["-f", "bv*+ba/b", "--merge-output-format", "mp4", "--recode-video", "mp4"]
        command.append(link)
        subprocess.run(command, capture_output=True, text=True, check=True, timeout=240)
        path = Path(directory) / f"media.{kind}"
        if not path.is_file():
            raise RuntimeError("O serviço não forneceu mídia convertível no formato pedido.")
        if path.stat().st_size > settings.max_media_mb * 1024 * 1024:
            raise ValueError("Mídia convertida maior que o limite de envio configurado.")
        return path.read_bytes(), ("audio/mpeg" if kind == "mp3" else "video/mp4"), path.name
