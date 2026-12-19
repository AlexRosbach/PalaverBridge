"""OpenAI Chat Completions ingress. The server alone determines the upstream."""
import json
import secrets
import time

import aiohttp
from aiohttp import web

from dialogue import ask_haru
from services import COMPANION, DIRECT, TARGETS, Problem, Turn

FORWARD = frozenset(("messages", "stream", "temperature", "top_p", "max_tokens", "max_completion_tokens",
                     "tools", "tool_choice", "parallel_tool_calls", "stop", "response_format", "stream_options",
                     "seed", "presence_penalty", "frequency_penalty", "reasoning_effort", "logprobs", "top_logprobs"))


async def ask_text(s, target, text):
    if target == "haru":
        return await ask_haru(s, text)
    return await Turn(s, target).ask(text)


def user_text(body):
    messages = body["messages"]
    last = messages[-1]
    if last.get("role") != "user":
        raise Problem("Das gewählte Ziel erwartet zum Schluss eine Nutzernachricht")
    content = last.get("content")
    if isinstance(content, list):
        if not all(isinstance(part, dict) and part.get("type") == "text"
                   and isinstance(part.get("text"), str) for part in content):
            raise Problem("Für dieses Ziel sind nur Textnachrichten möglich")
        content = "\n".join(part["text"] for part in content)
    if not isinstance(content, str) or not content.strip():
        raise Problem("Text fehlt")
    return content


async def llm_completion(s, req, data):
    if "llm" not in s.cfg.agents:
        raise Problem("LLM-Basisadresse und Modell fehlen", 503, "not_configured")
    base, key, model = s.cfg.agents["llm"]
    payload = {k: v for k, v in data.items() if k in FORWARD}
    payload["model"] = model
    url = base + "/chat/completions"
    if not data.get("stream"):
        result = await s.post(url, key, "LLM", json=payload, optional_key=True)
        if not result.get("choices"):
            raise Problem("LLM lieferte keine Chat-Antwort", 502)
        result["model"] = data["model"]
        return web.json_response(result)
    if s.requests.locked():
        raise Problem("Zu viele gleichzeitige Aufträge", 429)
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    out = None
    async with s.requests:
        try:
            async with s.http.post(url, headers=headers, allow_redirects=False, json=payload,
                                   timeout=aiohttp.ClientTimeout(total=600, sock_read=150, connect=6)) as r:
                if r.status != 200 or r.content_type != "text/event-stream":
                    raise Problem(f"LLM lieferte keinen Ereignisstrom (HTTP {r.status})", 502)
                out = web.StreamResponse(headers={"Content-Type": "text/event-stream",
                                                  "Cache-Control": "no-store", "X-Accel-Buffering": "no"})
                await out.prepare(req)
                async for part in r.content.iter_chunked(16384):
                    await out.write(part)
                await out.write_eof()
                return out
        except (aiohttp.ClientError, TimeoutError, ConnectionError) as exc:
            if out is not None and out.prepared:
                out.force_close()
                return out
            raise Problem("LLM-Verbindung fehlgeschlagen", 502) from exc


async def chat(s, req, data, allowed):
    if not allowed:
        raise Problem("Ungültiger Schlüssel", 401)
    model = data.get("model")
    # There is no wait to bridge in a written conversation.
    target = {DIRECT: "haru", COMPANION: "hermes"}.get(model, model)
    if target not in ("haru", *TARGETS):
        raise Problem("Unbekanntes Chatmodell", 400, "model_not_found")
    if target not in allowed:
        raise Problem("Schlüssel ist für dieses Ziel gesperrt", 403, "forbidden")
    messages = data.get("messages")
    if not isinstance(messages, list) or not messages or not all(isinstance(m, dict) for m in messages) \
            or not isinstance(data.get("stream", False), bool):
        raise Problem("Ungültige Nachrichten oder Streaming-Option")
    if target == "llm":
        return await llm_completion(s, req, data)
    fmt = data.get("response_format")
    # Clients such as Home Assistant always offer their tools. A model may answer without calling one,
    # so only a forced call is an error.
    forced = data.get("tool_choice") not in (None, "auto", "none") or data.get("function_call") not in (None, "auto", "none")
    if forced or (fmt is not None and (not isinstance(fmt, dict) or fmt.get("type", "text") != "text")):
        raise Problem("Erzwungene Tools und strukturierte Ausgaben benötigen das Modell llm")
    answer = await ask_text(s, target, user_text(data))
    common = {"id": "chatcmpl-" + secrets.token_hex(14), "created": int(time.time()), "model": model}
    msg = {"role": "assistant", "content": answer}
    if not data.get("stream"):
        return web.json_response({**common, "object": "chat.completion",
                                  "choices": [{"index": 0, "message": msg, "finish_reason": "stop"}]})
    # Fixed targets only expose a complete answer. Preserve SSE framing without invented tokens.
    def chunk(delta, reason):
        event = {**common, "object": "chat.completion.chunk",
                 "choices": [{"index": 0, "delta": delta, "finish_reason": reason}]}
        return "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
    return web.Response(text=chunk(msg, None) + chunk({}, "stop") + "data: [DONE]\n\n",
                        content_type="text/event-stream")

