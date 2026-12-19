"""PalaverBridge. Only same-origin browser clients are allowed."""
import asyncio
import contextlib
import logging
import re
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import ClientSession, ClientTimeout, DummyCookieJar, web

import settings
from auth import COOKIE, SESSION_SECONDS, Auth
from formats import FORMATS, encode
from gateway import ask_text, chat
from messages import error_body, language, translate
from realtime import Channel
from services import COMPANION, DELEGATE, DIRECT, SCOPE, TARGETS, Config, Problem, Services
from tokens import PREFIX, Tokens
from version import VERSION

log = logging.getLogger("bridge")
ROOT = Path(__file__).parent
CFG = web.AppKey("settings", Config)
SVC = web.AppKey("services", Services)
SOCKETS = web.AppKey("sockets", set)
AUTH = web.AppKey("auth", Auth)
TOKENS = web.AppKey("tokens", Tokens)
TOKEN_ID = web.ResponseKey("token", str)
MODELS = (DIRECT, COMPANION, DELEGATE, *TARGETS)
MAX_CALLS = 12
SESSION_SCOPES = frozenset(SCOPE["UI_API_KEY"] | SCOPE["ADMIN_API_KEY"])
# The only files served to a browser. Nothing is resolved from a request path.
ASSETS = {"/": "index.html", "/settings": "settings.html", "/logo.svg": "logo.svg",
          **{"/static/" + name: name for name in
             ("app.css", "theme.js", "shell.js", "session.js", "i18n.js", "calls.js", "settings.js", "tokens.js", "wave.js", "audio-worklet.js")}}


def bearer(request):
    auth = request.headers.get("Authorization", "")
    return auth[7:] if auth[:7].lower() == "bearer " else ""


def scopes(request):
    if "Authorization" in request.headers:
        key = bearer(request)
        return request.app[TOKENS].scopes(key) if key.startswith(PREFIX) else request.app[CFG].scopes(key)
    # The middleware rejects foreign origins, so other sites cannot use the cookie.
    return SESSION_SCOPES if request.app[AUTH].valid(request.cookies.get(COOKIE)) else frozenset()


def require(r, scope):
    roles = scopes(r)
    if not roles:
        raise Problem("Anmeldung erforderlich oder Schlüssel ungültig", 401, "unauthorized")
    if scope not in roles:
        raise Problem("Dieser Schlüssel ist für dieses Ziel gesperrt", 403, "forbidden")


def request_language(req):
    return language(req.query.get("lang") or req.headers.get("Accept-Language"))


def security_headers(req):
    # Older Safari versions do not match WebSockets with 'self', so name this host explicitly.
    host = req.host if re.fullmatch(r"[A-Za-z0-9.:\[\]-]+", req.host) else ""
    sockets = f" ws://{host} wss://{host}" if host else ""
    return {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
            "Permissions-Policy": "microphone=(self), camera=()",
            "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; worker-src 'self'; "
                                       f"img-src 'self'; connect-src 'self'{sockets}; form-action 'self'; "
                                       "frame-ancestors 'none'; base-uri 'none'"}


def http_error(exc):
    """Give OpenAI clients a JSON body for 404, 405 and 413 as well."""
    kind = "server_error" if exc.status >= 500 else "invalid_request_error"
    headers = {"Allow": exc.headers["Allow"]} if "Allow" in exc.headers else None
    return web.json_response({"error": {"type": kind, "message": exc.reason, "code": "http_error"}},
                             status=exc.status, headers=headers)


@web.middleware
async def protect(req, handler):
    origin = req.headers.get("Origin")
    lang = request_language(req)
    try:
        if origin:
            parsed = urlsplit(origin)
            if parsed.scheme not in ("https", "http") or parsed.netloc.lower() != req.host.lower():
                raise Problem("Ungültige Herkunft. Proxy muss den Host erhalten.", 403)
        result = await handler(req)
    except Problem as p:
        result = web.json_response({"error": error_body(p, lang)}, status=p.status)
    except web.HTTPException as exc:
        if exc.status < 400:
            raise
        result = http_error(exc)
    except (ValueError, KeyError, TypeError, RecursionError) as exc:
        # Usually malformed input. The log line keeps a defect in a handler from going unnoticed.
        log.warning("Anfrage %s %s abgelehnt (%s)", req.method, req.path, type(exc).__name__)
        result = web.json_response({"error": {"type": "invalid_request_error", "code": "invalid_request",
                                              "message": translate("Ungültige Anfrage", lang)}}, status=400)
    if not result.prepared:
        result.headers.update(security_headers(req))
        result.headers.setdefault("Cache-Control", "no-store")
    return result


async def obj(req):
    if req.content_type != "application/json":
        raise Problem("application/json erforderlich", 415)
    try:
        value = await req.json()
    except (ValueError, LookupError, RecursionError) as exc:
        raise Problem("Ungültiges JSON") from exc
    if not isinstance(value, dict):
        raise Problem("JSON-Objekt erwartet")
    return value


async def asset(req):
    # Revalidate on every load, so an update never mixes old scripts with a new page.
    return web.FileResponse(ROOT / "web" / ASSETS[req.path], headers={"Cache-Control": "no-cache"})


def signed_in(req):
    """Answer with a fresh session cookie."""
    https = req.secure or req.headers.get("X-Forwarded-Proto", "").split(",")[0].strip().lower() == "https"
    response = web.json_response({"authenticated": True})
    response.set_cookie(COOKIE, req.app[AUTH].create_session(), max_age=SESSION_SECONDS, path="/",
                        httponly=True, samesite="Strict", secure=https)
    return response


