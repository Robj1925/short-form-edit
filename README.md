# short-form-edit

A Claude Code skill that edits your talking-head videos for you.

You record yourself reading a script (with all the retakes, "ums," and dead air that go with it). This skill transcribes the recording, figures out which take of each line was the good one, throws away the silences and the flubbed retakes, and renders a clean cut with smooth, human-sounding transitions. What used to be an hour of scrubbing a timeline becomes one command.

The trick is that it treats your script as the ground truth. It does not guess what "good audio" is. It matches what you actually said against what you meant to say, and keeps the best clean take of each line, in order.

## What it does, step by step

1. **Transcribe.** It sends your audio to ElevenLabs Scribe and gets back every word with its exact start and end time. The transcript is cached next to your video, so it never transcribes the same file twice. When your free Scribe credits run out, or if you set no key at all, it automatically falls back to Parakeet, which transcribes fully offline and free on Apple Silicon.
2. **Select takes.** It splits the transcript into takes at natural pauses, matches each take against your script, and keeps the best clean run of each line. If you flubbed a line and said it again, the later, better take wins automatically.
3. **Cut and polish.** Every cut lands in a pause, snapped to a zero-crossing so there are no clicks, and transitions use a short L-cut overlap so the audio crossfades instead of hard-cutting. The result sounds edited by a person, not a robot.

It also prints, in plain English, exactly what the finished video will say, and which lines were never captured cleanly (so you know if you need a pickup shot).

## Requirements

- `ffmpeg` and `python3` installed.
- Transcription runs one of two ways, and it switches between them automatically:
  - **ElevenLabs Scribe** (most accurate): get a key at elevenlabs.io and set it in your shell. Scribe gives you a free pool of credits every month.
    ```
    export ELEVENLABS_API_KEY="your_key_here"
    ```
  - **Parakeet** (free, offline): set no key, or just let it take over when your Scribe credits run out. It runs entirely on your machine with no account and no limits. First use installs it automatically. The offline fallback needs Apple Silicon; on other platforms, use an ElevenLabs key.

## Install

Clone or download this repository, then drop the whole `short-form-edit` folder into your Claude Code skills directory:

```
git clone https://github.com/Robj1925/short-form-edit.git ~/.claude/skills/short-form-edit
```

The first run builds its own Python environment automatically.

## Your script file

The script is whatever you meant to say on camera, as text. Two formats work:

- **Any plain text or markdown file.** Just the words you plan to say. Headers, blockquotes, tables, and bracketed cues like `[VISUAL: ...]` are ignored automatically.
- **The short-form script format.** If your file has `## Hook`, `## Context`, `## The Meat`, and `## CTA` sections, only the narration inside those sections is used, so you can keep timing tables and visual notes in the same file.

The closer the script is to what you actually said, the better the edit. Ad-libs that are not in the script can get cut, so if you improvised a line you want to keep, add it to the script and re-run (the transcript is cached, so a re-run costs nothing).

## Use

Ask Claude Code to "edit my recording," or run it directly:

```
~/.claude/skills/short-form-edit/scripts/edit_short.sh \
  "path/to/recording.mov" \
  "path/to/script.md" \
  "path/to/output-edited.mov"
```

Add a fourth argument to change the overlap amount in seconds (default `0.25`; use `0` for plain hard cuts):

```
... "output-edited.mov" 0.4
```

## If a cut comes out wrong

The tool keeps its working folder and prints the path. Every decision is inspectable and every intermediate is editable, so a bad cut is a one-number fix and a re-render, never a re-transcribe. See `SKILL.md` for the fix-up steps and tuning knobs.

## What's in here

- `SKILL.md` : instructions Claude Code reads to run the skill.
- `scripts/edit_short.sh` : the driver that runs the whole pipeline.
- `scripts/eleven_stt.py` : ElevenLabs Scribe transcription.
- `scripts/parakeet_stt.py` : the free, offline Parakeet fallback transcriber.
- `scripts/extract_narration.py` : pulls the spoken narration out of your script.
- `scripts/take_edit.py` : the take-selection brain.
- `scripts/overlap_edit.py` : the L-cut overlap render.
- `scripts/diag.py` : a diagnostic tool for fix-ups.

## Community

Built by [Robby J (Code With Robby)](https://www.youtube.com/@Code-With-Robby). Questions, results, and requests welcome in the free AI Academy community: https://www.skool.com/ai-academy-with-robby-6849/about

Show me what you cut with it.

## License

MIT. Use it, change it, ship with it.
