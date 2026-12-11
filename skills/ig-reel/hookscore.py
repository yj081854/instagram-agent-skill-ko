#!/usr/bin/env python3
"""
hookscore.py - score the first line of a Reel on the five things strong hooks
have in common, and rank a batch of them against each other.

What this is:  five local heuristics, computed on your machine from the text
alone. They measure properties that hooks which hold attention tend to share -
a length you can say in under three seconds, a concrete marker, something at stake,
the payload at the front rather than the back, and a viewer to aim it at.

What this is NOT:  a view predictor. It was tested against 74 real short-form
hooks, transcribed from the first three seconds of the top eight and bottom
eight performers on five channels. Separating a real hook from a deliberately
bad one it does well: AUC 0.83, and 9 of 10 written-to-be-bad hooks scored
below the real median. Separating a good creator's hits from that same
creator's misses it barely does at all: AUC 0.56, where 0.50 is a coin flip.

So use it for what it measured well. It catches greetings, preambles, hooks
with nothing concrete in them and hooks that take five seconds to say. It will
not tell you which of two decent hooks will travel, and nothing that reads text
can, because that is decided by your face, your edit, your audio and who
Instagram shows it to. Trust the retention graph over this script.

Each check returns 0 to 100. Higher is better.

Korean hooks get the same five checks with Korean word lists: length is timed
by syllable (about 5.5 Hangul syllables a second, so a Korean syllable counts
as half an English word), and stakes, openers and who the line is aimed at are
read from Korean endings and particles. Any line with Hangul in it is scored
the Korean way; English lines are scored exactly as before. The Korean lists
are hand-written, not fitted on Korean data, so the AUC figures above are for
English only. Treat a Korean score as a checklist, not a measurement.

Usage
  python3 hookscore.py hooks.txt              # one hook per line, ranked
  python3 hookscore.py --hook "I lost $18,000 on one missing contract."
  pbpaste | python3 hookscore.py -
  python3 hookscore.py hooks.txt --json
  python3 hookscore.py --hook "월급 300만원으로 1년에 천만원 모은 방법"
"""

import argparse
import json
import re
import statistics
import sys

WORD_RE = re.compile(r"[A-Za-z0-9$%'’-]+")
NUMBER_RE = re.compile(
    r"\$\s?\d[\d,]*(?:\.\d+)?"                       # money, whole
    r"|\b\d[\d,]*(?:\.\d+)?\s?"                      # a figure, with or
    r"(?:%|k\b|x\b|hrs?\b|hours?\b|mins?\b|minutes?\b"  # without a unit
    r"|days?\b|weeks?\b|months?\b|years?\b)?",
    re.IGNORECASE)
PROPER_RE = re.compile(r"(?<!^)\b[A-Z][a-z]{2,}\b")
HASHTAG_RE = re.compile(r"(?:^|\s)#\w+")
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF☀-➿]")

# Spoken hooks say their numbers out loud. "Zero dollars" and "twenty grand"
# are as concrete as "$0" and "$20,000", and counting only digits missed them.
# "one" and "first" are deliberately absent: they are filler far more often
# than they are a quantity.
SPOKEN_NUMBERS = {
    "zero", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "fifteen", "twenty", "thirty", "forty", "fifty",
    "sixty", "seventy", "eighty", "ninety", "hundred", "thousand", "million",
    "billion", "dozen", "half", "twice", "triple",
}
MONEY_WORDS = {
    "dollars", "dollar", "bucks", "grand", "percent", "cents",
    "millionaire", "billionaire", "revenue", "profit", "salary", "rent",
}

# Words that put something on the line. A hook with none of these is a
# statement; a hook with one is a reason to keep watching.
STAKES = {
    "stop", "never", "wrong", "mistake", "mistakes", "lost", "lose", "losing",
    "cost", "costs", "broke", "broken", "failed", "failure", "fail", "nobody",
    "no", "not", "don't", "dont", "doesn't", "didn't", "can't", "won't",
    "quit", "quitting", "fired", "deleted", "delete", "killed", "kills", "kill",
    "replaced", "replaces", "cut", "beat", "free", "paid", "charged", "hired",
    "saved", "first",
    "banned", "illegal", "worst", "hate", "hated", "wasted", "waste", "scam",
    "lie", "lied", "lying", "truth", "secret", "hidden", "stole", "stolen",
    "before", "until", "instead", "but", "except", "unless", "problem",
    "risk", "danger", "warning", "regret", "wish", "should", "shouldn't",
    "still", "already", "only", "without", "versus", "vs", "actually",
}

