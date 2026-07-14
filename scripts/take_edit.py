import json, re, sys, wave, difflib
import numpy as np

# Take-based script-guided edit, v2.
#
#  1. split transcript into "takes" at real pauses (> GAP_SPLIT)
#  2. fuzzy-map mis-heard transcript tokens to script vocabulary
#  3. match each take against its best CONTIGUOUS script window
#     (global LCS scatters matches across the script and breaks retakes)
#  4. DP-select a monotonic chain of whole takes; per-take cost kills
#     false-start crumbs; ties go to the later (re-recorded) take
#  5. keep each selected take as one continuous span -> cuts only in pauses

NARR = open(sys.argv[1]).read()

def subtoks(s):
    s = s.lower().replace("’", "'")
    s = re.sub(r"[^a-z0-9'\s]", " ", s)
    return [w for w in s.split() if w]

S = subtoks(NARR)
svocab = set(S)

d = json.load(open("eleven.json"))
Wd = [w for w in d["words"] if w.get("type") == "word"]

words = []
for w in Wd:
    toks = subtoks(w["text"])
    if toks:
        words.append({"toks": toks, "s": float(w["start"]), "e": float(w["end"]), "txt": w["text"]})

# number-ish tokens: never fuzzy-map, and treat as content when trimming
NUMW = set("a and point oh zero one two three four five six seven eight nine ten "
           "eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen "
           "nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred "
           "thousand million billion trillion k dollars dollar cents cent percent".split())
def is_numtok(t):
    return t in NUMW or re.fullmatch(r"\d+[a-z]{0,2}", t) is not None

# ---- fuzzy vocab mapping: mis-heard token -> closest script token ----
fuzz = {}
tvocab = set(t for w in words for t in w["toks"])
for t in tvocab:
    if t in svocab or len(t) < 4 or is_numtok(t):
        continue
    bestr, bests = 0.0, None
    for s in svocab:
        if abs(len(s) - len(t)) > 3 or len(s) < 4 or is_numtok(s):
            continue
        r = difflib.SequenceMatcher(None, t, s).ratio()
        if r > bestr:
            bestr, bests = r, s
    if bests and bestr >= 0.75:
        fuzz[t] = bests
if fuzz:
    print("fuzzy map:", ", ".join(f"{k}->{v}" for k, v in sorted(fuzz.items())))
for w in words:
    w["toks"] = [fuzz.get(t, t) for t in w["toks"]]

# ---- 1. chunk at pauses ----
GAP_SPLIT = 0.55
chunks, cur = [], [words[0]]
for w in words[1:]:
    if w["s"] - cur[-1]["e"] > GAP_SPLIT:
        chunks.append(cur); cur = [w]
    else:
        cur.append(w)
chunks.append(cur)

# ---- 2. best contiguous script window per chunk ----
def flat(chunk):
    return [(t, wi) for wi, w in enumerate(chunk) for t in w["toks"]]

def best_window(toks):
    L = len(toks)
    best = None
    for p in range(0, len(S)):
        W = S[p:p + L + 3]
        if len(W) < 1:
            break
        sm = difflib.SequenceMatcher(None, W, toks, autojunk=False)
        blocks = [b for b in sm.get_matching_blocks() if b.size]
        # drop spurious single-token edge matches ("and", "the") far from the mass
        while len(blocks) > 1 and blocks[0].size == 1 and blocks[1].a - (blocks[0].a + 1) >= 3:
            blocks = blocks[1:]
        while len(blocks) > 1 and blocks[-1].size == 1 and blocks[-1].a - (blocks[-2].a + blocks[-2].size) >= 3:
            blocks = blocks[:-1]
        m = sum(b.size for b in blocks)
        if m == 0:
            continue
        spos = [p + b.a + k for b in blocks for k in range(b.size)]
        cpos = [b.b + k for b in blocks for k in range(b.size)]
        key = (m, -(max(spos) - min(spos)))
        if best is None or key > best[0]:
            best = (key, m, min(spos), max(spos), min(cpos), max(cpos))
    return best

