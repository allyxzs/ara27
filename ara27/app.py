"""Meta WhatsApp Cloud API webhook and command router."""

import asyncio
import hashlib
import hmac
import logging
import subprocess

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse

from . import services, store
from .meta import media_bytes, send_media, text
from .settings import settings

logger = logging.getLogger("ara27")
app = FastAPI(title="ARA 27", version="0.1.0")

HELP = """*ARA 27 — comandos*
/figurinha — envie imagem ou vídeo com essa legenda, ou responda à mídia.
/figurinha_audio — vídeo vira figurinha + áudio enviado separadamente.
/wiki <tema> — pesquisa em até 3 verbetes com fontes.
/web <termos> — busca na web (requer chave Brave).
/noticias <tema> — manchetes agora.
/noticias assinar <tema> — recebe notícias filtradas; /noticias cancelar interrompe.
/remover_fundo — imagem enviada ou respondida (requer rembg).
/yt mp3|mp4 <link> — YouTube.
/tiktok mp3|mp4 <link> — TikTok.
/twitter mp3|mp4 <link> — X/Twitter.
Use apenas mídia pública que você tem direito de baixar. Figurinhas do WhatsApp não carregam áudio embutido."""


@app.get("/health")
async def health():
    return {"status": "ok", "service": "ara27"}


@app.get("/webhook", response_class=PlainTextResponse)
async def verify(request: Request):
    params = request.query_params
    if params.get("hub.mode") == "subscribe" and settings.verify_token and hmac.compare_digest(params.get("hub.verify_token", ""), settings.verify_token):
        return params.get("hub.challenge", "")
    raise HTTPException(403, "Verificação recusada")


@app.post("/webhook")
async def webhook(request: Request, background: BackgroundTasks):
    if not settings.app_secret:
        raise HTTPException(503, "META_APP_SECRET não configurado")
    raw = await request.body()
    signature = request.headers.get("x-hub-signature-256", "")
    expected = "sha256=" + hmac.new(settings.app_secret.encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(403, "Assinatura inválida")
    try:
        payload = await request.json()
        for entry in payload.get("entry", []):
            for change in entry.get("changes", []):
                for message in change.get("value", {}).get("messages", []):
                    message_id = message.get("id")
                    if message_id and store.mark_seen(message_id):
                        background.add_task(process_message, message)
    except (ValueError, TypeError, KeyError):
        raise HTTPException(400, "Payload inválido") from None
    return {"status": "accepted"}


async def process_message(message: dict):
    phone = message.get("from", "")
    if not phone:
        return
    try:
        kind = message.get("type", "")
        if kind in {"image", "video"} and message.get(kind, {}).get("id"):
            store.remember_media(message["id"], phone, message[kind]["id"], kind)
        command_line = (message.get("text", {}).get("body") or message.get(kind, {}).get("caption") or "").strip()
        if not command_line.startswith("/"):
            await text(phone, HELP)
            return
        parts = command_line.split(maxsplit=2)
        command = parts[0].lower()
        if command in {"/ajuda", "/help"}:
            await text(phone, HELP)
        elif command in {"/figurinha", "/figurinha_audio", "/remover_fundo"}:
            media_id, media_kind = None, None
            if kind in {"image", "video"}:
                media_id, media_kind = message[kind]["id"], kind
            else:
                quoted = message.get("context", {}).get("id")
                if quoted:
                    row = store.quoted_media(quoted, phone)
                    if row:
                        media_id, media_kind = row
            if not media_id:
                await text(phone, "Envie a imagem/vídeo com o comando na legenda ou responda à mídia com o comando.")
                return
            if command == "/figurinha_audio" and media_kind != "video":
                await text(phone, "Use /figurinha_audio com um vídeo que tenha áudio. Envio a figurinha e o áudio como mensagens separadas.")
                return
            if command == "/remover_fundo" and media_kind != "image":
                await text(phone, "A remoção de fundo aceita imagens.")
                return
            raw = await media_bytes(media_id, settings.max_media_mb * 1024 * 1024)
            if command == "/remover_fundo":
                result = await asyncio.to_thread(services.remove_background, raw)
                await send_media(phone, "image", result, "image/png", "sem-fundo.png")
            else:
                if media_kind == "video":
                    frame, audio = await asyncio.to_thread(services.video_frame_and_audio, raw) if command == "/figurinha_audio" else (await asyncio.to_thread(video_frame_only, raw), None)
                else:
                    frame, audio = raw, None
                result = await asyncio.to_thread(services.sticker, frame)
                await send_media(phone, "sticker", result, "image/webp", "figurinha.webp")
                if audio:
                    await send_media(phone, "audio", audio, "audio/mpeg", "figurinha-audio.mp3")
        elif command == "/wiki" and len(parts) > 1:
            await text(phone, await services.wiki(command_line.partition(" ")[2][:180]))
        elif command == "/web" and len(parts) > 1:
            await text(phone, await services.web(command_line.partition(" ")[2][:180]))
        elif command == "/noticias":
            action = command_line.partition(" ")[2].strip()
            if action.lower() == "cancelar":
                store.unsubscribe(phone)
                await text(phone, "Atualizações de notícias canceladas.")
            elif action.lower().startswith("assinar ") and len(action[8:].strip()) >= 2:
                store.subscribe(phone, action[8:].strip()[:80])
                await text(phone, "Filtro salvo. Notícias futuras serão enviadas somente se houver um modelo de mensagem aprovado configurado. Use /noticias cancelar para sair.")
            elif action:
                hits = await services.news(action[:80])
                await text(phone, "\n\n".join(f"*{x['title']}*\n{x['link']}" for x in hits) or "Sem notícias para esse filtro agora.")
            else:
                await text(phone, "Use /noticias <tema>, /noticias assinar <tema> ou /noticias cancelar.")
        elif command in {"/yt", "/tiktok", "/twitter"} and len(parts) == 3:
            await text(phone, "Preparando mídia pública. Isso pode demorar um pouco…")
            data, mime, filename = await asyncio.to_thread(services.download, command[1:], parts[1].lower(), parts[2])
            await send_media(phone, "audio" if parts[1].lower() == "mp3" else "video", data, mime, filename)
        else:
            await text(phone, HELP)
    except Exception as error:
        logger.exception("Falha ao processar comando")
        try:
            await text(phone, f"Não consegui concluir: {type(error).__name__}. Confira o formato, as permissões da mídia e as configurações do bot.")
        except Exception:
            logger.exception("Falha ao responder erro")


def video_frame_only(raw: bytes) -> bytes:
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as directory:
        source = Path(directory) / "video.mp4"
        frame = Path(directory) / "frame.png"
        source.write_bytes(raw)
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", str(source), "-frames:v", "1", str(frame)], check=True, timeout=60)
        return frame.read_bytes()
