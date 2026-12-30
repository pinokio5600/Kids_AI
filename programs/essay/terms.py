"""첨삭본 마무리 규칙: 안전장치·재첨삭이 끝난 첨삭본에서 양식 칸, 반 이름, 단락 제목, un- 부정어를 바로잡는다.

교재 용어 철자 교정(Novel Prize -> Nobel Prize, 2026-11-30)은 지웠다 (2026-12-21 사용자 결정: 하드코딩하지 않는다).
숙제 주제를 모델에 주면서(topic.py) 모델이 스스로 고친다.
"""
import re
from difflib import SequenceMatcher

from programs.essay.align import opcodes
from programs.essay.guard import COMMON_WORDS, _close, _is_neg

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
    corrected = _glue_letter_class(original, corrected)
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


def _glue_letter_class(original: str, corrected: str) -> str:
    """번호 없이 붙여 쓴 반 이름도 붙인 대로 ("navyT" -> "Navy T" -> "NavyT", 12-16 배치).
    원문에 그 글자들이 붙은 낱말로 있고 띄어 쓴 꼴은 없을 때만"""
    o_words = {w.lower() for w in re.findall(r"[A-Za-z]+", original)}
    o_low = original.lower()

    def sub(m):
        if m[0].lower() in o_low:
            return m[0]
        glued = (m[1] + m[2]).lower()
        # 원문에 붙은 꼴이 그대로 있으면 붙인다 ("purpleT"). 비슷한 철자로 찾을 때는 흔한 영어 단어를 뺀다
        # ("The T-express"를 원문 "that"과 비슷하다고 "TheT"로 붙였다)
        if glued in o_words or m[1].lower() not in COMMON_WORDS and any(
                len(w) == len(glued) and w[-1] == glued[-1] and _close(w[:-1], m[1].lower()) for w in o_words):
            return m[1] + m[2]
        return m[0]
    return _SPLIT_LETTER_CLASS.sub(sub, corrected)


_SPLIT_LETTER_CLASS = re.compile(r"(?<![A-Za-z0-9])([A-Z][a-z]{2,}) ([MT])(?![A-Za-z0-9\-])")


# ---- 반 번호 지어내기 막기 (2026-12-15) ----
# 아이가 번호 없이 쓴 반 이름에 모델이 번호를 지어 넣는다: "lm navym" -> "I am Navy 1M" (12-15 배치 재첨삭),
# "I'm in Navy." -> "Navy 1M", "in Navy m" -> "Navy 1M" (Gemma 시험 7번), "sammul t" -> "Sammul 3M".
# 원문의 그 반 이름 줄에 숫자가 하나도 없을 때만 번호를 뺀다 (숫자가 있으면 번호 오타 교정일 수 있다).
# 아이가 반 이름 바로 뒤에 쓴 번호를 다른 번호로 바꾼 것은 아이 번호로 되돌린다
# ("i'm Nany2m" -> "I'm Navy 1M", 12-15 배치를 Gemma로 다시 돌린 결과. 프롬프트 예시가 "Navy 1M"이다).
_CLASS_NUM = re.compile(r"(?<![A-Za-z0-9])([A-Za-z]{3,}) ?(\d)([MmTt])(?![A-Za-z0-9])")


def fix_class_number(original: str, corrected: str) -> str:
    """원문에 없는 반 번호를 빼고 아이가 쓴 만큼만 둔다 ("navym" -> "Navy M", "Navy" -> "Navy").
    번호를 숫자 아닌 꼴로 쓴 것은 두다: "IM" "lm" "!M" "$M"(1·4 오타), "threeM", "navy one" (아이 원문에서 확인)"""
    flat = re.sub(r"\s", "", original.lower())

    def sub(m):
        color = m[1]
        if (m[2] + m[3]).lower() in flat or color.lower() in COMMON_WORDS:
            return m[0]
        found = []
        for line in original.splitlines():
            for w in re.finditer(r"[A-Za-z]+", line):
                tok, low = w.group(), w.group().lower()
                glued = len(tok) > len(color) and low[-1] in "mt" and _close(tok[:-1], color)
                if not (glued or low == color.lower() or len(tok) >= 4 and _close(tok, color)):
                    continue
                if re.search(r"\d", line) or glued and low[:-2] == color.lower() and low[-2] in "il":
                    own = re.match(r" ?(\d)", line[w.end():])
                    if own and own[1] != m[2]:  # 아이가 쓴 번호와 다르다
                        k = m.start(2) - m.start()
                        return m[0][:k] + own[1] + m[0][k + 1:]
                    # 아이가 쓴 반 글자(T/M)를 바꾼 것도 되돌린다: "Navy1T" -> "Navy 1M" (12-16 배치)
                    let = re.match(r" ?\d ?([MmTt])(?![A-Za-z])", line[w.end():])
                    if own and let and let[1].lower() != m[3].lower():
                        return m[0][:-1] + let[1].upper()
                    return m[0]  # 번호가 있다 (숫자, "navylm")
                nxt = re.match(r"\s*(\S+)", line[w.end():])
                nxt = nxt[1].rstrip(".,!?;:_").lower() if nxt else ""
                if glued:
                    found.append(tok[-1])
                elif nxt in ("m", "t"):
                    found.append(nxt)
                # 뒤가 흔한 단어(is, in, am)면 번호가 아니다: "my nave is Tom and i'm Navy m" (12-16 배치,
                # name 오타 nave를 Navy로 보고 "is"를 번호로 봐서 지어낸 "1M"을 못 뺐다)
                # i, l은 숫자 1로 쓴 것이다 ("Navy I M")
                elif nxt and (len(nxt) <= 2 and (nxt not in COMMON_WORDS or nxt in ("i", "l"))
                              or nxt.startswith(tuple(_NUMBER_WORDS))):
                    return m[0]  # 번호를 글자로 쓴 것일 수 있다 ("IM", "$M", "three", "oneToday")
                else:
                    found.append("")
        if not found:
            return m[0]
        suffix = next((x for x in found if x), "")
        return f"{color} {suffix.upper()}" if suffix else color
    return _CLASS_NUM.sub(sub, corrected)


