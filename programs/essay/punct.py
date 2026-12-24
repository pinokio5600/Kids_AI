"""최종 첨삭본의 문장부호·대소문자 실수를 규칙으로 고친다 (모델 호출 없음, 2026-12-02 배치 검토).

안전장치(guard.py)·재첨삭·마무리 규칙(terms.py)이 끝난 첨삭본에 마지막으로 적용한다.
모델이 문장을 합치거나 고치면서 만든 실수, 안전장치가 문장을 되돌리면서 남은 실수를 고친다.
  - 따옴표 종류: 모델이 고친 자리에서 따옴표 종류만 바뀜 -> 원문 따옴표로 ("process." -> progress,' 를 progress,")
  - 겹친 따옴표: 원문에 없던 "" '' -> 하나로 ("progress.".  -> progress."")
  - 쉼표 뒤 대문자 접속어: ", But" ", So" ", Then" -> 소문자 (모델이 마침표를 쉼표로 바꾸고 대문자를 남김)
  - 원문 마침표를 쉼표로 바꾼 자리 뒤 대문자: "first one. This" -> "first one, this" (2026-12-23 배치),
    "For example. scientists" -> "For example, Scientists"(재첨삭 대문자)도 소문자로. 이름·약어·I는 그대로
  - 문장 끝 없이 이어진 자리의 대문자 접속어: "can cheet So I think" -> "so" (원문에 소문자로 쓴 것만, 2026-12-24)
  - 줄 맨 앞 마침표: "talents\n.For example" -> "talents.\nFor example" (2026-12-24)
  - 마침표 뒤 소문자: ". we might" -> ". We might", 줄을 바꾼 뒤도 (약어 e.g. / Mr. / a.m. 뒤, I를 l로 친 "l think"는 그대로)
  - 혼자 쓴 소문자 i -> I
  - 줄 끝에 넣은 관사: "people. The\nX-ray" -> "people.\nThe X-ray" (모델이 다음 줄 첫 말 앞에 넣을 것을 앞 줄 끝에 붙임)
  - 문장부호 앞 공백: "X-ray , invented" -> "X-ray, invented"
"""
import re

from programs.essay.align import opcodes
from programs.essay.guard import COMMON_WORDS, _quote_tokens, _tokens

_CONNECTIVES = {"But", "So", "Then", "And", "Because", "However", "Therefore", "Or", "Also", "Although", "Though"}
_ABBREV = {"e.g", "i.e", "etc", "vs", "mr", "mrs", "ms", "dr", "st", "jr", "sr", "inc", "co", "a.m", "p.m", "no", "fig",
           "approx"}
# 혼자 쓴 소문자 i 뒤에 오면 I로 고친다 ("happen i any generation"의 i는 in의 오타라 그대로)
_I_NEXT = set("""am was think thought believe believed have had will would can could should must want wanted like liked
love agree agreed disagree do did feel felt know knew hope get got saw see go went learned need needed also really
just still never always usually said say play played enjoy enjoyed heard read watched became decided found made make
mean guess prefer strongly personally first realized remember understand chose choose""".split())
_LINE_END_WORDS = "The|A|An|This|That|These|Those|It|And|But|So"


_DOUBLE = set('"“”')


def _kind(q: str) -> str:
    return "double" if q in _DOUBLE else "single"


