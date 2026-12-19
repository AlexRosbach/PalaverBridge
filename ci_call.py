import asyncio, base64, io, os, time, wave, json, sys
from openai import AsyncOpenAI
BASE=f"http://{os.environ['IP']}:8891/v1"
async def main():
    c=AsyncOpenAI(base_url=BASE,api_key=os.environ["TOKEN"],timeout=200)
    print("MODELS",[m.id async for m in await c.models.list()])
    for q in ("Was steht heute in meinem Kalender?","Mach bitte das Licht im Wohnzimmer aus."):
        pcm=(await c.audio.speech.create(model="piper",voice="thorsten",input=q,response_format="pcm")).read()
        async with c.realtime.connect(model="haru-hermes") as conn:
            async def send():
                for i in range(0,len(pcm),4800): await conn.input_audio_buffer.append(audio=base64.b64encode(pcm[i:i+4800]).decode()); await asyncio.sleep(.1)
                while True: await conn.input_audio_buffer.append(audio=base64.b64encode(bytes(4800)).decode()); await asyncio.sleep(.1)
            task=asyncio.create_task(send()); audio={}; t0=None
            try:
                async with asyncio.timeout(200):
                    async for e in conn:
                        if e.type=="input_audio_buffer.committed": t0=time.time()
                        now=round(time.time()-(t0 or time.time()),1)
                        if e.type.endswith("transcription.completed"): print("USER",now,e.transcript)
                        if e.type=="response.created": rid=e.response.id; audio[rid]=b""; print("RESPONSE",now)
                        if e.type=="response.output_audio.delta": audio[e.response_id]+=base64.b64decode(e.delta)
                        if e.type=="error": print("ERROR",e.error)
                        if e.type=="response.done":
                            part=e.response.output[0].content[0].transcript
                            b=io.BytesIO(); w=wave.open(b,"wb"); w.setparams((1,2,24000,0,"NONE","NONE")); w.writeframes(audio[rid]); w.close()
                            heard=(await c.audio.transcriptions.create(model="whisper-1",file=("a.wav",b.getvalue()),language="de")).text
                            print("DONE",now,"seconds",round(len(audio[rid])/48000,1),"transcript",repr(part),"heard",repr(heard))
                            if part: break
            except TimeoutError: print("TIMEOUT")
            task.cancel()
asyncio.run(main())
