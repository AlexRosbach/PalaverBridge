import asyncio, json, os, subprocess, sys, aiohttp, audioop, wave
KEY=os.environ["AUDIO"]; F=6400
Q=["Wie wird das Wetter morgen in Berlin?","Mach bitte das Licht im Wohnzimmer aus.","Was steht heute in meinem Kalender?","Such mir bitte ein Rezept für Kartoffelsuppe."]
P={ "kurz":{"language":"de","persona":"Hört aufmerksam zu und sagt immer nur ganz kurz „Moment, ich schau mal nach.“ oder „Einen Augenblick.“","backchannel":"high"},
 "assistentin":{"language":"de","name":"Haru","persona":"Assistentin am Telefon. Sie beantwortet nie etwas selbst, sondern bittet kurz um einen Moment Geduld, weil sie erst nachsehen muss.","situation":"Ein Anrufer stellt eine Frage. Haru muss erst nachsehen und sagt nur kurz Bescheid."}}
async def one(c,pcm,opts,seed):
    out=[];t=0
    async with c.ws_connect("ws://127.0.0.1:8890/v1/dialogue",max_msg_size=0) as ws:
        await ws.send_json({"type":"start","sample_rate":24000,"max_seconds":40,"seed":seed,**opts}); m=await ws.receive_json()
        if m["type"]!="started": return str(m)
        async def frame():
            txt=""
            while True:
                m=await ws.receive(timeout=60)
                if m.type==aiohttp.WSMsgType.BINARY: return txt,audioop.rms(m.data,2)
                txt+=json.loads(m.data).get("text","")
        await frame(); n=-(-len(pcm)//F); first=None
        for i in range(n+34):
            await ws.send_bytes(pcm[i*F:(i+1)*F].ljust(F,b"\0")); txt,r=await frame()
            if i>=n:
                if r>=65 and first is None: first=round((i-n)*.1333,1)
                if txt: out.append(txt)
            elif txt.strip(): out.append("<"+txt+">")
        await ws.send_json({"type":"hang_up"})
        async for m in ws: pass
    await asyncio.sleep(1)
    return f"start +{first}s: "+"".join(out)
async def main():
    async with aiohttp.ClientSession() as c:
        for q in Q:
            async with c.post("http://%s:8891/v1/audio/speech"%os.environ["IP"],json={"input":q,"response_format":"pcm"},headers={"Authorization":"Bearer "+KEY}) as r: pcm=await r.read()
            for name,o in P.items():
                for seed in (1,2):
                    try: print("FILL",name,"|",q,"|",await one(c,pcm+bytes(30720),o,seed),flush=True)
                    except Exception as e: print("FILL",name,"failed",repr(e)[:150],flush=True); await asyncio.sleep(5)
asyncio.run(main())
