"""Temporary comparison, not part of the product."""
import io, json, re, resource, subprocess, sys, time, wave, urllib.request as u
from pathlib import Path
REPOS = {"base": "Systran/faster-whisper-base", "small": "Systran/faster-whisper-small",
         "medium": "Systran/faster-whisper-medium", "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo"}
S = ["Schalte das Licht im Wohnzimmer aus.", "Stell die Heizung im Bad auf einundzwanzig Grad.",
     "Mach die Rollläden im Schlafzimmer zur Hälfte zu.", "Ist das Garagentor noch offen?",
     "Schalte die Kaffeemaschine nicht ein.", "Wie warm ist es im Kinderzimmer?",
     "Spiele leise Musik in der Küche.", "Dimme die Stehlampe auf dreißig Prozent.",
     "Erinnere mich um achtzehn Uhr an die Waschmaschine.", "Welche Fenster im Obergeschoss sind offen?",
     "Hallo, dies ist ein kurzer Sprachtest in Hamburg.", "Aktiviere die Alarmanlage, wenn alle das Haus verlassen haben."]
NUM = {"21": "einundzwanzig", "30": "dreißig", "18": "achtzehn", "%": " prozent", "°": " grad "}
def words(t):
    t = t.lower()
    for a, b in NUM.items(): t = t.replace(a, b)
    return re.findall(r"\w+", t)
def dist(a, b):
    p = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        q = [i]
        for j, y in enumerate(b, 1): q.append(min(p[j] + 1, q[-1] + 1, p[j-1] + (x != y)))
        p = q
    return p[-1]
W = Path("/tmp/b"); W.mkdir(exist_ok=True)
if len(sys.argv) > 1:
    from faster_whisper import WhisperModel
    sys.path.insert(0, "voice"); from service import decode
    name, threads = sys.argv[1], int(sys.argv[2])
    t = time.time(); m = WhisperModel(str(W / name), device="cpu", compute_type="int8", cpu_threads=threads, local_files_only=True); load = time.time() - t
    err = n = exact = 0; times = []; bad = []
    for i, s in enumerate(S):
        for k in range(3):
            t = time.time()
            seg, _ = m.transcribe(decode((W / f"{i}-{k}.wav").read_bytes()), language="de", beam_size=5, temperature=0, vad_filter=True, condition_on_previous_text=False)
            got = "".join(x.text for x in seg).strip(); times.append(time.time() - t)
            d = dist(words(s), words(got)); err += d; n += len(words(s)); exact += not d
            if d and k == 0: bad.append(got)
    times.sort()
    print(f"RESULT {name} threads={threads} WER={err/n:.3f} exact={exact}/{len(S)*3} median={times[len(times)//2]:.2f}s max={times[-1]:.2f}s load={load:.1f}s rss={resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.0f}MiB")
    print("   ", " | ".join(bad)); sys.exit()
from piper_tts import PiperVoice
for f in ("", ".json"):
    u.urlretrieve("https://huggingface.co/rhasspy/piper-voices/resolve/0ca208afc2a2ee102b1e961e72e0a7e4907be3d0/de/de_DE/thorsten/medium/de_DE-thorsten-medium.onnx" + f, W / ("v.onnx" + f))
v = PiperVoice.load(str(W / "v.onnx")); dur = 0
for i, s in enumerate(S):
    for k in range(3):
        with wave.open(str(W / f"{i}-{k}.wav"), "wb") as w: v.synthesize_wav(s, w)
        with wave.open(str(W / f"{i}-{k}.wav")) as w: dur += w.getnframes() / w.getframerate()
print("mean audio", dur / 36)
for name, repo in REPOS.items():
    sha = json.load(u.urlopen(f"https://huggingface.co/api/models/{repo}"))["sha"]
    print("MODEL", name, repo, sha); (W / name).mkdir(exist_ok=True)
    for f in json.load(u.urlopen(f"https://huggingface.co/api/models/{repo}/tree/{sha}")):
        if f["path"].startswith(".") or f["path"].endswith(".md"): continue
        u.urlretrieve(f"https://huggingface.co/{repo}/resolve/{sha}/{f['path']}", W / name / f["path"])
        real = subprocess.check_output(["sha256sum", W / name / f["path"]], text=True).split()[0]
        print("FILE", f["path"], f["size"], real, "lfs-match" if f.get("lfs", {}).get("oid") == real else "")
    for th in ("2",): subprocess.run([sys.executable, __file__, name, th], check=True)
