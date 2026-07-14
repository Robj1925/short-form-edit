import os, json, sys, requests

key = os.environ.get("ELEVENLABS_API_KEY")
if not key:
    print("ERROR: ELEVENLABS_API_KEY not in environment"); sys.exit(1)

AUDIO = "audio48k.wav"
url = "https://api.elevenlabs.io/v1/speech-to-text"

with open(AUDIO, "rb") as f:
    files = {"file": ("audio.wav", f, "audio/wav")}
    data = {
        "model_id": "scribe_v1",
        "timestamps_granularity": "word",
        "language_code": "eng",
        "diarize": "false",
        "tag_audio_events": "false",
    }
    print("uploading to ElevenLabs Scribe...", flush=True)
    r = requests.post(url, headers={"xi-api-key": key}, data=data, files=files, timeout=900)

if r.status_code != 200:
    print("HTTP", r.status_code, r.text[:500]); sys.exit(1)

res = r.json()
json.dump(res, open("eleven.json", "w"), indent=1)
words = [w for w in res.get("words", []) if w.get("type") == "word"]
print(f"OK. {len(words)} words, text length {len(res.get('text',''))} chars", flush=True)