cands = []
for ci, ch in enumerate(chunks):
    ft = flat(ch)
    toks = [t for t, _ in ft]
    bw = best_window(toks)
    if bw is None:
        continue
    _, m, s0, s1, c0, c1 = bw
    wfirst, wlast = ft[c0][1], ft[c1][1]
    # spelled-out numbers ("seven hundred and forty-four") are content the
    # script writes as digits -- extend through them, never trim them
    def numeric_word(w):
        return all(is_numtok(t) for t in w["toks"])
    while wfirst > 0 and numeric_word(ch[wfirst - 1]):
        wfirst -= 1
    while wlast < len(ch) - 1 and numeric_word(ch[wlast + 1]):
        wlast += 1
    # trim unmatched lead-in/tail only when it's a real false start (3+ words);
    # keep short natural ad-libs ("Just like ...") so cuts stay on pauses
    if wfirst < 3:
        wfirst = 0
    if len(ch) - 1 - wlast < 3:
        wlast = len(ch) - 1
    cands.append({
        "i": ci, "s0": s0, "s1": s1, "matched": m, "ntoks": len(toks),
        "t0": ch[wfirst]["s"], "t1": ch[wlast]["e"],
        "words": ch[wfirst:wlast + 1],
    })

# ---- 3. DP chain ----
TAKE_COST = 1.5
OVERLAP_TOL = 2
n = len(cands)
best = [None] * n  # (score, prev)
for i, c in enumerate(cands):
    sc, pv = c["matched"] - TAKE_COST, -1
    for j in range(i):
        p = cands[j]
        if c["s0"] >= p["s1"] - OVERLAP_TOL and c["s1"] > p["s1"]:
            dup = max(0, p["s1"] - c["s0"] + 1)
            v = best[j][0] + c["matched"] - TAKE_COST - dup
            if v >= sc:  # >= : later chains win ties
                sc, pv = v, j
    best[i] = (sc, pv)

end = max(range(n), key=lambda i: (best[i][0], cands[i]["t1"]))
chain, k = [], end
while k != -1:
    chain.append(cands[k]); k = best[k][1]
chain.reverse()

total = sum(c["matched"] for c in chain)
print(f"\nchunks: {len(chunks)} | selected takes: {len(chain)} | "
      f"script words matched: {total}/{len(S)}")
cov = set()
for c in chain:
    cov.update(range(c["s0"], c["s1"] + 1))
    print(f"  take@{c['t0']:7.2f}-{c['t1']:7.2f}s  script[{c['s0']:4d}-{c['s1']:4d}] "
          f"match {c['matched']}/{c['ntoks']}")
miss = sorted(set(range(len(S))) - cov)
if miss:
    runs, r0, pr = [], miss[0], miss[0]
    for m2 in miss[1:]:
        if m2 == pr + 1: pr = m2
        else: runs.append((r0, pr)); r0 = pr = m2
    runs.append((r0, pr))
    print("script words with NO take (never spoken cleanly):")
    for a, b in runs:
        print(f"  [{a}-{b}]: " + " ".join(S[a:b + 1]))

print("\n=== FINAL EDIT WILL SAY ===")
say = []
for c in chain:
    say += [w["txt"] for w in c["words"]]
print(" ".join(say))

# ---- 4. render ranges ----
LEAD, TAIL = 0.15, 0.22
ranges = sorted((max(0.0, c["t0"] - LEAD), c["t1"] + TAIL) for c in chain)
merged = []
for s, e in ranges:
    if merged and s <= merged[-1][1] + 0.25:
        merged[-1] = (merged[-1][0], max(merged[-1][1], e))
    else:
        merged.append((s, e))

wf = wave.open("audio48k.wav", "rb"); sr = wf.getframerate()
x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32); wf.close()
def snap(t):
    i = int(t * sr); lo, hi = max(1, i - 400), min(len(x) - 1, i + 400)
    seg = x[lo:hi]; zc = np.where(np.sign(seg[:-1]) != np.sign(seg[1:]))[0]
    if len(zc) == 0: return t
    return (zc[np.argmin(np.abs(zc + lo - i))] + lo) / sr
merged = [(snap(s), snap(e)) for s, e in merged]
merged = [(s, e) for s, e in merged if e > s]

dur = sum(e - s for s, e in merged)
print(f"\n{len(merged)} keep-ranges (cuts only at pauses) | output {dur:.1f}s")

json.dump(merged, open("eleven_keep.json", "w"))
parts, cats = [], []
for i, (s, e) in enumerate(merged):
    fd = min(0.012, (e - s) / 3)
    parts.append(f"[0:v]trim=start={s:.3f}:end={e:.3f},setpts=PTS-STARTPTS[v{i}]")
    parts.append(f"[0:a]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS,"
                 f"afade=t=in:st=0:d={fd:.3f},afade=t=out:st={e - s - fd:.3f}:d={fd:.3f}[a{i}]")
    cats.append(f"[v{i}][a{i}]")
open("eleven_filter.txt", "w").write(";".join(parts) + ";" + "".join(cats) +
    f"concat=n={len(merged)}:v=1:a=1[outv][outa]")
print("filter written.")
