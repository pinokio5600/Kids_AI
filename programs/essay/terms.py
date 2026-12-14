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

from programs.essay.guard import COMMON_WORDS, _close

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


# 비어 있는 이름 칸 (2026-12-14 배치 id 10725514): 아이가 "my name is  and i am in navy3M"처럼 이름을 빼먹었는데
# 모델이 "And"를 이름처럼 넣었다 ("my name is And and I am"). 원문에 "and"가 있어 안전장치(지어낸 고유명사)도 통과했다.
# 아이 이름은 글에 없어 채울 수 없으므로 그 자리에 [your name]을 넣어 이름이 빠졌다고 알려 준다 (2026-12-14 사용자 결정:
# 과제 양식 표시가 아니라 빠진 말을 알려 주는 첨삭). 모델이 그 자리에 넣은 말은 지우고, 아무것도 안 넣었으면 새로 넣는다.
# 원문에서 "my name is" 바로 뒤가 and일 때만 본다 (58k 원문에 1편). "I am" / "I'm"은 "I am, proud to oppose",
# "just as I am" 같은 아이 문장이 많아서 보지 않는다. 밑줄 양식 칸에 쓴 이름("my name is ___Jade___")은 해당하지 않는다.
NAME_PLACEHOLDER = "[your name]"
_NAME_IS = re.compile(r"\bmy\s+name\s+is\b", re.I)
_EMPTY_AFTER = re.compile(r"\s+and\b", re.I)
# 첨삭본에서 "my name is" 뒤 ~ 소문자 and 앞 (모델이 넣은 말: "And", ",", 이름 같은 말). 대문자 And는 모델이 넣은 말일 수 있어
# 소문자 and까지 본다. 문장이 끝나거나 줄이 바뀌면(모델이 문장을 다시 쓴 것) 건드리지 않는다
_SLOT_FILL = re.compile(r"[ \t]*([^\n.!?]{0,30}?)[ \t]*(?=\band\b)")


def fix_name_slot(original: str, corrected: str) -> str:
    """원문에서 비어 있던 이름 칸("my name is  and")에 [your name]을 넣는다"""
    o = list(_NAME_IS.finditer(original))
    empty = [bool(_EMPTY_AFTER.match(original, m.end())) for m in o]
    if not any(empty):
        return corrected
    c = list(_NAME_IS.finditer(corrected))
    if len(c) != len(o):  # 모델이 이름 문장을 지우거나 합쳤으면 어느 칸인지 모른다
        return corrected
    for m, is_empty in reversed(list(zip(c, empty))):
        if not is_empty:
            continue
        f = _SLOT_FILL.match(corrected, m.end())
        if f:
            corrected = f"{corrected[:m.end()]} {NAME_PLACEHOLDER} {corrected[f.end():]}"
    return corrected


# 붙여 쓴 반 이름 (2026-12-14 사용자 결정): "Navy3m"은 반 이름이라 띄어 쓰지 않아도 된다. 모델이 "Navy 3M"으로 띄우거나
# 오타를 고치며 띄운 것("nevy3M" -> "Navy 3M", "PurpleG2M" -> "Purple G2M")을 다시 붙인다. 대소문자·철자 교정은 그대로 둔다
# (blue 4m -> Blue 4M은 괜찮다, 2026-12-08). 원문에 붙여 쓴 "글자+숫자+M/T"가 있고 첨삭본 말이 그 철자와 비슷할 때만.
# 아이가 원래 띄어 쓴 반 이름("Navy 2M")은 건드리지 않는다
_GLUED_CLASS = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]+)(\d)([mMtT])(?![A-Za-z0-9])")
_SPLIT_CLASS = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]+(?: [A-Za-z])?) ([A-Za-z]?)(\d)([mMtT])(?![A-Za-z0-9])")


def fix_class_spacing(original: str, corrected: str) -> str:
    """원문에서 붙여 쓴 반 이름을 첨삭본에서 띄웠으면 다시 붙인다 ("nevy3M" -> "Navy 3M" -> "Navy3M")"""
    glued = [(m[1].lower(), m[2], m[3].lower()) for m in _GLUED_CLASS.finditer(original)]
    if not glued:
        return corrected
    o_low = original.lower()

    def sub(m):
        letters = (m[1] + m[2]).replace(" ", "")
        if m[0].lower() in o_low:  # 아이가 띄어 쓴 것
            return m[0]
        for word, digit, suffix in glued:
            if digit == m[3] and suffix == m[4].lower() and (letters.lower() == word or _close(letters, word)):
                return letters + m[3] + m[4]
        return m[0]
    return _SPLIT_CLASS.sub(sub, corrected)