# Openers that spend the first second saying nothing.
WEAK_OPENERS = [
    "so", "ok", "okay", "hey", "hi", "hello", "guys", "yo", "alright",
    "welcome", "today", "basically", "honestly", "look", "listen", "um",
    "just", "let", "lets", "let's", "i wanted", "i want", "one of",
    "have you", "did you", "do you", "are you", "in this", "in today",
    "the thing", "a lot", "there is", "there are", "this is", "it is",
    "as a", "when it", "if you've", "you know",
]

# Imperatives that earn the front position.
IMPERATIVES = {
    "stop", "steal", "copy", "delete", "try", "watch", "read", "save",
    "use", "build", "make", "write", "send", "take", "start", "quit",
    "never", "always", "don't", "dont", "do", "put", "run", "check",
}

DEALBREAKERS = [
    (re.compile(r"(?i)^\s*(?:stop scrolling|don'?t scroll)"),
     "Opens with \"stop scrolling\". Asking for attention proves you have not earned it."),
    (re.compile(r"(?i)\b(?:in (?:this|today'?s) (?:video|reel)|i'?m going to show you|i'?ll show you how)\b"),
     "Video preamble. Delete it and open on the payoff."),
    (re.compile(r"(?i)^\s*(?:hey |hi |what'?s up |welcome )"),
     "Greeting. Nobody came to the feed to be greeted."),
    (HASHTAG_RE,
     "Hashtag in the hook. Hashtags belong at the bottom of the caption, if anywhere."),
    (EMOJI_RE,
     "Emoji in the hook. On-screen text at hook size has room for words or for an emoji, not both."),
    (re.compile(r"^\s*(?:스크롤\s?(?:멈춰|멈추)|넘기지\s?마)"),
     "Opens with \"스크롤 멈춰\". Asking for attention proves you have not earned it."),
    (re.compile(r"(?:이번|오늘|이)\s?영상(?:에서|은|에선)|알려\s?드릴게|보여\s?드릴게|소개해\s?드릴게"),
     "Video preamble (\"이번 영상에서\", \"보여드릴게요\"). Delete it and open on the payoff."),
    (re.compile(r"^\s*(?:안녕|여러분\s?안녕|반가워|반갑습니다)"),
     "Greeting (\"안녕하세요\"). Nobody came to the feed to be greeted."),
]


# --- Korean ---------------------------------------------------------------
HANGUL_RE = re.compile(r"[가-힣]")
KO_SYLLABLES_PER_WORD = 2.0   # 330 syllables a minute against 165 words a minute

# Money and quantity words. Digits ("3만원", "30일") are caught by NUMBER_RE.
KO_CONCRETE_RE = re.compile(
    r"[일이삼사오육칠팔구십백천]\s?(?:억|만\s?원|천\s?원)"
    r"|퍼센트|연봉|월급|매출|순수익|수익|월세|대출|적자|흑자|절반"
    r"|(?:두|세|네|열)\s?배|하루|일주일|한\s?달|일\s?년"
    r"|(?:한|두|세|네|다섯|열)\s?(?:명|개월|시간|번)")

# Tension, cost, negation. Korean puts negation and loss in endings and stems,
# so these are matched inside words, not as whole words.
KO_STAKES = [
    "그만", "멈춰", "절대", "실수", "망했", "망하", "망한", "잃", "손해", "날렸", "날린",
    "날려", "실패", "아무도", "아무것도", "안 ", "안돼", "안 돼", "못 ", "못해", "않",
    "없", "말고", "마세요", "마라", "지 마", "지마", "속았", "사기", "비밀", "진실",
    "숨겨", "몰래", "후회", "최악", "금지", "불법", "위험", "경고", "문제", "대신",
    "하지만", "근데", "그런데", "오히려", "아직도", "이미", "공짜", "무료", "해고",
    "퇴사", "잘렸", "삭제", "지웠", "처음", "전에", "낭비", "버렸", "틀렸", "틀린",
    "착각", "모르", "몰랐", "제발", "왜 ", "까지",
]

