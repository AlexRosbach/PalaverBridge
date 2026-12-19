import json,time
from http.server import *
class H(BaseHTTPRequestHandler):
    def log_message(s,*a): pass
    def out(s,b,t="application/json"):
        s.send_response(200); s.send_header("Content-Type",t); s.send_header("Content-Length",str(len(b))); s.end_headers(); s.wfile.write(b)
    def do_GET(s): s.out(json.dumps({"object":"list","data":[{"id":"qwen4","object":"model","context_length":131072}]}).encode())
    def do_POST(s):
        d=json.loads(s.rfile.read(int(s.headers["Content-Length"]))); print("LLM",s.path,d.get("model"),"tools",len(d.get("tools") or []),"stream",d.get("stream"),flush=True)
        time.sleep(70 if d.get("tools") else 1); a="Heute um zehn Uhr hast du einen Zahnarzttermin."
        if d.get("stream"):
            c=lambda x,r=None:"data: "+json.dumps({"id":"x","object":"chat.completion.chunk","created":1,"model":"qwen4","choices":[{"index":0,"delta":x,"finish_reason":r}]})+"\n\n"
            s.out((c({"role":"assistant","content":a})+c({},"stop")+"data: [DONE]\n\n").encode(),"text/event-stream")
        else: s.out(json.dumps({"id":"x","object":"chat.completion","created":1,"model":"qwen4","choices":[{"index":0,"message":{"role":"assistant","content":a},"finish_reason":"stop"}],"usage":{"prompt_tokens":1,"completion_tokens":1,"total_tokens":2}}).encode())
ThreadingHTTPServer(("127.0.0.1",9000),H).serve_forever()