_NUMBER_WORDS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "first", "second", "third")


# ---- 줄 번호 되돌리기 (2026-12-30) ----
# 아이가 문장마다 번호를 매긴 글에서 모델이 문장 하나를 지우고 뒤 번호를 당겼는데, 안전장치가 그 문장만 되살려
# 번호가 "4, 5, 5, 6, ..."으로 겹쳤다. 번호만 있는 조각("6.")은 안전장치의 수 검사가 보지 않는다.
_LINE_NUM = re.compile(r"^([ \t]*\(?)(\d{1,2})(?=[ \t]*[.)])(.*)$", re.M)


def fix_line_number(original: str, corrected: str) -> str:
    """줄 맨 앞 번호("6. Also")가 다른 번호로 바뀌었으면 아이 번호로 되돌린다. 아래를 모두 지킬 때만:
      - 번호 줄 수가 같다 (문장을 합치거나 번호를 떼고 붙인 글은 그대로 둔다)
      - 아이 번호가 1부터 다시 시작하거나 하나씩 커진다 (아이가 잘못 매긴 번호를 고친 것은 그대로 둔다)
      - 번호가 바뀐 줄이 원문의 같은 순서 줄과 비슷하다"""
    o, c = list(_LINE_NUM.finditer(original)), list(_LINE_NUM.finditer(corrected))
    nums = [int(m[2]) for m in o]
    if len(o) != len(c) or nums == [int(m[2]) for m in c] or \
            any(n != 1 and n != prev + 1 for prev, n in zip(nums, nums[1:])):
        return corrected
    pairs = [(a, b) for a, b in zip(o, c) if int(a[2]) != int(b[2])]
    if any(SequenceMatcher(None, a[3].lower(), b[3].lower(), autojunk=False).ratio() < 0.5 for a, b in pairs):
        return corrected
    for a, b in reversed(pairs):
        corrected = corrected[:b.start(2)] + a[2] + corrected[b.end(2):]
    return corrected


# 단락 제목 되살리기 (2026-11-26 사용자 결정: Intro / Body / Conclusion 같은 단락 제목은 지우지 않는다).
# Gemma가 제목 줄을 자주 지운다: 평가셋 제목 68개 중 Qwen 2개, Gemma(서비스 프롬프트) 36개를 지웠다 (2026-12-16).
# 원문 줄 머리의 제목([Body], ♡ Introduction, (Rebuttal), Body:)이 첨삭본에 없으면 원문 그대로 되살린다:
# 제목만 있던 줄은 다음 본문 줄 앞에 새 줄로, 본문과 한 줄이던 제목은 그 줄 앞에 붙인다.
# 자리를 못 찾으면 (다음 줄이 크게 바뀌었으면) 넣지 않는다.
from programs.essay.clean import _MARKER as _SECTION_HEAD, SECTION, _NUM

# 하트 같은 기호가 앞에 있으면 뒤에 본문이 이어져도 제목이다 ("♡ Introduction Hello, my name is ...")
_SYMBOL_HEAD = re.compile(rf"^\s*[♡♥★☆]\s*{SECTION}{_NUM}\s*[:：\-–]?\s*", re.I)
# 괄호 제목은 단락 이름일 때만 (오타 포함: Rebutal, Comclusion, Arguement). 58k 원문 줄 머리 괄호 낱말:
# body 843, conclusion 617, introduction 452, rebuttal 108 ... "(sound)", "(because" 같은 양식 안내·문장은 넣지 않는다
_HEAD_WORD = r"(?:intro\w*|body|co[nm]?clu\w*|closing|opening|rebu\w*|arg\w*|summary|poi)(?:\s*\d{1,2})?"
_BRACKET_HEAD = re.compile(rf"^\s*(?:[♡♥★☆•*]\s*)?[\[(<〈（]\s*{_HEAD_WORD}\s*[\])>〉）]\s*[:：\-–]?\s*", re.I)
_norm = lambda s: re.sub(r"\s+", "", s).lower()
_letters = lambda s: re.sub(r"[^a-z]", "", s.lower())