def _quote_kind(original: str, corrected: str) -> str:
    """모델이 고친 따옴표가 같은 줄의 짝과 종류(큰/작은따옴표)가 안 맞으면 원문 따옴표로.
    ("process." -> progress,'  처럼 짝이 어긋난 것만. 아이의 '...'를 "..."로 둘 다 바꾼 것은 그대로)"""
    o, c = _tokens(original), _tokens(corrected)
    oqs, cq = set(_quote_tokens(o, original)), _quote_tokens(c, corrected)
    cqs = set(cq)

    def raw(toks, text, k):  # 토큰은 ’ 를 ' 로 바꿔 두었으니 실제 글자는 글에서 꺼낸다
        return text[toks[k][1]:toks[k][1] + len(toks[k][0])]

    def partner(b):  # 같은 줄에서 가장 가까운 다른 따옴표
        line_of = lambda k: corrected.count("\n", 0, c[k][1])
        near = [k for k in cq if k != b and line_of(k) == line_of(b)]
        return min(near, key=lambda k: abs(k - b)) if near else None

    edits = {}  # 첨삭 글자 위치 -> (원래 길이, 바꿀 따옴표)
    for op, i1, i2, j1, j2 in opcodes([t.lower() for t, _ in o], [t.lower() for t, _ in c]):
        if op != "replace":
            continue
        old = [k for k in range(i1, i2) if k in oqs]
        new = [k for k in range(j1, j2) if k in cqs]
        if not old or len(old) != len(new):
            continue
        for a, b in zip(old, new):
            oa, cb = raw(o, original, a), raw(c, corrected, b)
            p = partner(b)
            if oa != cb and p is not None and _kind(raw(c, corrected, p)) != _kind(cb) and \
                    _kind(raw(c, corrected, p)) == _kind(oa):
                edits[c[b][1]] = (len(cb), oa)
    for pos in sorted(edits, reverse=True):
        n, q = edits[pos]
        corrected = corrected[:pos] + q + corrected[pos + n:]
    return corrected


def _doubled_quotes(original: str, corrected: str) -> str:
    for q in ('""', "''"):
        if q in corrected and q not in original:
            corrected = corrected.replace(q, q[0])
    return corrected


def _lower_connective_after_comma(corrected: str) -> str:
    return re.sub(r"(,[ \t]+)([A-Z][a-z]+)\b",
                  lambda m: m.group(1) + (m.group(2).lower() if m.group(2) in _CONNECTIVES else m.group(2)),
                  corrected)


def _lower_after_new_comma(original: str, corrected: str) -> str:
    """원문에서 마침표 바로 뒤에 있던 말이 첨삭에서 쉼표 바로 뒤에 대문자로 남았으면 소문자로.
    흔한 낱말만 (이름·나라 이름은 흔한 낱말 목록에 없다), I와 약어(AI, TV)는 그대로.
    우리 모델 첨삭 11,446편에서 바뀌는 문장 4개 중 3개는 맞고, 1개("Team Opposition")는 뒤 말 대문자 예외로 뺐다"""
    o, c = _tokens(original), _tokens(corrected)
    ow, cw = [t for t, _ in o], [t for t, _ in c]
    at = []
    for op, i1, i2, j1, j2 in opcodes([w.lower() for w in ow], [w.lower() for w in cw]):
        if op != "equal":
            continue
        for i, j in zip(range(i1, i2), range(j1, j2)):
            w = cw[j]
            if i > 0 and j > 0 and ow[i - 1] == "." and cw[j - 1] == "," and w[:1].isupper() and w != "I" and \
                    not (len(w) > 1 and w.isupper()) and w.lower() in COMMON_WORDS and \
                    not (j + 1 < len(cw) and cw[j + 1][:1].isupper() and cw[j + 1] != "I"):
                at.append(c[j][1])  # 뒤 말도 대문자면 이름·제목의 일부 ("Ladies and Gentlemen, Team Opposition")
    for p in at:
        corrected = corrected[:p] + corrected[p].lower() + corrected[p + 1:]
    return corrected


def _lower_connective_mid_sentence(original: str, corrected: str) -> str:
    """문장 끝 없이 소문자 낱말 바로 뒤에 대문자로 남은 접속어를 원문대로 소문자로 ("can cheet So I think", 2026-12-24 배치).
    모델이 문장을 나누며 올린 대문자는 안전장치가 그 문장을 되돌려도 남는다 (마침표는 사라지고 대문자만).
    원문에 소문자로 쓴 접속어만, 앞 말이 소문자로 시작하고 같은 줄에 공백만 사이에 있을 때만"""
    o, c = _tokens(original), _tokens(corrected)
    ow, cw = [t for t, _ in o], [t for t, _ in c]
    at = []
    for op, i1, i2, j1, j2 in opcodes([w.lower() for w in ow], [w.lower() for w in cw]):
        if op != "equal":
            continue
        for i, j in zip(range(i1, i2), range(j1, j2)):
            w, prev = cw[j], cw[j - 1] if j > 0 else ""
            gap = corrected[c[j - 1][1] + len(prev):c[j][1]] if j > 0 else ""
            if w in _CONNECTIVES and ow[i] == w.lower() and re.fullmatch(r"[a-z][a-z'-]*|\d+", prev) and \
                    re.fullmatch(r"[ \t]+", gap):
                at.append(c[j][1])
    for p in at:
        corrected = corrected[:p] + corrected[p].lower() + corrected[p + 1:]
    return corrected


