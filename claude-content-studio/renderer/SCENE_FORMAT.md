# Scene file format (`scenes.json`)

Output must be strict JSON (no comments, no trailing commas).

```json
{
  "title": "Video title",
  "format": "short",
  "theme": {"bg": "#0f1020", "bg2": "#2a1a5e", "accent": "#ffd166", "text": "#ffffff"},
  "scenes": [
    {"layout": "title", "kicker": "SMALL LABEL", "heading": "Big hook", "body": "",
     "narration": "Exact words the owner will read aloud.", "seconds": 4}
  ]
}
```

- `format`: `short` = 1080x1920 (Reels/Shorts). `long` = 1920x1080 (YouTube).
- `layout`:
  - `title`: kicker, heading, body
  - `bullets`: heading, `bullets` (max 4 short strings)
  - `stat`: `stat` (a short big value), heading, body
  - `quote`: heading (the quote), body (who says it)
  - `dialogue`: heading, `lines`: [{"who": "Name", "text": "..."}] (max 4)
  - `art`: heading, body, `svg` (an original inline SVG illustration)
- `svg`: allowed on `art` only. Must include `xmlns="http://www.w3.org/2000/svg"` and a
  viewBox. Self-contained: no scripts, external links, images or web fonts. Under 60 KB.
- `narration`: what is spoken. It also becomes the on-screen captions and the .srt file.
- `voice` (optional): the same words for the generated voice. Hindi voices only read
  Devanagari, so when narration is Hinglish (Roman script), write `voice` in Devanagari with
  the exact same meaning and words; write English words as they sound (वीडियो, मिनट,
  सब्सक्राइब). Keep numbers as words if they should be spoken (पाँच). Not needed when the
  narration is already Devanagari or English.
- `seconds`: planned length (2-60). A longer voice recording stretches the scene.
- Keep headings under 70 characters (short) or 90 (long). No emoji in headings.

## Length guide (about 2.3 spoken words per second)
- short: 20-60 s, 5-12 scenes, hook in the first 2 seconds.
- long: usually 5-12 min, 30-90 scenes. Change layout often; a new scene every 6-15 s.