KO_WEAK_OPENERS = [
    "안녕", "여러분", "오늘은", "오늘 ", "자 ", "자,", "음", "어 ", "그래서", "일단",
    "사실", "솔직히", "저는", "제가", "이번 영상", "이번엔", "이 영상", "혹시", "다들",
    "많은 분들", "요즘", "그냥", "아 ",
]

KO_YOU = ("너는", "너도", "너의", "너가", "너한테", "너만", "니가", "네가", "당신",
          "여러분", "님들", "자기", "니 ", "네 ")
KO_YOU_EXACT = {"너", "니", "너희", "님"}
KO_IMPERATIVE_ENDINGS = ("세요", "마세요", "해라", "하라", "해봐", "봐요", "마라",
                         "하지마", "말자", "하자", "해", "봐", "줘", "가져가", "저장")
KO_FIRST_PERSON = ("나는", "내가", "나도", "저는", "제가", "저도", "우리", "나한테", "저한테")
KO_FIRST_EXACT = {"나", "내", "저", "제"}


def is_korean(text):
    return len(HANGUL_RE.findall(text)) >= 2


def ko_syllables(text):
    return len(HANGUL_RE.findall(text))


def clamp(n):
    return max(0.0, min(100.0, n))


def words(text):
    # "$18,000" is one word when it is spoken, so it is one word here too.
    return WORD_RE.findall(re.sub(r"(?<=\d),(?=\d)", "", text))


def check_length(text):
    """A hook has to land before the thumb moves. Roughly two seconds."""
    if is_korean(text):
        return check_length_ko(text)
    w = words(text)
    n = len(w)
    secs = n / 2.75                      # ~165 words per minute, spoken
    chars = len(text.strip())
    if 5 <= n <= 12:
        score = 100.0
    elif n < 5:
        score = clamp(100 - (5 - n) * 20)
    else:
        score = clamp(100 - (n - 12) * 11)
    if chars > 60:                       # two lines of big on-screen text
        score -= 12
    return clamp(score), f"{n} words, {chars} chars, ~{secs:.1f}s spoken (want 5-12 words)"


def check_length_ko(text):
    """Same two-second budget, counted in syllables. 10-24 syllables is the
    spoken length of 5-12 English words."""
    syl = ko_syllables(text)
    other = len([t for t in words(text) if not HANGUL_RE.search(t)])
    n = syl / KO_SYLLABLES_PER_WORD + other       # in English-word time
    secs = n / 2.75
    chars = len(text.strip())
    if 5 <= n <= 12:
        score = 100.0
    elif n < 5:
        score = clamp(100 - (5 - n) * 20)
    else:
        score = clamp(100 - (n - 12) * 11)
    if chars > 40:                       # two lines of big Korean on-screen text
        score -= 12
    return clamp(score), (f"{syl} Korean syllables, {chars} chars, ~{secs:.1f}s spoken "
                          "(want 10-24 syllables)")


def ko_hits(text, table):
    """Korean markers found anywhere in the line, padded so a trailing space
    entry ("안 ", "못 ") also matches at the end."""
    padded = f" {text.strip()} "
    return sorted({m.strip() for m in table if m in padded})


def check_specificity(text):
    """One concrete thing beats three abstract ones."""
    nums = [n.strip() for n in NUMBER_RE.findall(text) if n.strip()]
    propers = set(PROPER_RE.findall(text))
    low = [w.lower().strip("'’") for w in words(text)]
    spoken = [w for w in low if w in SPOKEN_NUMBERS or w in MONEY_WORDS]
    if is_korean(text):
        spoken += [m.replace(" ", "") for m in KO_CONCRETE_RE.findall(text)]
    hits = len(nums) + len(propers) + len(spoken)
    score = 15.0 if hits == 0 else clamp(45 + hits * 30)
    found = ", ".join(nums[:2] + sorted(propers)[:2] + spoken[:2])
    return score, (f"{hits} concrete marker(s)" + (f": {found}" if found else
                   " - no number, no name, nothing checkable"))