def _line_start_period(corrected: str) -> str:
    """줄 맨 앞에 찍은 마침표를 앞 줄 끝으로 ("talents\\n.For example" -> "talents.\\nFor example",
    한 줄에 "."만 있으면 그 줄을 없앤다, 2026-12-24 배치). 앞 줄이 글자·숫자로 끝날 때만 (말줄임표 "..."는 그대로)"""
    return re.sub(r"(?<=[A-Za-z0-9])[ \t]*\n[ \t]*\.(?![.\d])[ \t]*\n?",
                  lambda m: "." + ("\n" if m.end() < len(corrected) else ""), corrected)


def _l_for_i(word: str) -> bool:
    """대문자 I를 소문자 l로 친 말 ("l think", "lt is", "l'm"): 첫 글자를 올리면 "L think"가 된다 (2026-12-24 검증).
    l 뒤에 모음·y·l이 아닌 글자가 오는 영어 낱말은 거의 없다"""
    return re.match(r"l(?![aeiouyl])", word) is not None


def _capitalize_after_period(corrected: str) -> str:
    out, pos = [], 0
    # 줄을 바꾼 뒤도 본다 ("each other.\nbecause they", 2026-12-24 배치). 빈 줄 너머는 보지 않는다
    for m in re.finditer(r"([.!?])([ \t]+|[ \t]*\n[ \t]*)([a-z][A-Za-z']*)", corrected):
        before = corrected[:m.start()]
        if before.endswith((".", "!", "?")):  # 말줄임표 "..." 뒤는 문장이 이어지는 경우가 많다
            continue
        prev = re.search(r"[\w.]*$", before).group(0)
        word = m.group(3)
        # e.g. / Mr. / a.m. / U.S. / 번호 목록 "1. novelty: ..." / iPhone / 뒤 말이 e.g.
        if not prev or prev.lower().rstrip(".") in _ABBREV or len(prev) == 1 and prev.isalpha() or "." in prev \
                or prev.isdigit() or any(ch.isupper() for ch in word[1:]) \
                or corrected[m.start(3):m.start(3) + 4].lower() in ("e.g.", "i.e.") or _l_for_i(word):
            continue
        out += [corrected[pos:m.start(3)], word[0].upper()]
        pos = m.start(3) + 1
    return "".join(out) + corrected[pos:]


def _lone_i(corrected: str) -> str:
    """혼자 쓴 소문자 i: 축약형(i'm)이거나 뒤에 동사 등이 오면 I ("i.e."와 목록 번호 "i."는 그대로)"""
    return re.sub(r"(?<![\w(.'’-])i(?:(['’](?:m|ve|ll|d)\b)|(?=[ \t]+([A-Za-z']+)))",
                  lambda m: ("I" + (m.group(1) or "")) if m.group(1) or (m.group(2) or "").lower() in _I_NEXT
                  else m.group(0), corrected)


def _line_end_word(original: str, corrected: str) -> str:
    """줄 끝에 넣은 관사·접속어를 다음 줄 맨 앞으로 (원문에 같은 모양이 없을 때만)"""
    def fix(m):
        if m.group(0) in original:
            return m.group(0)
        return f"{m.group(1)}{m.group(3)}{m.group(2)} {m.group(4)}"
    return re.sub(rf"([.!?]) ({_LINE_END_WORDS})(\n+)(\S)", fix, corrected)


def _space_before_punct(corrected: str) -> str:
    return re.sub(r"(?<=\w) +([,;!?]|\.(?!\.))(?=\s|$)", r"\1", corrected)


def fix_punct(original: str, corrected: str) -> str:
    corrected = _quote_kind(original, corrected)
    corrected = _doubled_quotes(original, corrected)
    corrected = _line_end_word(original, corrected)
    corrected = _lower_connective_after_comma(corrected)
    corrected = _lower_after_new_comma(original, corrected)
    corrected = _lower_connective_mid_sentence(original, corrected)
    corrected = _line_start_period(corrected)
    corrected = _capitalize_after_period(corrected)
    corrected = _lone_i(corrected)
    corrected = _space_before_punct(corrected)
    return corrected
