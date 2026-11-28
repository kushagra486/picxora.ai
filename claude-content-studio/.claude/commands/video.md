---
description: Turn a topic or script into a renderable scene file
---
Request: $ARGUMENTS

Read renderer/SCENE_FORMAT.md. If the request names a source file, read it and base the
video on it. Write ONLY valid JSON to the requested scenes.json path. Narration must be
the full spoken script. Read data/profile.json: if the language is Hinglish, give every
scene a `voice` line in Devanagari (see SCENE_FORMAT.md) so the generated voice sounds right. Use `art` scenes with simple original SVG where a picture helps,
keeping each character's look the same in every scene.
For long videos build the file in order and make sure the JSON is complete and valid.
