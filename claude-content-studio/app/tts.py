"""Optional generated voice using Kokoro (Apache-2.0), running on this PC.
Install with setup-voice.bat. Without it, the studio works as before (record your own voice).

Test: .venv\\Scripts\\python.exe app\\tts.py
"""
import importlib.util, re, sys
from pathlib import Path

# id -> label. The first letter of the id is Kokoro's language code (h = Hindi, a = US, b = UK).
VOICES = {
    "hf_alpha": "Hindi, female (Alpha)", "hf_beta": "Hindi, female (Beta)",
    "hm_omega": "Hindi, male (Omega)", "hm_psi": "Hindi, male (Psi)",
    "af_heart": "English US, female (Heart)", "af_bella": "English US, female (Bella)",
    "am_michael": "English US, male (Michael)", "am_fenrir": "English US, male (Fenrir)",
    "bf_emma": "English UK, female (Emma)", "bm_george": "English UK, male (George)",
}
DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_pipes = {}


def available():
    return all(importlib.util.find_spec(m) is not None for m in ("kokoro", "soundfile"))


def pick_voice(profile):
    v = str(profile.get("voice", ""))
    if v in VOICES:
        return v
    return "af_heart" if str(profile.get("language", "")).strip().lower() == "english" else "hf_alpha"


def pick_speed(profile):
    try:
        return min(1.5, max(0.6, float(profile.get("voice_speed") or 1.0)))
    except ValueError:
        return 1.0


def text_for(scene, voice):
    """The words to speak. Hindi voices need Devanagari: use the scene's `voice` line if present."""
    text = (scene.get("voice") or scene.get("narration") or "").strip()
    if not text:
        raise ValueError("This scene has no narration to speak")
    if voice[0] == "h" and not DEVANAGARI.search(text):
        raise ValueError("Hindi voices need the words in Devanagari. Ask Claude to write the scenes again "
                         "(it adds a Devanagari \"voice\" line), or add one under Edit scenes.")
    return text


def synth(text, voice, speed, out_path):
    import numpy as np, soundfile as sf
    from kokoro import KPipeline
    lang = voice[0]
    if lang not in _pipes:  # loading takes a few seconds, so keep one pipeline per language
        _pipes[lang] = KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M")
    parts = [a.numpy() if hasattr(a, "numpy") else a
             for _, _, a in _pipes[lang](text, voice=voice, speed=speed) if a is not None]
    if not parts:
        raise RuntimeError("The voice model returned no audio")
    out_path = Path(out_path)
    tmp = out_path.with_name(out_path.stem + ".tmp.wav")
    sf.write(tmp, np.concatenate(parts), 24000)
    tmp.replace(out_path)


if __name__ == "__main__":
    # downloads the model once (about 330 MB) and checks both languages work
    import tempfile
    if not available():
        sys.exit("Kokoro is not installed. Run setup-voice.bat.")
    with tempfile.TemporaryDirectory() as d:
        synth("नमस्ते! आवाज़ तैयार है।", "hf_alpha", 1.0, Path(d) / "hi.wav")
        synth("Hello! The voice is ready.", "af_heart", 1.0, Path(d) / "en.wav")
    print("Voice OK")
