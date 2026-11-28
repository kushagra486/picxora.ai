"""Render a scenes.json file into an MP4 (plus .srt). Animated graphics + your own voice.

Usage: python renderer/render.py library/videos/<name>
Optional: audio/scene-01.(webm|wav|mp3|m4a|ogg) per scene, and music.(mp3|wav|m4a) in the folder.
"""
import json, re, subprocess, sys, tempfile, wave
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
HERE = Path(__file__).resolve().parent
FPS = 30
ANIM = 1.5  # seconds of entrance animation; later frames only change with captions
SIZES = {"short": (1080, 1920), "long": (1920, 1080)}
LAYOUTS = {"title", "bullets", "stat", "quote", "dialogue", "art"}
AUDIO_EXT = (".webm", ".wav", ".mp3", ".m4a", ".ogg")
THEME = {"bg": "#0f1020", "bg2": "#2a1a5e", "accent": "#ffd166", "text": "#ffffff"}


def load(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise ValueError(f"scenes.json is not valid JSON (line {e.lineno}): {e.msg}")
    if not isinstance(data, dict) or data.get("format") not in SIZES:
        raise ValueError('"format" must be "short" or "long"')
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not 1 <= len(scenes) <= 200:
        raise ValueError('"scenes" must be a list of 1 to 200 scenes')
    for n, s in enumerate(scenes, 1):
        if not isinstance(s, dict) or s.get("layout") not in LAYOUTS:
            raise ValueError(f"scene {n}: layout must be one of {sorted(LAYOUTS)}")
        sec = s.get("seconds", 5)
        if not isinstance(sec, (int, float)) or not 1 <= sec <= 120:
            raise ValueError(f"scene {n}: seconds must be a number from 1 to 120")
        for key in ("kicker", "heading", "body", "stat", "narration", "voice", "svg"):
            if not isinstance(s.get(key, ""), str):
                raise ValueError(f"scene {n}: {key} must be text")
        if len(s.get("svg", "")) > 80_000:
            raise ValueError(f"scene {n}: svg is too large")
        if not all(isinstance(x, str) for x in s.get("bullets", [])):
            raise ValueError(f"scene {n}: bullets must be a list of text")
        if not all(isinstance(x, dict) for x in s.get("lines", [])):
            raise ValueError(f"scene {n}: lines must be a list of objects")
    theme = dict(THEME)
    for k, v in (data.get("theme") or {}).items():
        if k in THEME and re.fullmatch(r"#[0-9a-fA-F]{6}", str(v)):
            theme[k] = v
    data["theme"] = theme
    return data


def ff(*args):
    r = subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error", *map(str, args)],
                       capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise RuntimeError("ffmpeg failed: " + r.stderr[-800:])


def find_audio(folder, n):
    for ext in AUDIO_EXT:
        p = folder / "audio" / f"scene-{n:02d}{ext}"
        if p.exists():
            return p
    return None


def chunks(text, size):
    words, out = text.split(), []
    while words:
        out.append(" ".join(words[:size]))
        words = words[size:]
    return out


def timeline(parts, length):
    """Split `length` seconds between caption chunks in proportion to their characters."""
    total, t, out = sum(len(p) for p in parts) or 1, 0.0, []
    for p in parts:
        d = length * len(p) / total
        out.append((t, t + d, p))
        t += d
    return out


def stamp(t):
    ms = int(round(t * 1000))
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def launch(p):
    errors = []
    for opts in ({"channel": "msedge"}, {"channel": "chrome"}, {}):
        try:
            return p.chromium.launch(**opts)
        except Exception as e:
            errors.append(str(e).splitlines()[0])
    raise RuntimeError("No browser found. Run: python -m playwright install chromium\n" + "\n".join(errors))


def render(folder, log=print):
    folder = Path(folder).resolve()
    data = load(folder / "scenes.json")
    scenes, (w, h) = data["scenes"], SIZES[data["format"]]
    out_dir = folder / "output"
    out_dir.mkdir(exist_ok=True)
    srt, clock = [], 0.0
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        tmp = Path(tmp)
        browser = launch(p)
        page = browser.new_page(viewport={"width": w, "height": h})
        page.route(re.compile(r"^(https?|file|ftp):"), lambda route: route.abort())
        page.set_content((HERE / "template.html").read_text(encoding="utf-8"))
        segments = []
        for n, s in enumerate(scenes, 1):
            log(f"Scene {n}/{len(scenes)}")
            length, wav = float(s.get("seconds", 5)), None
            src = find_audio(folder, n)
            if src:
                wav = tmp / f"a{n}.wav"
                ff("-i", src, "-vn", "-ar", 48000, "-ac", 2, wav)
                with wave.open(str(wav)) as wf:
                    spoken = wf.getnframes() / wf.getframerate()
                # a recording sets the scene length, so captions stay in step with your voice
                length = max(2.0, spoken + 0.35)
            frames = int(round(length * FPS))
            length = frames / FPS
            caps = timeline(chunks(s.get("narration", ""), 5 if data["format"] == "short" else 9), length)
            for a, b, text in caps:
                srt.append(f"{len(srt)+1}\n{stamp(clock+a)} --> {stamp(clock+b)}\n{text}\n")
            clock += length
            page.evaluate("resetScale()")
            page.evaluate("([s,t,p]) => build(s,t,p)", [s, data["theme"], n / len(scenes)])
            seg = tmp / f"s{n:03}.mp4"
            audio_in = ["-i", str(wav)] if wav else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
            err = open(tmp / "ffmpeg.log", "w+b")
            enc = subprocess.Popen(
                [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS),
                 "-i", "-", *audio_in, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-ac", "2",
                 "-af", "apad", "-t", f"{length:.4f}", str(seg)], stdin=subprocess.PIPE, stderr=err)
            shot, last = None, None
            for f in range(frames):
                t = f / FPS
                cap = next((c for a, b, c in caps if a <= t < b), "")
                key = (f if t < ANIM else "hold", cap)
                if key != last:
                    page.evaluate("([t,c]) => seek(t,c)", [min(t, ANIM + 1), cap])
                    shot, last = page.screenshot(type="jpeg", quality=92), key
                enc.stdin.write(shot)
            enc.stdin.close()
            code = enc.wait()
            err.seek(0)
            message = err.read().decode(errors="replace")[-800:]
            err.close()
            if code:
                raise RuntimeError("ffmpeg failed: " + message)
            segments.append(seg)
        browser.close()
        listing = tmp / "list.txt"
        listing.write_text("".join(f"file '{s.name}'\n" for s in segments), encoding="utf-8")
        joined = tmp / "joined.mp4"
        ff("-f", "concat", "-safe", 0, "-i", listing, "-c", "copy", joined)
        final = out_dir / "video.mp4"
        music = next((folder / f"music{e}" for e in AUDIO_EXT if (folder / f"music{e}").exists()), None)
        if music:
            ff("-i", joined, "-stream_loop", -1, "-i", music, "-filter_complex",
               "[1:a]volume=0.12[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
               "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-t", f"{clock:.3f}",
               "-movflags", "+faststart", final)
        else:
            ff("-i", joined, "-c", "copy", "-movflags", "+faststart", final)
    (out_dir / "captions.srt").write_text("\n".join(srt), encoding="utf-8")
    log(f"Done: {final} ({clock:.1f} s)")
    return final


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    render(sys.argv[1])
