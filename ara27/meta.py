import httpx
from .settings import settings


def graph(path: str) -> str:
    return f"https://graph.facebook.com/{settings.graph_version}/{path}"


def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {settings.token}"}


async def send(phone: str, kind: str, payload: dict):
    body = {"messaging_product": "whatsapp", "to": phone, "type": kind, kind: payload}
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(graph(f"{settings.phone_id}/messages"), headers=auth(), json=body)
        response.raise_for_status()


async def text(phone: str, message: str):
    for offset in range(0, len(message), 3500):
        await send(phone, "text", {"body": message[offset:offset + 3500]})


async def media_bytes(media_id: str, limit: int) -> bytes:
    async with httpx.AsyncClient(timeout=45, follow_redirects=False) as client:
        info = await client.get(graph(media_id), headers=auth())
        info.raise_for_status()
        url = info.json()["url"]
        if not url.startswith("https://"):
            raise ValueError("URL de mídia inválida")
        async with client.stream("GET", url, headers=auth()) as response:
            response.raise_for_status()
            result = bytearray()
            async for chunk in response.aiter_bytes():
                result.extend(chunk)
                if len(result) > limit:
                    raise ValueError("Mídia maior que o limite configurado")
            return bytes(result)


async def upload(data: bytes, mime: str, filename: str) -> str:
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(graph(f"{settings.phone_id}/media"), headers=auth(), data={"messaging_product": "whatsapp"}, files={"file": (filename, data, mime)})
        response.raise_for_status()
        return response.json()["id"]


async def send_media(phone: str, kind: str, data: bytes, mime: str, filename: str):
    media_id = await upload(data, mime, filename)
    payload = {"id": media_id}
    if kind in ("document", "video", "audio"):
        payload["filename"] = filename if kind == "document" else None
        payload = {key: value for key, value in payload.items() if value is not None}
    await send(phone, kind, payload)
