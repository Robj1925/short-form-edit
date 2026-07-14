import json
from parakeet_mlx import from_pretrained

# Offline fallback transcriber. Produces eleven.json in the SAME shape the rest
# of the pipeline expects (a "words" list of {type, text, start, end}), so
# nothing downstream changes. Runs fully offline on Apple Silicon via MLX.
AUDIO = "audio48k.wav"
MODEL = "mlx-community/parakeet-tdt-0.6b-v2"

print("loading Parakeet (offline, MLX)...", flush=True)
model = from_pretrained(MODEL)
print("transcribing with Parakeet...", flush=True)
result = model.transcribe(AUDIO)

# parakeet-mlx returns SentencePiece subword tokens; a leading space marks the
# start of a new word. Group tokens back into words, carrying timestamps.
words, cur = [], None
for sent in result.sentences:
    for tok in sent.tokens:
        t = tok.text
        if cur is None or t.startswith(" "):
            if cur is not None:
                words.append(cur)
            cur = {"type": "word", "text": t.strip(),
                   "start": float(tok.start), "end": float(tok.end)}
        else:
            cur["text"] += t
            cur["end"] = float(tok.end)
if cur is not None:
    words.append(cur)
words = [w for w in words if w["text"]]

# The TDT model sometimes folds a trailing silence into a sentence-final word
# (e.g. a word "ending" 8s later). That hides the pause from the pause-based
# take chunker. Clamp any implausibly long word so the real gap reappears.
MAX_WORD = 1.5
for w in words:
    if w["end"] - w["start"] > MAX_WORD:
        w["end"] = round(w["start"] + MAX_WORD, 3)

out = {"words": words, "text": result.text, "_engine": "parakeet-mlx"}
json.dump(out, open("eleven.json", "w"), indent=1)
print(f"OK (Parakeet, offline). {len(words)} words.", flush=True)
