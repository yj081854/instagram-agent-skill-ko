#!/usr/bin/env python3
"""
beats.py - turn a Reel script into a timed beat sheet before you record it.

Estimates how long each line takes to say, stacks them into timecodes, and
flags the four things that kill a Reel in the edit: a hook that runs past the
three-second mark, a beat long enough for the viewer to leave, a run of lines
with nothing concrete in them, and a total length that does not match what you
said you were making.

The timings are an estimate from word count at a words-per-minute rate. They
are close enough to plan an edit and not a substitute for recording it. Set
your own rate with --wpm once you have timed yourself reading a script out
loud: most people land between 150 and 200, and the default here is 165.

Korean is timed by syllable, not by word: every Hangul character is one spoken
syllable, so it is counted at a syllables-per-minute rate (--spm, default 330,
about 5.5 a second, a brisk on-camera pace). English words and figures in the
same line are still timed at --wpm. Mixed lines are the sum of the two.

Usage
  python3 beats.py script.txt
  python3 beats.py script.txt --target 30
  python3 beats.py script.txt --wpm 185 --target 45
  python3 beats.py 대본.txt --spm 300 --target 30     # Korean, slower speaker
  pbpaste | python3 beats.py -
  python3 beats.py script.txt --json
"""

import argparse
import json
import re
import sys

WORD_RE = re.compile(r"[A-Za-z0-9$%'’-]+")
HANGUL_RE = re.compile(r"[가-힣]")
HANGUL_WORD_RE = re.compile(r"[가-힣]+")
SENT_RE = re.compile(r"[^.!?。？！]+[.!?。？！]*")
CONCRETE_RE = re.compile(r"\$\s?\d|\b\d[\d,.]*\b|(?<!^)\b[A-Z][a-z]{2,}\b", re.MULTILINE)
# Korean has no capital letters to spot a name, so concrete Korean words are
# money and quantity words. Digits ("3만원", "30일") are already caught above.
KO_CONCRETE_RE = re.compile(
    r"[일이삼사오육칠팔구십백천]\s?(?:억|만\s?원|천\s?원)"
    r"|퍼센트|연봉|월급|매출|순수익|수익|월세|대출|적자|흑자|절반"
    r"|(?:두|세|네|열)\s?배|하루|일주일|한\s?달|일\s?년"
    r"|(?:한|두|세|네|다섯|열)\s?(?:명|개월|시간|번)")
STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "if", "of", "to", "in", "on", "for",
    "with", "that", "this", "it", "is", "are", "was", "were", "be", "been",
    "you", "your", "i", "my", "me", "we", "our", "they", "them", "he", "she",
    "so", "just", "not", "no", "do", "did", "does", "have", "has", "had",
    "will", "can", "at", "as", "by", "from", "out", "up", "off", "one", "all",
}

# Particles stuck to the end of a Korean word. "돈을" and "돈이" are the same
# word for the loop check, so these come off before comparing.
JOSA = sorted([
    "에서는", "에게서", "으로는", "이라고", "라고", "에서", "에게", "한테", "으로",
    "부터", "까지", "처럼", "보다", "이랑", "하고", "은", "는", "이", "가", "을",
    "를", "에", "의", "도", "만", "로", "와", "과", "랑", "요",
], key=len, reverse=True)
KO_STOPWORDS = {
    "그리고", "그래서", "근데", "그런데", "하지만", "진짜", "정말", "이거", "그거",
    "저거", "여러분", "우리", "제가", "저는", "내가", "나는", "오늘", "그냥", "이제",
    "지금", "있어", "있어요", "없어", "없어요", "해요", "했어요", "합니다", "입니다",
}

HOOK_WINDOW = 3.0        # seconds. Past this, the thumb has already decided.
MAX_BEAT = 4.0           # seconds on one idea with no change on screen.
ABSTRACT_RUN = 3         # beats in a row with nothing checkable in them.


def words(text):
    # "$18,000" is one word when it is spoken, so it is one word here too.
    return WORD_RE.findall(re.sub(r"(?<=\d),(?=\d)", "", text))


