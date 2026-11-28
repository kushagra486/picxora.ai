"""Claude Content Studio: local dashboard. Listens on 127.0.0.1 only.
AI text work is done by your own Claude Code install (`claude -p`)."""
import csv, datetime as dt, io, json, os, queue, re, secrets, shutil, subprocess, sys, threading, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import tts

ROOT = Path(__file__).resolve().parent.parent
LIB, DATA, STATIC = ROOT / "library", ROOT / "data", ROOT / "app" / "static"
PORT = int(os.environ.get("STUDIO_PORT", "8765"))
TOKEN = secrets.token_urlsafe(24)
AUDIO_EXT = (".webm", ".wav", ".mp3", ".m4a", ".ogg")
TIMEOUT = 45 * 60
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css",
         ".png": "image/png", ".webmanifest": "application/manifest+json", ".mp4": "video/mp4",
         ".srt": "text/plain; charset=utf-8", ".md": "text/plain; charset=utf-8",
         ".json": "application/json", ".webm": "audio/webm", ".wav": "audio/wav",
         ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".ogg": "audio/ogg"}

jobs, work = {}, {"ai": queue.Queue(), "render": queue.Queue(), "voice": queue.Queue()}


def slug(text, fallback="item"):
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48].strip("-")
    return s or f"{fallback}-{uuid.uuid4().hex[:6]}"


def inside(base, rel):
    p = (base / rel).resolve()
    if p != base.resolve() and base.resolve() not in p.parents:
        raise ValueError("Path is outside the allowed folder")
    return p


def video_dir(name):
    if not re.fullmatch(r"[a-z0-9-]{1,80}", name or ""):
        raise ValueError("Bad video name")
    return LIB / "videos" / name


# ---------- Claude Code ----------
def claude_command():
    exe = os.environ.get("CLAUDE_BIN") or shutil.which("claude")
    if not exe:
        raise RuntimeError("Claude Code was not found. Install it, run `claude` once to sign in, then restart.")
    # All arguments are fixed. User text goes through stdin only.
    return [exe, "-p", "--output-format", "text", "--permission-mode", "acceptEdits",
            "--tools", "Read,Write,Edit,Glob,Grep,WebSearch,WebFetch",
            "--allowedTools", "WebSearch,WebFetch", "--disallowedTools", "Bash",
            "--setting-sources", "project", "--strict-mcp-config"]


def build_prompt(kind, request, target):
    return (f"Read CLAUDE.md and follow the instructions in .claude/commands/{kind}.md.\n"
            f"Today is {dt.date.today().isoformat()}.\n"
            f"Write the result to exactly this file: {target}\n"
            f"Request from the owner:\n{request}\n"
            "When finished, reply with a short summary.")


def plan(kind, f):
    """Turn a dashboard form into (request text, target file)."""
    text = str(f.get("text", "")).strip()[:6000]
    today = dt.date.today().isoformat()
    now = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    if kind == "daily":
        return text or "Today's reel ideas for my channel.", f"library/daily/{today}.md"
    if kind == "niches":
        return text or "Find niches that suit me.", f"library/niches/{now}.md"
    if kind == "analyze":
        return text or "Analyse all imported data.", f"library/analytics/report-{now}.md"
    if kind == "pack":
        if not text:
            raise ValueError("Type a topic first")
        return f"Format: {'long' if f.get('format') == 'long' else 'short'}\nTopic: {text}", \
               f"library/packs/{now}-{slug(text, 'pack')}.md"
    if kind == "series":
        name = str(f.get("name", "")).strip()
        if not name or not text:
            raise ValueError("Give the series a name and a story idea")
        folder = slug(name, "series")
        if (LIB / "series" / folder / "bible.md").exists():
            raise ValueError("A series with this name already exists")
        return f"Series name: {name}\nStory idea: {text}", f"library/series/{folder}/bible.md"
    if kind == "episode":
        folder = str(f.get("series", ""))
        base = inside(LIB / "series", folder)
        if not folder or not (base / "bible.md").exists():
            raise ValueError("Choose a series first")
        used = [int(m.group(1)) for p in base.glob("episode-*.md") if (m := re.match(r"episode-(\d+)", p.stem))]
        n = max(used, default=0) + 1
        return f"Series folder: library/series/{folder}\nWrite episode {n}.\nOwner notes: {text or 'none'}", \
               f"library/series/{folder}/episode-{n:02d}.md"
    if kind == "video":
        source = str(f.get("source", ""))
        if not text and not source:
            raise ValueError("Type a topic or pick a source script")
        if source and not (inside(LIB, source).is_file() and source.endswith(".md")):
            raise ValueError("Source file not found")
        fmt = "long" if f.get("format") == "long" else "short"
        name = f"{now}-{slug(text or Path(source).stem, 'video')}"[:70].strip("-")
        req = f"Format: {fmt}\nTarget length: {str(f.get('length', ''))[:40] or 'your choice'}\nTopic: {text or 'from source'}"
        if source:
            req += f"\nSource file: library/{source}"
        return req, f"library/videos/{name}/scenes.json"
    raise ValueError("Unknown task")


