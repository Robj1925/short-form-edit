import json, re, sys, difflib

# Debug helper: dump every transcript chunk (take candidate) with its raw
# timestamps, global script match, and text. Run inside a pipeline workdir
# (needs narration.txt + eleven.json). Usage:
#   python diag.py narration.txt [script]   # "script" also prints the token map

NARR = open(sys.argv[1]).read()

def subtoks(s):
    s = s.lower().replace("’", "'")
    s = re.sub(r"[^a-z0-9'\s]", " ", s)
    return [w for w in s.split() if w]

S = subtoks(NARR)

d = json.load(open("eleven.json"))
Wd = [w for w in d["words"] if w.get("type") == "word"]
words = []
for w in Wd:
    toks = subtoks(w["text"])
    if toks:
        words.append({"toks": toks, "s": float(w["start"]), "e": float(w["end"]), "txt": w["text"]})

GAP_SPLIT = 0.55
chunks, cur = [], [words[0]]
for w in words[1:]:
    if w["s"] - cur[-1]["e"] > GAP_SPLIT:
        chunks.append(cur); cur = [w]
    else:
        cur.append(w)
chunks.append(cur)

print(f"script tokens: {len(S)}\n")
if len(sys.argv) > 2 and sys.argv[2] == "script":
    for i in range(0, len(S), 12):
        print(f"[{i:4d}] " + " ".join(S[i:i+12]))
    print()

for ci, ch in enumerate(chunks):
    toks = [t for w in ch for t in w["toks"]]
    sm = difflib.SequenceMatcher(None, S, toks, autojunk=False)
    blocks = [b for b in sm.get_matching_blocks() if b.size > 0]
    matched = sum(b.size for b in blocks)
    spos = [i for b in blocks for i in range(b.a, b.a + b.size)] or [-1]
    text = " ".join(w["txt"] for w in ch)
    print(f"#{ci:2d} @{ch[0]['s']:7.2f}-{ch[-1]['e']:7.2f} scr[{min(spos):4d}-{max(spos):4d}] m{matched:3d}/{len(toks):3d} | {text}")
