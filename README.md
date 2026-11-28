# Claude Content Studio

A local Windows dashboard that uses **your own Claude Code** for ideas, scripts, episodic
stories, video scenes and analytics reports, and renders animated videos on your laptop.

## Install (once)
1. Install **Python 3.10+** (tick "Add Python to PATH").
2. Install **Claude Code** (https://docs.claude.com/en/docs/claude-code/overview), open a
   terminal, run `claude`, sign in, then exit.
3. Unzip this folder somewhere permanent, such as `Documents\claude-content-studio`.
4. Double-click `setup.bat`. It downloads free packages and renders a test video.

## Use
- Double-click `start.bat`. The studio opens in Edge. Keep the black window open.
- To install it as an app: click **Install as app** in the sidebar, or Edge menu (...) >
  Apps > Install this site as an app. The installed icon works only while `start.bat` is running.
- `create-shortcut.bat` puts a launcher on your desktop.
- `schedule-daily.bat` creates daily ideas automatically.
- Set your **Settings** first.

### Make a video
1. Videos > type a topic or pick a script > **Write scenes with Claude**.
2. Record each scene in the app (or upload audio). A recording sets that scene's length.
3. **Render video**, then download the MP4 and the .srt captions.
4. Watch it fully before posting. You upload to YouTube and Instagram yourself.

For long videos, try 3-5 minutes first. Rendering time grows with length.
Manual command: `.venv\Scripts\python.exe renderer\render.py library\videos\<name>`

## Use it from the Claude Code terminal
Run `claude` inside this folder, then: `/niches`, `/daily`, `/pack`, `/series`, `/episode`,
`/video`, `/analyze`. In the terminal, tell Claude where to save the result.

## What it does not do
- No AI-generated realistic footage, and no AI voice. Videos are animated graphics plus your voice.
- It does not log in to YouTube or Instagram, auto-post, or pull live statistics.
  You export CSV files or type the numbers.
- It does not guarantee views, trends or earnings.

## What is not Claude
Python, Playwright, a browser and ffmpeg are free tools on your PC that run the app and turn
scenes into video. They are not AI services. Claude is the only AI.

## Cost and privacy
- No other paid service is needed. Every Claude task uses your Claude plan or API limits.
  If an `ANTHROPIC_API_KEY` variable is set, Claude Code may bill API usage.
- Your files stay in this folder, but anything Claude reads for a task (profile, scripts,
  imported CSVs) is sent to Anthropic. Remove personal data from CSVs first.

## Safety
- The app listens only on this computer (127.0.0.1). Never expose port 8765 to a network.
- Dashboard tasks give Claude no terminal access, skip your connected MCP servers, and are
  limited to file tools inside the project plus web search and web fetch.
- Web pages can contain misleading instructions. Check sources and read results before use.

## Folders
`library/` your work (back this up) · `data/profile.json` channel profile ·
`.claude/commands/` how Claude does each job (edit to change the style) ·
`renderer/template.html` video look.

## Troubleshooting
- "Claude Code was not found": run `claude --version`; restart after installing.
- Task fails: open **Details** on the red box. Usual causes: not signed in, usage limit
  reached, or an old Claude Code (`claude update`).
- Microphone blocked: allow it for 127.0.0.1 in Edge site permissions.
- Daily task failed: see `library\daily-error.log`.
