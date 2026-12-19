"""VoxBridge. Only same-origin browser clients are allowed."""
import asyncio
import contextlib
import logging
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import web, ClientSession, ClientTimeout, DummyCookieJar, WSMsgType
from realtime import Channel, unpack
from services import Config, Services, Problem, DIRECT, TARGETS, DELEGATE
from gateway import ask_text, chat
from formats import encode, FORMATS
import settings

log = logging.getLogger("bridge")
ROOT = Path(__file__).parent
CFG = web.AppKey("settings", Config)
SVC = web.AppKey("services", Services)
SOCKETS = web.AppKey("sockets", set)
MODELS = (DIRECT, DELEGATE, *TARGETS)


def scopes(request):
    auth = request.headers.get("Authorization", "")
    return request.app[CFG].scopes(auth[7:] if auth[:7].lower() == "bearer " else "")


def require(r, scope):
    roles = scopes(r)
    if not roles:
        raise Problem("Zugriffsschlüssel fehlt oder ist falsch", 401, "unauthorized")
    if scope not in roles:
        raise Problem("Dieser Schlüssel ist für dieses Ziel gesperrt", 403, "forbidden")


def error(p):
    return {"type": "server_error" if p.status >= 500 else "invalid_request_error",
            "message": str(p), "code": p.code}


@web.middleware
async def protect(req, handler):
    origin = req.headers.get("Origin")
    try:
        if origin:
            parsed = urlsplit(origin)
            if parsed.scheme not in ("https", "http") or parsed.netloc.lower() != req.host.lower():
                raise Problem("Ungültige Herkunft. Proxy muss den Host erhalten.", 403)
        result = await handler(req)
    except Problem as p:
        result = web.json_response({"error": error(p)}, status=p.status)
    except web.HTTPException:
        raise
    except (ValueError, KeyError, TypeError, RecursionError):
        result = web.json_response({"error": {"message": "Ungültige Anfrage"}}, status=400)
    if not result.prepared:
        result.headers.update({"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                               "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
                               "Permissions-Policy": "microphone=(self), camera=()",
                               "Content-Security-Policy": "default-src 'none'; script-src 'self' 'unsafe-inline' blob:; "
                               "style-src 'self' 'unsafe-inline'; worker-src 'self' blob:; img-src 'self' data:; "
                               "connect-src 'self' ws: wss:; frame-ancestors 'none'; base-uri 'none'"})
    return result


async def obj(req):
    if req.content_type != "application/json":
        raise Problem("application/json erforderlich", 415)
    value = await req.json()
    if not isinstance(value, dict):
        raise Problem("JSON-Objekt erwartet")
    return value


async def index(_):
    return web.FileResponse(ROOT / "web" / "index.html")


async def logo(_):
    return web.FileResponse(ROOT / "web" / "logo.svg")


async def settings_page(_):
    return web.FileResponse(ROOT / "web" / "settings.html")


async def settings_api(req):
    require(req, "admin")
    cfg = req.app[CFG]
    if req.method == "PUT":
        changes = (await obj(req)).get("values")
        if req.app[SOCKETS] or req.app[SVC].haru_lock.locked():
            raise Problem("Bitte zuerst laufende Sprachgespräche beenden", 409)
        settings.update(cfg, changes)
    return web.json_response(settings.describe(cfg))


async def completions(req):
    allowed = scopes(req)
    if not allowed:
        raise Problem("Ungültiger Schlüssel", 401)
    return await chat(req.app[SVC], req, await obj(req), allowed)


async def health(_):
    return web.json_response({"status": "ok"})


async def models(req):
    allowed = scopes(req)
    if not allowed:
        raise Problem("Ungültiger Schlüssel", 401)
    cfg = req.app[CFG]
    items = [m for m in TARGETS if m in allowed and m in cfg.agents]
    if cfg.haru and (DIRECT in allowed or "haru" in allowed):
        items.append(DIRECT)
    if DELEGATE in allowed and cfg.voice_enabled:
        items.append(DELEGATE)
    if "audio" in allowed:
        items = ["whisper-1", "piper"]
    return web.json_response({"object": "list", "data": [
        {"id": m, "object": "model", "created": 0, "owned_by": "voxbridge"} for m in items]})


async def status(req):
    require(req, "ui")
    return web.json_response(await req.app[SVC].status())


async def ask(req):
    if not scopes(req):
        raise Problem("Ungültiger Schlüssel", 401)
    data = await obj(req)
    target = data.get("target")
    if target not in ("haru", *TARGETS):
        raise Problem("Unbekanntes Ziel")
    require(req, target)
    text = await ask_text(req.app[SVC], target, data.get("text"))
    return web.json_response({"answer": text})


