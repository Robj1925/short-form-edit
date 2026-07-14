import json, sys

# Overlapping-cut (L-cut) render from an existing eleven_keep.json.
#
# For each transition: the next take's VIDEO starts D seconds before the
# previous take's audio finishes, and the two audios crossfade over D.
# The overlap lands in the silence padding around each take, so no speech
# is lost; total runtime shrinks by (N-1)*D.
D = float(sys.argv[1]) if len(sys.argv) > 1 else 0.25

ranges = json.load(open("eleven_keep.json"))
N = len(ranges)
short = min(e - s for s, e in ranges)
assert short > D + 0.2, f"overlap {D}s too big for shortest take {short:.2f}s"

parts = []
# video: trim every take (except the last) D early -> the next take's video
# appears while the previous take's audio tail is still playing
for i, (s, e) in enumerate(ranges):
    ve = e - D if i < N - 1 else e
    parts.append(f"[0:v]trim=start={s:.3f}:end={ve:.3f},setpts=PTS-STARTPTS[v{i}]")
vcat = "".join(f"[v{i}]" for i in range(N)) + f"concat=n={N}:v=1:a=0[outv]"

# audio: full takes, chained crossfades of length D
for i, (s, e) in enumerate(ranges):
    parts.append(f"[0:a]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS[a{i}]")
prev = "[a0]"
for i in range(1, N):
    out = f"[ax{i}]" if i < N - 1 else "[outa]"
    parts.append(f"{prev}[a{i}]acrossfade=d={D:.3f}:c1=tri:c2=tri{out}")
    prev = out

open("eleven_filter_overlap.txt", "w").write(";".join(parts) + ";" + vcat)
total = sum(e - s for s, e in ranges) - (N - 1) * D
print(f"{N} takes | overlap {D}s | output ~{total:.1f}s | filter written.")