def _heading(line: str) -> str:
    m = _SECTION_HEAD.match(line) or _SYMBOL_HEAD.match(line) or _BRACKET_HEAD.match(line)
    return m.group() if m and m.group().strip() else ""


def _find_line(text: str, lines: list[str], skip: set) -> int:
    """text로 시작하는 첨삭본 줄 번호 (앞 60글자 비교, 비슷한 정도 0.75 이상), 없으면 -1"""
    key = _norm(text)[:60]
    best, bi = 0.75, -1
    for i, c in enumerate(lines):
        if i in skip or not c.strip():
            continue
        r = SequenceMatcher(None, key, _norm(c)[:len(key)]).ratio()
        if r > best:
            best, bi = r, i
    return bi


def fix_heading(original: str, corrected: str) -> str:
    olines = original.split("\n")
    clines = corrected.split("\n")
    # 첨삭본 줄 머리의 제목 글자 (모델이 괄호만 바꾼 것은 있는 것으로 본다: [Body] -> Body)
    have = {_letters(_heading(c)) for c in clines if _heading(c)}
    changed = False
    for idx, line in enumerate(olines):
        h = _heading(line)
        if not h or _norm(h.strip()) in _norm(corrected) or _letters(h) in have:
            continue
        rest = line[len(h):].strip()
        if rest:
            i = _find_line(rest, clines, set())
            if i < 0:
                continue
            clines[i] = h + clines[i].lstrip()
        else:
            nxt = next((l for l in olines[idx + 1:] if l.strip() and not _heading(l)), "")
            i = _find_line(nxt, clines, set()) if nxt else -1
            if i < 0:
                continue
            clines.insert(i, line.rstrip())
        have.add(_letters(h))
        changed = True
    return "\n".join(clines) if changed else corrected


# un- 부정어 지키기 (2026-12-21 사용자 결정): un- 뒤가 실제 낱말이면 부정으로 보고, 첨삭에서 un-만 떨어져 뜻이
# 뒤집히면 고친다. 안전장치는 not·never 같은 낱말만 부정어로 세서 이런 것을 놓친다.
#   개발셋 6770769 "This is unimportant because" -> "This is important because"
#   12/19·12/21 배치 "their research is unvaluable" -> "invaluable" (invaluable은 in-이 붙어도 '매우 귀중한'이라는 뜻)
# 부정이 남은 교정(incorrect, not valuable, less valuable)은 그대로 둔다.
# un-을 떼도 우연히 낱말이 되지만 부정이 아닌 것은 뺀다 (under, until은 나머지가 낱말이 아니라 원래 안 걸린다).
_UN_NOT_NEG = {"unless", "unit", "units", "unrest", "uncover", "uncovers", "uncovered", "undo", "undue", "untill"}
_NOT_NEG = {"invaluable": "valuable"}  # 부정처럼 보이지만 부정이 아닌 말
_NEG_NEAR = {"less", "least", "lack", "lacks", "hardly", "barely", "non", "un"}
_BE = {"is", "are", "am", "was", "were", "be", "been", "being"}
_EN_WORD = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)*")


def _un_base(w: str) -> str | None:
    """un- 부정어면 un-을 뗀 말 ("unvaluable" -> "valuable"), 아니면 None"""
    lw = w.lower()
    return lw[2:] if lw.startswith("un") and len(lw) >= 6 and lw not in _UN_NOT_NEG and lw[2:] in COMMON_WORDS else None


def keep_un_negation(original: str, corrected: str) -> str:
    """un-만 떨어진 낱말을 되돌린다. 있는 낱말이면 아이가 쓴 그대로 ("unimportant"),
    없는 낱말이면 be동사 뒤에서만 "not valuable"로 (다른 자리에 되돌리면 "bad unluck"처럼 없는 말이 남는다).
    첨삭본의 바로 앞 세 낱말 안에 부정어가 있으면 부정이 남은 것으로 본다"""
    if not re.search(r"\bun", original, re.I):
        return corrected
    om, cm = list(_EN_WORD.finditer(original)), list(_EN_WORD.finditer(corrected))
    ow, cw = [m[0].lower() for m in om], [m[0].lower() for m in cm]
    edits = []
    for tag, i1, i2, j1, j2 in opcodes(ow, cw):
        if tag != "replace":
            continue
        used = set()
        for i in range(i1, i2):
            base = _un_base(ow[i])
            if not base or ow[i] in cw[j1:j2]:
                continue
            for j in range(j1, j2):
                near = cw[max(0, j - 3):j]
                if j in used or _NOT_NEG.get(cw[j], cw[j]) != base or any(_is_neg(x) or x in _NEG_NEAR for x in near):
                    continue
                word = ow[i]
                if word not in COMMON_WORDS:
                    if not (j and cw[j - 1] in _BE):
                        continue
                    word = f"not {base}"
                used.add(j)
                edits.append((cm[j].start(), cm[j].end(), word[0].upper() + word[1:] if cm[j][0][0].isupper() else word))
                break
    for a, b, word in sorted(edits, reverse=True):
        corrected = corrected[:a] + word + corrected[b:]
    return corrected
