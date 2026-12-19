import asyncio, base64, json, os, re, sys, time, urllib.request, urllib.error, wave, io
IP, TOKEN = os.environ["IP"], os.environ["TOKEN"]
BASE = f"http://{IP}:8891/v1"
def http(url, data=None, token=None, form=False, method=None):
    h = {"Authorization": "Bearer " + token} if token else {}
    body = None
    if data is not None:
        body = (urllib.parse.urlencode(data) if form else json.dumps(data)).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded" if form else "application/json"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, body, h, method=method), timeout=600) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, url, e.read()[:600]); raise
def sdk():
    from openai import OpenAI
    c = OpenAI(base_url=BASE, api_key=TOKEN, max_retries=0, timeout=120)
    print("SDK models", [m.id for m in c.models.list()])
    for text in ("Hallo, wie geht es dir?", "Was ist die Hauptstadt von Frankreich?"):
        t = time.time()
        try: print("SDK chat", repr(c.chat.completions.create(model="haru-4b", messages=[{"role":"user","content":text}]).choices[0].message.content), round(time.time()-t,1), "s")
        except Exception as e: print("SDK chat failed", type(e).__name__, e, round(time.time()-t,1), "s")
    pcm = c.audio.speech.create(model="piper", voice="thorsten", input="Hallo, wie geht es dir heute?", response_format="pcm").read()
    print("SDK speech bytes", len(pcm))
    buf = io.BytesIO(); w = wave.open(buf,"wb"); w.setparams((1,2,24000,0,"NONE","NONE")); w.writeframes(pcm); w.close()
    print("SDK transcription", c.audio.transcriptions.create(model="whisper-1", file=("a.wav", buf.getvalue()), language="de").text)
    return pcm
async def realtime(pcm):
    from openai import AsyncOpenAI
    c = AsyncOpenAI(base_url=BASE, api_key=TOKEN)
    kinds, text, audio = [], "", 0
    async with c.realtime.connect(model="haru-4b") as conn:
        async def send():
            data = pcm + bytes(48000 * 12)
            for i in range(0, len(data), 4800):
                await conn.input_audio_buffer.append(audio=base64.b64encode(data[i:i+4800]).decode()); await asyncio.sleep(.1)
        task = asyncio.create_task(send())
        try:
            async with asyncio.timeout(20):
                async for e in conn:
                    if e.type not in kinds: kinds.append(e.type)
                    if e.type == "error": print("RT error", e.error)
                    if e.type.endswith("transcript.delta"): text += e.delta
                    if e.type == "response.output_audio.delta": audio += len(base64.b64decode(e.delta))
        except TimeoutError: pass
        except Exception as e: print("RT ended", type(e).__name__, e)
        task.cancel()
    print("SDK realtime events", kinds); print("SDK realtime text", repr(text), "audio s", audio/48000)
def home_assistant():
    u = "http://127.0.0.1:8123"; cid = u + "/"
    for _ in range(100):
        try: http(u + "/api/onboarding"); break
        except Exception: time.sleep(3)
    code = http(u + "/api/onboarding/users", {"client_id": cid, "name": "T", "username": "t", "password": "test-only-123", "language": "de"})["auth_code"]
    tok = http(u + "/auth/token", {"grant_type": "authorization_code", "code": code, "client_id": cid}, form=True)["access_token"]
    print("HA version", http(u + "/api/config", token=tok)["version"])
    f = http(u + "/api/config/config_entries/flow", {"handler": "llama_cpp"}, tok)
    f = http(u + "/api/config/config_entries/flow/" + f["flow_id"], {"base_url": BASE, "api_key": TOKEN}, tok)
    print("HA step", f.get("step_id"), f.get("errors"), json.dumps(f.get("data_schema"))[:300])
    t = time.time()
    f = http(u + "/api/config/config_entries/flow/" + f["flow_id"], {"chat_model": "haru-4b"}, tok)
    print("HA result", f["type"], f.get("title"), f.get("errors"), round(time.time()-t,1), "s")
    time.sleep(5)
    ids = [s["entity_id"] for s in http(u + "/api/states", token=tok) if s["entity_id"].startswith("conversation.")]
    print("HA agents", ids)
    agent = [i for i in ids if "haru" in i]
    if agent:
        for q in ("Hallo, wie geht es dir?", "Erzähl mir etwas über Berlin."):
            t = time.time(); r = http(u + "/api/conversation/process", {"text": q, "language": "de", "agent_id": agent[0]}, tok)
            print("HA answer", json.dumps(r["response"], ensure_ascii=False)[:400], round(time.time()-t,1), "s")
import urllib.parse
for name, run in (("sdk", lambda: asyncio.run(realtime(sdk()))), ("ha", home_assistant)):
    try: run()
    except Exception as e: print("FAILED", name, type(e).__name__, e)