def run_claude(job):
    target = ROOT / job["target"]
    target.parent.mkdir(parents=True, exist_ok=True)
    before = target.stat().st_mtime_ns if target.exists() else None
    r = subprocess.run(claude_command(), input=build_prompt(job["kind"], job["request"], job["target"]),
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=TIMEOUT)
    job["log"] = (r.stdout + ("\n" + r.stderr if r.returncode else "")).strip()[-4000:]
    if r.returncode:
        raise RuntimeError("Claude Code stopped with an error. See details.")
    if not target.exists() or target.stat().st_mtime_ns == before:
        raise RuntimeError("Claude finished but did not write the expected file. See details.")
    if job["kind"] == "video":
        check_scenes(target)


def check_scenes(path):
    sys.path.insert(0, str(ROOT / "renderer"))
    from render import load
    return load(path)


def run_render(job):
    p = subprocess.Popen([sys.executable, str(ROOT / "renderer" / "render.py"), str(ROOT / job["folder"])],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    lines = []
    for line in p.stdout:
        lines = (lines + [line.rstrip()])[-30:]
        job["log"] = "\n".join(lines)
    if p.wait():
        raise RuntimeError("Render failed. See details.")


def profile():
    return json.loads((DATA / "profile.json").read_text(encoding="utf-8-sig"))


def run_voice(job):
    if not tts.available():
        raise RuntimeError("Generated voice is not installed. Run setup-voice.bat, then restart the studio.")
    d, n = ROOT / job["folder"], job["scene"]
    if busy(job["folder"]):
        raise RuntimeError("Wait for the render to finish")
    scenes = check_scenes(d / "scenes.json")["scenes"]
    if n > len(scenes):
        raise RuntimeError("This scene no longer exists")
    p = profile()
    voice = tts.pick_voice(p)
    text = tts.text_for(scenes[n - 1], voice)
    job["log"] = f"Voice {voice}: {text[:300]}"
    (d / "audio").mkdir(exist_ok=True)
    out = d / "audio" / f"scene-{n:02d}.wav"
    tts.synth(text, voice, tts.pick_speed(p), out)
    for e in AUDIO_EXT:  # the new file replaces any earlier recording
        if e != ".wav":
            (d / "audio" / f"scene-{n:02d}{e}").unlink(missing_ok=True)


RUNNERS = {"ai": run_claude, "render": run_render, "voice": run_voice}


def worker(kind):
    while True:
        job = work[kind].get()
        job["status"] = "running"
        try:
            RUNNERS[kind](job)
            job["status"] = "done"
        except subprocess.TimeoutExpired:
            job.update(status="failed", error="Timed out after 45 minutes")
        except Exception as e:
            job.update(status="failed", error=str(e))


def add_job(queue_name, **fields):
    for j in jobs.values():
        if j["target"] == fields["target"] and j["status"] in ("queued", "running"):
            raise ValueError("This task is already running")
    job = {"id": uuid.uuid4().hex[:10], "status": "queued", "log": "", "error": "", **fields}
    jobs[job["id"]] = job
    work[queue_name].put(job)
    return job


def busy(folder, kind="render"):
    return any(j["kind"] == kind and j.get("folder") == folder and j["status"] in ("queued", "running")
               for j in jobs.values())


# ---------- analytics ----------
def read_table(path):
    raw = path.read_bytes()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    text = raw.decode(enc, errors="replace")
    lines = text.splitlines()
    delim = None
    if lines and lines[0].lower().startswith("sep="):  # Excel hint used by some exports
        delim, lines = lines[0][4:5] or ",", lines[1:]
    if not lines:
        return [], []
    delim = delim or max(",;\t", key=lines[0].count)
    rows = [r for r in csv.reader(io.StringIO("\n".join(lines)), delimiter=delim) if any(c.strip() for c in r)]
    if not rows:
        return [], []
    head = rows[0]
    body = [(r + [""] * len(head))[:len(head)] for r in rows[1:] if r[0].strip().lower() != "total"]
    return head, body


def number(s):
    s = s.strip().replace(",", "").rstrip("%")
    try:
        v = float(s)
    except ValueError:
        return None
    return v if v == v and abs(v) != float("inf") else None


def summarise(path):
    head, rows = read_table(path)
    metrics, labels = [], []
    for i, name in enumerate(head):
        vals = [number(r[i]) for r in rows if r[i].strip()]
        is_id = re.search(r"\bid\b", name, re.I)
        if vals and not is_id and sum(v is not None for v in vals) >= 0.8 * len(vals):
            metrics.append(i)
        else:
            labels.append(i)
    title = next((i for pat in ("title", "caption", "description") for i in labels if pat in head[i].lower()),
                 labels[-1] if labels else 0)
    return {"columns": head, "count": len(rows), "metrics": [head[i] for i in metrics],
            "items": [{"label": (r[title] if r else "")[:90],
                       "values": {head[i]: number(r[i]) for i in metrics}} for r in rows[:1000]]}


MANUAL = ["Date", "Platform", "Title", "Views", "Likes", "Comments", "Shares", "Saves", "Followers gained"]


def add_manual(f):
    platform = "instagram" if f.get("Platform") == "Instagram" else "youtube"
    path = LIB / "analytics" / f"manual-{platform}.csv"
    path.parent.mkdir(parents=True, exist_ok=True)
    row = []
    for k in MANUAL:
        v = str(f.get(k, "")).replace("\n", " ").strip()[:200]
        if v and v[0] in "=+-@":
            v = "'" + v  # keeps spreadsheet apps from running it as a formula
        row.append(v)
    if not row[2]:
        raise ValueError("Add the post title")
    new = not path.exists()
    with path.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(MANUAL)
        w.writerow(row)


def listing():
    def files(pattern):
        return sorted((p.relative_to(LIB).as_posix() for p in LIB.glob(pattern)), reverse=True)
    videos = [p.parent.name for p in LIB.glob("videos/*/scenes.json")]
    return {"daily": files("daily/*.md"), "niches": files("niches/*.md"), "packs": files("packs/*.md"),
            "reports": sorted(files("analytics/*.md"), key=lambda s: s[-18:], reverse=True),
            "csv": files("analytics/*.csv"),
            "series": {p.parent.name: sorted(x.name for x in p.parent.glob("*.md"))
                       for p in sorted(LIB.glob("series/*/bible.md"))},
            "videos": sorted(videos, reverse=True)}


def video_info(name):
    d = video_dir(name)
    raw = (d / "scenes.json").read_text(encoding="utf-8-sig")
    error, scenes = "", []
    try:
        scenes = check_scenes(d / "scenes.json")["scenes"]
    except Exception as e:
        error = str(e)
    audio = {}
    for n in range(1, len(scenes) + 1):
        for ext in AUDIO_EXT:
            if (d / "audio" / f"scene-{n:02d}{ext}").exists():
                audio[n] = f"videos/{name}/audio/scene-{n:02d}{ext}"
                break
    out = d / "output" / "video.mp4"
    return {"name": name, "raw": raw, "error": error, "audio": audio,
            "scenes": [{"narration": s.get("narration", ""), "heading": s.get("heading", ""),
                        "voice": s.get("voice", "")} for s in scenes],
            "output": f"videos/{name}/output/video.mp4" if out.exists() else "",
            "version": out.stat().st_mtime_ns if out.exists() else 0,
            "music": any((d / f"music{e}").exists() for e in AUDIO_EXT)}


def save_scenes(name, raw):
    d = video_dir(name)
    if not (d / "scenes.json").exists():
        raise ValueError("Video not found")
    if busy(f"library/videos/{name}"):
        raise ValueError("Wait for the render to finish")
    if busy(f"library/videos/{name}", "voice"):
        raise ValueError("Wait for the voice to finish")
    old = (d / "scenes.json").read_text(encoding="utf-8-sig")
    tmp = d / "scenes.tmp.json"
    tmp.write_text(raw, encoding="utf-8")
    try:
        check_scenes(tmp)
    except Exception:
        tmp.unlink()
        raise
    tmp.replace(d / "scenes.json")
    # recordings belong to the exact words; set aside any whose narration changed
    try:
        a, b = json.loads(old)["scenes"], json.loads(raw)["scenes"]
    except Exception:
        return
    for n, s in enumerate(a, 1):
        if n > len(b) or any(b[n - 1].get(k, "") != s.get(k, "") for k in ("narration", "voice")):
            for ext in AUDIO_EXT:
                f = d / "audio" / f"scene-{n:02d}{ext}"
                if f.exists():
                    f.replace(f.with_name(f.name + ".old"))


# ---------- HTTP ----------
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, ctype="application/json", code=200, extra=None):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        for k, v in {"Content-Type": ctype, "Content-Length": str(len(body)), "Cache-Control": "no-store",
                     "X-Content-Type-Options": "nosniff", **(extra or {})}.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        # blocks DNS-rebinding: only these Host names are served
        return self.headers.get("Host", "") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def send_media(self, path):
        size, start, end, code = path.stat().st_size, 0, None, 200
        end = size - 1
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if m and (m[1] or m[2]) and size:
            if m[1]:
                start, end = int(m[1]), min(int(m[2]) if m[2] else end, end)
            else:
                start = max(0, size - int(m[2]))
            if start > end:
                return self.send(b"", "text/plain", 416, {"Content-Range": f"bytes */{size}"})
            code = 206
        self.send_response(code)
        self.send_header("Content-Type", TYPES.get(path.suffix, "application/octet-stream"))
        self.send_header("Content-Length", str(max(0, end - start + 1)))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("X-Content-Type-Options", "nosniff")
        if code == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with path.open("rb") as fh:
            fh.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = fh.read(min(65536, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    def do_GET(self):
        if not self.local():
            return self.send({"error": "forbidden"}, code=403)
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/":
                html = (STATIC / "index.html").read_text(encoding="utf-8").replace("__TOKEN__", TOKEN)
                return self.send(html.encode(), TYPES[".html"], extra={
                    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                                               "img-src 'self' data:; media-src 'self' blob:; frame-ancestors 'none'"})
            if u.path.startswith("/static/"):
                p = inside(STATIC, u.path[8:])
                return self.send(p.read_bytes(), TYPES.get(p.suffix, "application/octet-stream"))
            if u.path == "/sw.js":
                return self.send((STATIC / "sw.js").read_bytes(), "text/javascript")
            if u.path.startswith("/media/"):
                p = inside(LIB, unquote(u.path[7:]))
                if p.suffix not in (".mp4", ".srt", *AUDIO_EXT) or not p.is_file():
                    raise FileNotFoundError
                return self.send_media(p)
            if u.path == "/api/state":
                return self.send({"profile": profile(), "voice": tts.available(), "voices": tts.VOICES, "library": listing(), "jobs": list(jobs.values())[-15:],
                                  "claude": bool(os.environ.get("CLAUDE_BIN") or shutil.which("claude")),
                                  "today": dt.date.today().isoformat()})
            if u.path == "/api/file":
                p = inside(LIB, q.get("path", ""))
                if p.suffix != ".md":
                    raise FileNotFoundError
                return self.send({"text": p.read_text(encoding="utf-8-sig", errors="replace")})
            if u.path == "/api/video":
                return self.send(video_info(q.get("name", "")))
            if u.path == "/api/table":
                p = inside(LIB, q.get("path", ""))
                if p.suffix != ".csv" or p.parent != (LIB / "analytics").resolve():
                    raise FileNotFoundError
                return self.send(summarise(p))
            self.send({"error": "not found"}, code=404)
        except (FileNotFoundError, IsADirectoryError):
            self.send({"error": "not found"}, code=404)
        except (BrokenPipeError, ConnectionError):
            pass
        except Exception as e:
            self.send({"error": str(e)}, code=400)

    def do_POST(self):
        # the token is only readable by this app's own page, so other websites cannot start tasks
        if not self.local() or not secrets.compare_digest(self.headers.get("X-Studio-Token", "").encode(), TOKEN.encode()):
            return self.send({"error": "This page is out of date. Reload the app."}, code=403)
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 <= size <= 80_000_000:
                raise ValueError("File is too large (80 MB maximum)")
            body = self.rfile.read(size)
            if u.path == "/api/audio":
                d, ext = video_dir(q.get("name")), q.get("ext", "")
                if not (d / "scenes.json").exists() or ext not in AUDIO_EXT or not body:
                    raise ValueError("Unsupported or empty audio file (use webm, wav, mp3, m4a or ogg)")
                if busy(f"library/videos/{d.name}"):
                    raise ValueError("Wait for the render to finish")
                if busy(f"library/videos/{d.name}", "voice"):
                    raise ValueError("Wait for the voice to finish")
                if q.get("scene") == "music":
                    base = d / "music"
                else:
                    n = int(q.get("scene", 0))
                    if not 1 <= n <= 200:
                        raise ValueError("Bad scene number")
                    base = d / "audio" / f"scene-{n:02d}"
                base.parent.mkdir(exist_ok=True)
                for e in AUDIO_EXT:
                    Path(f"{base}{e}").unlink(missing_ok=True)
                Path(f"{base}{ext}").write_bytes(body)
                return self.send({"ok": True})
            if u.path == "/api/csv":
                if not body:
                    raise ValueError("The file is empty")
                platform = "instagram" if q.get("platform") == "instagram" else "youtube"
                stem = slug(Path(q.get("filename", "data")).stem, "data")
                p = LIB / "analytics" / f"{platform}-{dt.datetime.now():%Y%m%d-%H%M%S}-{stem}.csv"
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(body)
                return self.send({"ok": True})
            f = json.loads(body or b"{}")
            if u.path == "/api/task":
                kind = f.get("kind")
                request, target = plan(kind, f)
                return self.send(add_job("ai", kind=kind, request=request, target=target))
            if u.path == "/api/render":
                d = video_dir(f.get("name"))
                check_scenes(d / "scenes.json")
                folder = f"library/videos/{d.name}"
                if busy(folder, "voice"):
                    raise ValueError("Wait for the voice to finish")
                return self.send(add_job("render", kind="render", folder=folder, target=folder + "/output/video.mp4"))
            if u.path == "/api/voice":
                d = video_dir(f.get("name"))
                scenes = check_scenes(d / "scenes.json")["scenes"]
                n = int(f.get("scene", 0))
                if not 1 <= n <= len(scenes):
                    raise ValueError("Bad scene number")
                folder = f"library/videos/{d.name}"
                if busy(folder):
                    raise ValueError("Wait for the render to finish")
                tts.text_for(scenes[n - 1], tts.pick_voice(profile()))  # fail now, not in the queue
                return self.send(add_job("voice", kind="voice", folder=folder, scene=n,
                                         target=f"{folder}/audio/scene-{n:02d}.wav"))
            if u.path == "/api/scenes":
                save_scenes(f.get("name"), str(f.get("raw", "")))
                return self.send({"ok": True})
            if u.path == "/api/profile":
                keys = ("channel_name", "niche", "language", "audience", "tone", "voice", "voice_speed")
                DATA.mkdir(exist_ok=True)
                (DATA / "profile.json").write_text(
                    json.dumps({k: str(f.get(k, ""))[:300] for k in keys}, indent=2, ensure_ascii=False), encoding="utf-8")
                return self.send({"ok": True})
            if u.path == "/api/manual":
                add_manual(f)
                return self.send({"ok": True})
            self.send({"error": "not found"}, code=404)
        except FileNotFoundError:
            self.send({"error": "not found"}, code=404)
        except Exception as e:
            self.send({"error": str(e)}, code=400)


def main():
    for sub in ("daily", "niches", "packs", "series", "videos", "analytics"):
        (LIB / sub).mkdir(parents=True, exist_ok=True)
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        sys.exit(f"Port {PORT} is busy. The studio may already be running: http://127.0.0.1:{PORT}")
    for kind in work:
        threading.Thread(target=worker, args=(kind,), daemon=True).start()
    print(f"Claude Content Studio is running at http://127.0.0.1:{PORT}  (keep this window open)", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    # on Windows two servers could otherwise share one port
    ThreadingHTTPServer.allow_reuse_address = os.name != "nt"
    main()