def syllables(text):
    """Hangul syllables in the text: one character is one spoken syllable."""
    return len(HANGUL_RE.findall(text))


def say_seconds(text, wps, sps):
    """English words at the word rate plus Korean syllables at the syllable rate."""
    return len(words(text)) / wps + syllables(text) / sps


def concrete(text):
    return len(CONCRETE_RE.findall(text)) + len(KO_CONCRETE_RE.findall(text))


def ko_stem(token):
    for j in JOSA:
        if token.endswith(j) and len(token) > len(j):
            return token[: -len(j)]
    return token


def loop_terms(text):
    terms = {w.lower() for w in words(text) if w.lower() not in STOPWORDS}
    for t in HANGUL_WORD_RE.findall(text):
        stem = ko_stem(t)
        if len(stem) >= 2 and stem not in KO_STOPWORDS and t not in KO_STOPWORDS:
            terms.add(stem)
    return terms


def pretty(token):
    """Put the thousands separator back for display."""
    return re.sub(r"(\d)(?=(\d{3})+$)", r"\1,", token)


def tc(seconds):
    m, s = divmod(seconds, 60)
    return f"{int(m)}:{s:04.1f}"


def split_beats(raw, wps, sps):
    """One line is one beat, unless a line is too long to be one."""
    beats = []
    for line in [l.strip() for l in raw.splitlines()]:
        if not line:
            continue
        if say_seconds(line, wps, sps) <= MAX_BEAT * 1.5:
            beats.append(line)
            continue
        # Long paragraph: break it at sentence ends so the timings mean
        # something, and let the report say it was split.
        parts = [p.strip() for p in SENT_RE.findall(line) if p.strip()]
        buf = ""
        for part in parts:
            candidate = (buf + " " + part).strip()
            if buf and say_seconds(candidate, wps, sps) > MAX_BEAT:
                beats.append(buf)
                buf = part
            else:
                buf = candidate
        if buf:
            beats.append(buf)
    return beats


def analyse(raw, wpm=165, target=None, spm=330):
    wps = wpm / 60.0
    sps = spm / 60.0
    beats = split_beats(raw, wps, sps)
    if not beats:
        return None

    rows, clock = [], 0.0
    for i, text in enumerate(beats):
        n = len(words(text))
        syl = syllables(text)
        dur = say_seconds(text, wps, sps)
        rows.append({
            "n": i + 1,
            "start": round(clock, 2),
            "dur": round(dur, 2),
            "words": n,
            "syllables": syl,
            "text": text,
            "concrete": concrete(text),
            "label": "",
            "flags": [],
        })
        clock += dur
    total = clock
    total_syl = sum(r["syllables"] for r in rows)
    total_words = sum(r["words"] for r in rows)
    # Mostly Korean: say lengths in syllables. Otherwise in words, as before.
    korean = total_syl / sps > total_words / wps

    def amount(seconds):
        return (f"{int(seconds * sps)} Korean syllables" if korean
                else f"{int(seconds * wps)} words")

    # Label the structural positions a Reel is actually built around.
    for r in rows:
        if r["n"] == 1 or r["start"] + r["dur"] <= HOOK_WINDOW:
            r["label"] = "HOOK"
    rows[-1]["label"] = "CTA" if rows[-1]["label"] != "HOOK" else "HOOK/CTA"
    half = total / 2
    for r in rows:
        if not r["label"] and r["start"] <= half < r["start"] + r["dur"]:
            r["label"] = "MID"

    notes = []
    if rows[0]["dur"] > HOOK_WINDOW:
        rows[0]["flags"].append(f"hook runs {rows[0]['dur']:.1f}s, past the {HOOK_WINDOW:.0f}s mark")
        notes.append(f"Beat 1 takes {rows[0]['dur']:.1f}s to say. Cut it to "
                     f"{amount(HOOK_WINDOW)} or fewer, or the hook lands after "
                     "the decision has been made.")
    if rows[0]["concrete"] == 0:
        notes.append("Beat 1 has no number and no name in it. Hooks without something "
                     "checkable are the ones that get scrolled.")

    for r in rows:
        if r["dur"] > MAX_BEAT:
            r["flags"].append(f"{r['dur']:.1f}s on one beat")
    long_beats = [r["n"] for r in rows if r["dur"] > MAX_BEAT]
    if long_beats:
        notes.append(f"Beat(s) {', '.join(map(str, long_beats))} run past {MAX_BEAT:.0f}s. "
                     "Either split the line or change what is on screen inside it. "
                     "A static frame is where people leave.")

    run, start = 0, None
    for r in rows:
        if r["concrete"] == 0:
            run += 1
            start = start if start is not None else r["n"]
            if run == ABSTRACT_RUN:
                notes.append(f"Beats {start}-{r['n']} have nothing concrete in them. "
                             "Put a number, a name or a price in one of them.")
        else:
            run, start = 0, None

    # Does the last line hand you back to the first one?
    first = loop_terms(rows[0]["text"])
    last = loop_terms(rows[-1]["text"])
    loop = sorted(pretty(w) for w in first & last)
    if loop:
        notes.append(f"Loops: the last beat repeats \"{', '.join(loop[:3])}\" from the hook. "
                     "Second watches are free reach.")
    else:
        notes.append("No loop. The last beat shares no word with the hook, so the video "
                     "ends flat. Echoing one word from beat 1 is the cheapest replay you get.")

    if target:
        delta = total - target
        if abs(delta) <= target * 0.1:
            notes.append(f"Length is on target ({total:.1f}s against {target}s).")
        elif delta > 0:
            notes.append(f"{delta:.1f}s over target. Cut about {amount(delta)}.")
        else:
            notes.append(f"{-delta:.1f}s under target. Either add {amount(-delta)} "
                         "or shoot it short. Short is usually right.")

    return {
        "wpm": wpm, "spm": spm, "target": target,
        "total_seconds": round(total, 2),
        "total_words": total_words,
        "total_syllables": total_syl,
        "beats": rows,
        "notes": notes,
    }