def check_stakes(text):
    """Tension, cost, negation. Something the viewer might lose."""
    w = [x.lower().strip("'’") for x in words(text)]
    hits = [x for x in w if x in STAKES]
    markers = sorted(set(hits))
    if is_korean(text):
        markers = sorted(set(markers) | set(ko_hits(text, KO_STAKES)))
    if re.search(r"\$\s?\d", text):
        markers.append("a price")
    n = len(markers)
    score = {0: 20.0, 1: 70.0}.get(n, 100.0)
    detail = f"{n} tension marker(s)" + (f": {', '.join(markers[:4])}" if markers else
                                         " - nothing is at stake in this line")
    return clamp(score), detail


def check_frontload_ko(text):
    """Same idea, counted in Korean words (space-separated chunks)."""
    chunks = text.split()
    if not chunks:
        return 0.0, "empty"
    start = text.lstrip()
    hit_opener = next((o.strip(" ,") for o in KO_WEAK_OPENERS if start.startswith(o)), None)
    penalty = 30 if hit_opener else 0
    payload = None
    for i, chunk in enumerate(chunks):
        low = chunk.lower().strip("'’.,!?")
        if (ko_hits(chunk, KO_STAKES) or KO_CONCRETE_RE.search(chunk)
                or NUMBER_RE.match(chunk) or low in STAKES or low in SPOKEN_NUMBERS
                or low in MONEY_WORDS or (i and PROPER_RE.match(chunk))):
            payload = i
            break
    if payload is None:
        base, where = 30.0, "no payload word anywhere in the line"
    elif payload <= 3:
        base, where = 100.0, f"payload at word {payload + 1}"
    elif payload <= 6:
        base, where = 70.0, f"payload at word {payload + 1}, could move forward"
    else:
        base, where = 40.0, f"payload at word {payload + 1}, too late"
    detail = where + (f"; weak opener \"{hit_opener}\"" if hit_opener else "")
    return clamp(base - penalty), detail


def check_frontload(text):
    """The interesting word cannot be in position nine."""
    if is_korean(text):
        return check_frontload_ko(text)
    w = words(text)
    if not w:
        return 0.0, "empty"
    low = [x.lower().strip("'’") for x in w]
    opener = " ".join(low[:2])
    penalty = 0
    hit_opener = None
    for weak in WEAK_OPENERS:
        if opener.startswith(weak) or low[0] == weak:
            penalty, hit_opener = 30, weak
            break
    payload = None
    for i, token in enumerate(low):
        if (token in STAKES or token in SPOKEN_NUMBERS or token in MONEY_WORDS
                or NUMBER_RE.match(w[i]) or (i and PROPER_RE.match(w[i]))):
            payload = i
            break
    if payload is None:
        base = 30.0
        where = "no payload word anywhere in the line"
    elif payload <= 3:
        base = 100.0
        where = f"payload at word {payload + 1}"
    elif payload <= 6:
        base = 70.0
        where = f"payload at word {payload + 1}, could move forward"
    else:
        base = 40.0
        where = f"payload at word {payload + 1}, too late"
    detail = where + (f"; weak opener \"{hit_opener}\"" if hit_opener else "")
    return clamp(base - penalty), detail


def check_address_ko(text):
    chunks = [c.strip("'’.,!?~") for c in text.split()]
    padded = f" {text.strip()} "
    if any(c in KO_YOU_EXACT for c in chunks) or any(f" {y}" in padded for y in KO_YOU):
        return 100.0, "speaks to the viewer"
    imp = next((c for c in chunks if c.endswith(KO_IMPERATIVE_ENDINGS)), None)
    if imp:
        return 90.0, f"imperative (\"{imp}\")"
    if any(c in KO_FIRST_EXACT for c in chunks) or any(f" {f}" in padded for f in KO_FIRST_PERSON):
        return 70.0, "first person, no viewer named"
    if re.search(r"\b(you|your|i|my|me|we|our)\b", text.lower()):
        return 70.0, "English pronoun only"
    # Korean drops "I": "배달앱 지웠더니 ... 남았어요" is a first-person story.
    if re.search(r"[았었했였]", text):
        return 70.0, "first person implied (past-tense story, no viewer named)"
    return 35.0, "third person, nobody in the room"


def check_address(text):
    """Aimed at one viewer, or floating in the air."""
    if is_korean(text):
        return check_address_ko(text)
    low = text.lower()
    w = [x.lower().strip("'’") for x in words(text)]
    if re.search(r"\b(you|your|you're|youre|yourself)\b", low):
        return 100.0, "speaks to the viewer"
    if w and w[0] in IMPERATIVES:
        return 90.0, f"imperative opener (\"{w[0]}\")"
    if re.search(r"\b(i|my|me|we|our)\b", low):
        return 70.0, "first person, no viewer named"
    return 35.0, "third person, nobody in the room"