async def session(req):
    auth = req.app[AUTH]
    return web.json_response({"configured": auth.configured, "setup_open": auth.setup_open,
                              "authenticated": auth.valid(req.cookies.get(COOKIE))})


async def setup(req):
    await req.app[AUTH].setup((await obj(req)).get("password"))
    log.info("Passwort für die Oberfläche festgelegt")
    return signed_in(req)


async def login(req):
    await req.app[AUTH].login((await obj(req)).get("password"), req.remote)
    return signed_in(req)


async def logout(req):
    await obj(req)
    req.app[AUTH].end_session(req.cookies.get(COOKIE))
    response = web.json_response({"authenticated": False})
    response.del_cookie(COOKIE, path="/")
    return response


async def change_password(req):
    require(req, "admin")
    data = await obj(req)
    if req.app[SOCKETS]:
        raise Problem("Bitte zuerst laufende Sprachgespräche beenden", 409)
    # Storing a new password ends every session, including stolen ones.
    await req.app[AUTH].change(data.get("current"), data.get("password"), req.remote)
    return signed_in(req)


async def settings_api(req):
    require(req, "admin")
    cfg = req.app[CFG]
    if req.method == "PUT":
        changes = (await obj(req)).get("values")
        if req.app[SOCKETS] or req.app[SVC].haru_lock.locked():
            raise Problem("Bitte zuerst laufende Sprachgespräche beenden", 409)
        settings.update(cfg, changes)
    return web.json_response({**settings.describe(cfg), "version": VERSION})


def require_console(req):
    """Only the signed-in browser holds both scopes. No single key can issue further keys."""
    require(req, "admin")
    require(req, "ui")


async def list_tokens(req):
    require_console(req)
    return web.json_response({"tokens": req.app[TOKENS].list()})


async def create_token(req):
    require_console(req)
    data = await obj(req)
    token, item = req.app[TOKENS].create(data.get("name"), data.get("access"))
    log.info("API-Token erstellt (%s)", item["hint"])
    return web.json_response({**item, "token": token}, status=201)


async def delete_token(req):
    require_console(req)
    identifier = req.match_info["id"]
    req.app[TOKENS].delete(identifier)
    # A revoked token must not keep an open call.
    await asyncio.gather(*(ws.close(code=1008) for ws in list(req.app[SOCKETS]) if ws.get(TOKEN_ID) == identifier),
                         return_exceptions=True)
    return web.json_response({"deleted": True})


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
        if "hermes" in items and DIRECT in allowed and cfg.voice_enabled:
            items.append(COMPANION)
    if DELEGATE in allowed and cfg.voice_enabled:
        items.append(DELEGATE)
    if "audio" in allowed:
        items += ["whisper-1", "piper"]
    return web.json_response({"object": "list", "data": [
        {"id": m, "object": "model", "created": 0, "owned_by": "palaverbridge"} for m in items]})


async def status(req):
    require(req, "ui")
    return web.json_response({**await req.app[SVC].status(), "version": VERSION})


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
    for scope in (DIRECT, "hermes") if model == COMPANION else (model,):
        require(req, scope)
    lang = request_language(req)
    pool = req.app[SOCKETS]
    if len(pool) >= MAX_CALLS:
        raise Problem("Keine freien Verbindungen", 429)
    ws = web.WebSocketResponse(compress=False, heartbeat=25, max_msg_size=524288, timeout=2)
    await ws.prepare(req)
    key = bearer(req)
    item = req.app[TOKENS].find(key) if key.startswith(PREFIX) else None
    if item:
        ws[TOKEN_ID] = item["id"]
    pool.add(ws)
    try:
        log.info("Anruf gestartet (%s)", model)
        async with asyncio.timeout(3650):
            await Channel(ws, req.app[SVC], model, lang).run()
    except asyncio.CancelledError:
        raise
    except (ConnectionResetError, BrokenPipeError):
        pass
    except Exception as exc:
        log.warning("Anruf %s beendet (%s)", model, type(exc).__name__)
        problem = exc if isinstance(exc, Problem) else Problem("Anruf abgebrochen. Dienst und Zeitlimit prüfen.", 502)
        with contextlib.suppress(Exception):
            await ws.send_json({"type": "error", "error": error_body(problem, lang)})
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
    path = cfg.source.get("SETTINGS_PATH")
    app[CFG], app[SOCKETS], app[AUTH], app[TOKENS] = cfg, set(), Auth(path), Tokens(path)
    app.cleanup_ctx.append(lifespan)
    app.on_shutdown.append(closing)
    app.add_routes([*(web.get(path, asset) for path in ASSETS),
                    web.get("/health", health), web.get("/v1/models", models), web.get("/admin/settings", settings_api),
                    web.put("/admin/settings", settings_api), web.post("/v1/chat/completions", completions),
                    web.get("/api/status", status), web.post("/api/ask", ask),
                    web.get("/api/session", session), web.post("/api/setup", setup), web.post("/api/login", login),
                    web.post("/api/logout", logout), web.post("/api/password", change_password), web.get("/v1/realtime", realtime),
                    web.get("/api/tokens", list_tokens), web.post("/api/tokens", create_token),
                    web.delete("/api/tokens/{id}", delete_token),
                    web.post("/v1/audio/transcriptions", transcribe), web.post("/v1/audio/speech", speech)])
    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    config = settings.load()
    log.info("PalaverBridge %s auf %s:%d", VERSION, config.bind, config.port)
    web.run_app(make_app(config), host=config.bind, port=config.port, access_log=None, shutdown_timeout=4)