async def transcribe(req):
    require(req, "audio")
    if req.content_type != "multipart/form-data":
        raise Problem("multipart/form-data mit file erwartet", 415)
    data = await req.post()
    part = data.get("file")
    if not isinstance(part, web.FileField) or data.get("language", "de") not in ("de", "de-DE", ""):
        raise Problem("Audiodatei fehlt oder Sprache ungleich Deutsch")
    raw = await asyncio.to_thread(part.file.read, 8 * 1024 * 1024 + 1)
    if not 0 < len(raw) <= 8 * 1024 * 1024:
        raise Problem("Audiodatei fehlt oder ist zu groß", 413)
    ext = Path(part.filename or "audio.wav").suffix.lower()
    if ext not in (".mp3", ".mp4", ".mpeg", ".mpga", ".m4a", ".webm", ".ogg", ".opus", ".flac", ".wav"):
        ext = ".wav"
    result = await req.app[SVC].transcribe(raw, "voice" + ext)
    if data.get("response_format") == "text":
        return web.Response(text=result)
    return web.json_response({"text": result})


async def speech(req):
    require(req, "audio")
    data = await obj(req)
    fmt = data.get("response_format", "mp3")
    if fmt not in FORMATS:
        raise Problem("Unbekanntes Audioformat")
    pcm = await req.app[SVC].speak(data.get("input"))
    body, mime = await encode(pcm, fmt)
    return web.Response(body=body, content_type=mime)


async def realtime(req):
    model = req.query.get("model", DIRECT)
    if model == "higurashi-ai/Haru-4B":
        model = DIRECT
    if model not in MODELS:
        raise Problem("Unbekanntes Echtzeitmodell", 400, "model_not_found")
    browser = "Authorization" not in req.headers and bool(req.headers.get("Origin"))
    if not browser:
        require(req, model)
    pool = req.app[SOCKETS]
    if len(pool) >= 12:
        raise Problem("Keine freien Verbindungen", 429)
    ws = web.WebSocketResponse(compress=False, heartbeat=25, max_msg_size=524288, timeout=2)
    await ws.prepare(req)
    pool.add(ws)
    try:
        if browser:
            first = await ws.receive(timeout=6)
            item = unpack(first.data) if first.type == WSMsgType.TEXT else {}
            roles = req.app[CFG].scopes(item.get("key"))
            if item.get("type") != "bridge.auth" or "ui" not in roles or model not in roles:
                raise Problem("Ungültiger UI-Schlüssel", 401, "unauthorized")
        log.info("Anruf gestartet (%s)", model)
        async with asyncio.timeout(3650):
            await Channel(ws, req.app[SVC], model).run()
    except asyncio.CancelledError:
        raise
    except (ConnectionResetError, BrokenPipeError):
        pass
    except Exception as exc:
        log.warning("Anruf %s beendet (%s)", model, type(exc).__name__)
        problem = exc if isinstance(exc, Problem) else Problem("Anruf abgebrochen. Dienst und Zeitlimit prüfen.", 502)
        with contextlib.suppress(Exception):
            await ws.send_json({"type": "error", "error": error(problem)})
    finally:
        pool.discard(ws)
        await ws.close()
    return ws


async def lifespan(app):
    timeout = ClientTimeout(total=None, connect=6, sock_connect=5)
    async with ClientSession(timeout=timeout, trust_env=False, cookie_jar=DummyCookieJar()) as client:
        app[SVC] = Services(app[CFG], client)
        cfg = app[CFG]
        server = None
        if cfg.wyoming_bind:
            from wyoming_server import start_wyoming
            server = await start_wyoming(app[SVC], cfg.wyoming_bind, cfg.wyoming_port)
            log.info("Wyoming auf %s:%d aktiv. Nur in geschützten Netzen verwenden.",
                     cfg.wyoming_bind, cfg.wyoming_port)
        try:
            yield
        finally:
            if server:
                server.close()
                await server.wait_closed()


async def closing(app):
    await asyncio.gather(*(s.close(code=1001) for s in list(app[SOCKETS])), return_exceptions=True)


def make_app(cfg):
    app = web.Application(client_max_size=9 * 1024 * 1024, middlewares=[protect])
    app[CFG], app[SOCKETS] = cfg, set()
    app.cleanup_ctx.append(lifespan)
    app.on_shutdown.append(closing)
    app.add_routes([web.get("/", index), web.get("/logo.svg", logo), web.get("/health", health), web.get("/v1/models", models),
                    web.get("/settings", settings_page), web.get("/admin/settings", settings_api),
                    web.put("/admin/settings", settings_api), web.post("/v1/chat/completions", completions),
                    web.get("/api/status", status), web.post("/api/ask", ask), web.get("/v1/realtime", realtime),
                    web.post("/v1/audio/transcriptions", transcribe), web.post("/v1/audio/speech", speech)])
    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    config = settings.load()
    web.run_app(make_app(config), host=config.bind, port=config.port, access_log=None, shutdown_timeout=4)

