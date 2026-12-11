"""교재 용어 철자 교정: 숙제에 연결된 교재 이름을 보고 그 교재의 핵심 용어를 틀리게 쓴 것을 코드로 고친다.

모델은 같은 실수를 글마다 다르게 고친다 (2026-11-30 배치: "Novel Prize"를 고친 글, 6번 다 놔둔 글,
"Novle"을 "a Novel"로 바꾼 글, "novel prize"로 소문자로 만든 글). 11/28 배치 노벨상 교재 글 193편 중 45편(23%)에
Novel/Noble Prize가 140번 나왔다. 그 교재 글에서는 "novel"을 '새로운' 뜻으로 쓴 글이 없었다.

- 교재 이름에 용어가 있을 때만 적용한다 (다른 주제 글의 novel / noble은 건드리지 않는다)
- 철자가 틀린 단어만 바꾸고 없던 단어는 넣지 않는다 ("novel centered" -> "Nobel centered", Prize를 넣지 않음)
- 안전장치·재첨삭이 끝난 최종 첨삭본에 적용한다 (되돌려지지 않게). 아이 화면에는 다른 교정처럼 빨간 글씨로 보인다
"""
import re
from difflib import SequenceMatcher

from programs.essay.guard import COMMON_WORDS

# 노벨 (2026-11-30 사용자 결정: Prize가 없는 것도 고치고, Nobel 뒤의 price도 Prize로)
# 혼자 쓴 단어도 고치는 철자 (영어에 없는 말이라 노벨밖에 없다)
_NOBEL_ALONE = {"nobble", "novle", "nobal", "nobell", "nobil", "nobel"}
# "novel" "noble"은 원래 뜻("a noble goal", "peace and novel are left out" = 문학)으로도 써서 상 이름 자리에서만 고친다:
# 이 말 앞이거나 Prize 앞 ("Noble Prize", "novel centered", "noble-centered", "Noble laureate")
_NOBEL_REAL_WORDS = {"novel", "noble"}
_NOBEL_NEXT = {"centered", "centred", "centric", "focused", "laureate", "laureates", "winner", "winners", "award", "awards"}
_WORD = re.compile(r"[A-Za-z]+")
_PRICE = {"price": "Prize", "prices": "Prizes", "prise": "Prize", "prises": "Prizes"}


def _is_nobel(w: str) -> bool:
    lw = w.lower()
    return lw in _NOBEL_ALONE or lw in _NOBEL_REAL_WORDS or (lw.startswith("no") and 4 <= len(lw) <= 6
                                                   and SequenceMatcher(None, lw, "nobel").ratio() >= 0.75)


def _prize(w: str) -> str | None:
    """Nobel 뒤의 상(prize)을 틀리게 쓴 것: prize -> Prize, pirze / preize / przie -> Prize, price -> Prize"""
    lw = w.lower()
    if lw in _PRICE:
        return _PRICE[lw]
    if lw.startswith("prize"):  # "Prizeis"는 "Prize is"를 붙여 쓴 것이라 모델에 맡긴다
        return {"prize": "Prize", "prizes": "Prizes", "prized": "Prize"}.get(lw)
    plural = lw.endswith("s") and len(lw) > 5
    stem = lw[:-1] if plural else lw
    if stem.startswith("p") and "z" in stem and 4 <= len(stem) <= 7 \
            and SequenceMatcher(None, stem, "prize").ratio() >= 0.7:
        return "Prizes" if plural else "Prize"
    return None


def _fix_nobel(text: str) -> str:
    words = list(_WORD.finditer(text))
    edits = {}  # 단어 번호 -> 바꿀 말
    for k, m in enumerate(words):
        w = m.group(0)
        nxt = words[k + 1] if k + 1 < len(words) else None
        # 다음 단어와 공백·하이픈으로만 떨어져 있을 때만 짝으로 본다
        joined = nxt is not None and re.fullmatch(r"[ \-]+", text[m.end():nxt.start()]) is not None
        prize = _prize(nxt.group(0)) if joined else None
        if prize and (w == "Nobel" or _is_nobel(w)):
            # 상 이름 두 단어: "Novel pirze" -> "Nobel Prize", "nobel prize" -> "Nobel Prize"
            edits[k] = "Nobel"
            edits[k + 1] = prize
        elif w.lower() in _NOBEL_ALONE:
            edits[k] = "Nobel"  # "novel centered scientific culture" -> "Nobel centered ..."
        elif w.lower() in _NOBEL_REAL_WORDS and joined and nxt.group(0).lower() in _NOBEL_NEXT:
            edits[k] = "Nobel"
    out, pos = [], 0
    for k, m in enumerate(words):
        if k in edits and edits[k] != m.group(0):
            out += [text[pos:m.start()], edits[k]]
            pos = m.end()
    return "".join(out) + text[pos:]


# 교재 이름에 이 말이 있으면 그 교정을 쓴다. 새 교재 용어는 여기에 더한다
_RULES = [("nobel", _fix_nobel)]


def fix_terms(corrected: str, book: str | None) -> str:
    if not book:
        return corrected
    b = book.lower()
    for key, fix in _RULES:
        if key in b:
            corrected = fix(corrected)
    return corrected


# 에세이 양식 "The most/next important reason is that ..."의 reason 자리 (2026-12-11 배치 id 10697888):
# 모델이 "seaxon"을 "season"으로 고쳤고 아이가 쓴 "season"도 그대로 뒀다. 선생님 첨삭 58k에서 이 자리의 reason 오타
# (reson, reoson, reaso, teason, readon ...)는 모두 reason으로 고쳤고, season이 이 자리에 맞게 쓰인 글은 없었다.
# reason과 철자가 비슷한 말만 바꾼다: thing, point, lesson, motion처럼 아이가 고른 다른 말은 그대로 둔다
_REASON_SLOT = re.compile(r"\b((?:most|next|first|second|third|last|another|final|other)\s+important\s+)"
                          r"([A-Za-z]+)(?=\s+(?:is|was|are|were)\s+(?:that|because)\b)", re.I)


def _reason_like(w: str) -> str | None:
    lw = w.lower()
    plural = lw.endswith("s") and not lw.endswith("ss")
    stem = lw[:-1] if plural else lw
    if stem == "reason":
        return None
    # "seaxon"이 0.67이다. region(0.67)처럼 있는 단어는 아이가 고른 말일 수 있어 season만 바꾼다
    if stem == "season" or stem not in COMMON_WORDS and SequenceMatcher(None, stem, "reason").ratio() >= 0.6:
        word = "reasons" if plural else "reason"
        return word.capitalize() if w[:1].isupper() else word
    return None


def fix_reason_slot(corrected: str) -> str:
    """양식 문장의 reason 자리에 남은 오타·잘못 고친 말 ("The most important season is that" -> reason)"""
    def sub(m):
        return m.group(1) + (_reason_like(m.group(2)) or m.group(2))
    return _REASON_SLOT.sub(sub, corrected)
