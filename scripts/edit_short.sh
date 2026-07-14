#!/bin/zsh
# edit_short.sh <input_video> <script.md> <output_video> [overlap]
#
# Full short-form edit pipeline:
#   audio extract -> ElevenLabs Scribe (cached) -> script-guided take selection
#   -> overlapping L-cut render (overlap 0 = plain hard cuts)
#
# The transcript is cached as elevenlabs-transcription.json next to the input
# and reused on later runs (validated against the audio duration).
#
# Requirements: ffmpeg, python3, and an ElevenLabs API key in the environment:
#   export ELEVENLABS_API_KEY="..."
set -e
SCRIPTS="${0:A:h}"
PY="$SCRIPTS/venv/bin/python"
IN="$1"; MD="$2"; OUT="$3"; OV="${4:-0.25}"

[ -n "$OUT" ] || { echo "usage: edit_short.sh <input_video> <script.md> <output_video> [overlap]"; exit 1 }
[ -f "$MD" ] || { echo "ERROR: script.md not found: $MD"; exit 1 }

# input / output existence guard (a missing external drive fails here, cleanly)
if [ ! -f "$IN" ]; then
  echo "ERROR: input video not found (is the drive mounted?):\n  $IN"; exit 1
fi
OUTDIR="$(dirname "$OUT")"
if [ ! -d "$OUTDIR" ]; then
  echo "ERROR: output folder does not exist (is the drive mounted?):\n  $OUTDIR"; exit 1
fi

# self-healing venv
if [ ! -x "$PY" ]; then
  echo "(bootstrapping venv...)"
  python3 -m venv "$SCRIPTS/venv"
  "$SCRIPTS/venv/bin/pip" install -q requests numpy
fi

WORK="$(mktemp -d "${TMPDIR:-/tmp}/shortedit.XXXXXX")"
echo "workdir: $WORK"
cd "$WORK"

"$PY" "$SCRIPTS/extract_narration.py" "$MD" > narration.txt
[ -s narration.txt ] || { echo "ERROR: no narration extracted from $MD"; exit 1 }

echo "[1/4] extracting audio..."
ffmpeg -y -i "$IN" -ac 1 -ar 48000 -vn audio48k.wav -loglevel error

INDIR="$(dirname "$IN")"
CACHE="$INDIR/elevenlabs-transcription.json"
reuse=0
if [ -f "$CACHE" ]; then
  # reuse only if the cached transcript actually matches this audio's length
  reuse=$("$PY" - "$CACHE" <<'EOF'
import json, sys, wave
try:
    d = json.load(open(sys.argv[1]))
    words = [w for w in d.get("words", []) if w.get("type") == "word"]
    last = float(words[-1]["end"]) if words else 0
    wf = wave.open("audio48k.wav", "rb")
    dur = wf.getnframes() / wf.getframerate(); wf.close()
    print(1 if words and abs(dur - last) < 20 else 0)
except Exception:
    print(0)
EOF
)
fi
if [ "$reuse" = "1" ]; then
  echo "[2/4] reusing cached transcript (no re-transcription)"
  cp "$CACHE" eleven.json
else
  # Transcribe with ElevenLabs Scribe when a key is set; the moment Scribe is
  # unavailable (free credits used up, API error) or no key is set, fall back
  # to Parakeet, which runs fully offline and free on Apple Silicon.
  got=0
  if [ -n "$ELEVENLABS_API_KEY" ]; then
    echo "[2/4] transcribing with ElevenLabs Scribe..."
    if "$PY" "$SCRIPTS/eleven_stt.py"; then
      got=1
    else
      echo "  Scribe unavailable (free credits used up or API error). Falling back to Parakeet."
    fi
  else
    echo "[2/4] no ElevenLabs key set. Using the offline Parakeet fallback (free)."
  fi
  if [ "$got" != "1" ]; then
    PKVENV="$SCRIPTS/parakeet-venv"
    if [ ! -x "$PKVENV/bin/python" ]; then
      echo "  (first-time Parakeet setup: installing parakeet-mlx, can take a few minutes; requires Apple Silicon)"
      python3 -m venv "$PKVENV"
      "$PKVENV/bin/pip" install -q parakeet-mlx || { echo "ERROR: could not install parakeet-mlx. The offline fallback needs Apple Silicon; otherwise set ELEVENLABS_API_KEY."; exit 1; }
    fi
    "$PKVENV/bin/python" "$SCRIPTS/parakeet_stt.py" || { echo "ERROR: Parakeet transcription failed."; exit 1; }
  fi
  cp eleven.json "$CACHE"
  "$PY" -c "import json; print(json.load(open('eleven.json'))['text'])" > "$INDIR/elevenlabs-transcription.txt"
  echo "transcript cached -> $CACHE"
fi

echo "[3/4] selecting takes against the script..."
"$PY" "$SCRIPTS/take_edit.py" narration.txt

FILTER=eleven_filter.txt
if [ "$OV" != "0" ]; then
  "$PY" "$SCRIPTS/overlap_edit.py" "$OV"
  FILTER=eleven_filter_overlap.txt
fi

echo "[4/4] rendering..."
ffmpeg -y -i "$IN" -filter_complex_script "$FILTER" \
  -map "[outv]" -map "[outa]" \
  -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p \
  -c:a pcm_s16le "$OUT" -loglevel error

echo "DONE -> $OUT"
ffprobe -v error -show_entries format=duration -of default=nw=1:nk=1 "$OUT" | xargs printf "duration: %.1fs\n"
echo "workdir kept for fix-ups: $WORK"
