import sys, re

# Pull the spoken narration out of a script file.
# If the script has ## Hook / ## Context / ## The Meat / ## CTA sections
# (the short-form script.md format), only those sections are used.
# Otherwise the whole file is treated as narration.
# Either way: drops [SLIDE], [VISUAL], headers, blockquotes, tables, cues.
src = open(sys.argv[1]).read().splitlines()

def clean(s):
    s = re.sub(r'^\*\*|\*\*$', '', s).strip()   # strip bold + quotes
    s = s.strip('"').strip()
    if not s or s.startswith("["):              # [SLIDE...] / [VISUAL...]
        return None
    return s

out, inbody = [], False
for line in src:
    s = line.strip()
    if s.startswith("## "):
        title = s[3:].lower()
        inbody = title.startswith(("hook", "context", "the meat", "cta"))
        continue
    if not inbody:
        continue
    if not s or s == "---" or s.startswith((">", "|")):
        continue
    s = clean(s)
    if s:
        out.append(s)

if not out:
    # No Hook/Context/Meat/CTA sections found: treat the whole file as
    # narration (any plain text or markdown script works).
    for line in src:
        s = line.strip()
        if not s or s == "---" or s.startswith(("#", ">", "|")):
            continue
        s = clean(s)
        if s:
            out.append(s)

text = " ".join(out)
text = re.sub(r'\[[^\]]*\]', '', text)   # strip any inline [SLIDE..]/[VISUAL..] cues
text = text.replace('**', '')            # strip stray bold markers
text = re.sub(r'\s+', ' ', text).strip()
print(text)