def render(a, out=sys.stdout):
    if a["total_syllables"]:
        size = f"{a['total_words']} words, {a['total_syllables']} Korean syllables"
        rate = f"{a['wpm']} wpm / {a['spm']} spm"
    else:
        size = f"{a['total_words']} words"
        rate = f"{a['wpm']} wpm"
    head = (f"BEAT SHEET  ·  {size}  ·  ~{a['total_seconds']:.1f}s "
            f"at {rate}" + (f"  ·  target {a['target']}s" if a["target"] else ""))
    print("\n" + head, file=out)
    print("=" * max(len(head), 72), file=out)
    for r in a["beats"]:
        label = f"{r['label']:<8}" if r["label"] else " " * 8
        print(f"  {tc(r['start'])}  {r['dur']:4.1f}s  {label}{r['text']}", file=out)
        for f in r["flags"]:
            print(f"  {'':>6}  {'':>5}  {'':<8}^ {f}", file=out)
    print("-" * max(len(head), 72), file=out)
    for n in a["notes"]:
        print(f"  - {n}", file=out)
    print("", file=out)


def main():
    ap = argparse.ArgumentParser(description="Time a Reel script into a beat sheet.")
    ap.add_argument("input", nargs="?", default="-", help="script file, or - for stdin")
    ap.add_argument("--wpm", type=float, default=165, help="speaking rate (default 165)")
    ap.add_argument("--spm", type=float, default=330,
                    help="Korean speaking rate in syllables per minute (default 330)")
    ap.add_argument("--target", type=float, help="target length in seconds")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    raw = sys.stdin.read() if args.input == "-" else open(args.input, encoding="utf-8").read()
    a = analyse(raw, wpm=args.wpm, target=args.target, spm=args.spm)
    if not a:
        print("empty script", file=sys.stderr)
        sys.exit(2)
    if args.json:
        print(json.dumps(a, indent=2, ensure_ascii=False))
    else:
        render(a)
    sys.exit(0)


if __name__ == "__main__":
    main()