CHECKS = ["LENGTH", "SPECIFICITY", "STAKES", "FRONTLOAD", "ADDRESS"]


def run(text):
    results = {
        "LENGTH": check_length(text),
        "SPECIFICITY": check_specificity(text),
        "STAKES": check_stakes(text),
        "FRONTLOAD": check_frontload(text),
        "ADDRESS": check_address(text),
    }
    flags = [msg for pattern, msg in DEALBREAKERS if pattern.search(text)]
    scores = [results[c][0] for c in CHECKS]
    # The weakest property caps the hook, same logic as detect.py: one bad
    # property is enough for the thumb to keep moving.
    overall = statistics.mean(scores) * 0.6 + min(scores) * 0.4 - len(flags) * 15
    overall = clamp(overall)
    verdict = "STRONG" if overall >= 70 and min(scores) >= 55 and not flags else (
        "OK" if overall >= 50 else "WEAK")
    return results, overall, verdict, flags


def bar(score, width=24):
    filled = round(score / 100 * width)
    return "#" * filled + "." * (width - filled)


def render_one(text, results, overall, verdict, flags, out=sys.stdout):
    print("\nHOOK SCORE", file=out)
    print("=" * 62, file=out)
    print(f"  \"{text.strip()}\"\n", file=out)
    for name in CHECKS:
        score, detail = results[name]
        print(f"  {name:<13} {bar(score)} {score:5.1f}", file=out)
        print(f"  {'':<13} {detail}", file=out)
    print("-" * 62, file=out)
    print(f"  {'HOOK SCORE':<13} {bar(overall)} {overall:5.1f}   {verdict}", file=out)
    for f in flags:
        print(f"\n  DEALBREAKER  {f}", file=out)
    if verdict != "STRONG":
        weakest = min(CHECKS, key=lambda c: results[c][0])
        print(f"\n  Weakest property: {weakest}. Fix that one and re-run.", file=out)
    print("", file=out)


def render_table(rows, out=sys.stdout):
    print("\nHOOK RANKING\n" + "=" * 78, file=out)
    for i, r in enumerate(rows, 1):
        mark = "->" if i == 1 else "  "
        hook = r["hook"] if len(r["hook"]) <= 62 else r["hook"][:59] + "..."
        print(f"{mark} {r['score']:5.1f} {r['verdict']:<7} {hook}", file=out)
        print(f"        weakest: {r['weakest']} ({r['checks'][r['weakest']]['score']:.0f})", file=out)
        for f in r["flags"]:
            print(f"        dealbreaker: {f}", file=out)
    print("\nShoot the top one. If the top one is under 50, none of these are the hook.\n",
          file=out)


def main():
    ap = argparse.ArgumentParser(description="Score a Reel hook on five properties.")
    ap.add_argument("input", nargs="?", default="-", help="file with one hook per line, or -")
    ap.add_argument("--hook", help="score a single hook given on the command line")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.hook:
        lines = [args.hook]
    else:
        raw = sys.stdin.read() if args.input == "-" else open(args.input, encoding="utf-8").read()
        lines = [l.strip() for l in raw.splitlines() if l.strip()]
    if not lines:
        print("nothing to score", file=sys.stderr)
        sys.exit(2)

    payload = []
    for line in lines:
        results, overall, verdict, flags = run(line)
        payload.append({
            "hook": line,
            "checks": {k: {"score": round(v[0], 1), "detail": v[1]} for k, v in results.items()},
            "weakest": min(CHECKS, key=lambda c: results[c][0]),
            "flags": flags,
            "score": round(overall, 1),
            "verdict": verdict,
        })

    if args.json:
        print(json.dumps(payload if len(payload) > 1 else payload[0], indent=2, ensure_ascii=False))
        return

    if len(payload) == 1:
        results, overall, verdict, flags = run(lines[0])
        render_one(lines[0], results, overall, verdict, flags)
    else:
        render_table(sorted(payload, key=lambda r: -r["score"]))

    sys.exit(0 if max(p["score"] for p in payload) >= 70 else 1)


if __name__ == "__main__":
    main()
