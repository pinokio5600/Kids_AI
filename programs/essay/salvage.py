"""되돌린 문장 다루기 (2026-12-14 사용자 요청: 뜻을 바꾸는 수정은 막고, 작은 교정은 살린다).

1) 재첨삭 결과 검사 (retry_problem): 재첨삭은 문장만 따로 떼어 모델에 보내서, 모델이 앞뒤 글 없이 뜻을 짐작한다.
   안전장치(guard.py)는 부정어·새 내용어·이름 같은 표면만 봐서 아래 둘을 못 잡았다 (배치 기록 2026-12-04~12-14):
   - 아이가 쓴 내용어의 순서가 바뀜: "makes scientists do the research harder" -> "makes doing research harder for
     scientists" (뜻이 거꾸로, 12-14 id 10653861), "we give for drink oil and eat electricity" -> "we use oil for
     drinking and electricity for eating"
   - 원문에 없던 사람 주어를 넣음: "because do not need food or water" -> "because we do not need ..." (주어는 AI 펫,
     12-14 id 10703789). I(Ii, l 고치기)와 it("that it is not cute")은 보지 않는다
   - 원문에도 1차 첨삭에도 없던 내용어를 넣음 (2026-12-22): 1차 첨삭은 글 전체를 보고 뜻을 맞게 잡았는데 말을 덧붙여
     막힌 경우가 많다. 재첨삭이 거기서 벗어난 새 낱말을 넣으면 뜻을 다르게 짐작한 것이다
     ("ai makes people in fire": 1차 "making people lose their jobs" -> 재첨삭 "AI sets people on fire",
     12-22 id 10753700. "a try that AI cheat is increase" -> "the risk that AI will cheat ...").
     기능어처럼 쓰는 말(축약형, like, able, -self)과 -y/-ies 복수형은 새 낱말로 보지 않는다.
     12-04~12-22 배치 재첨삭 145문장을 지금 모델로 다시 돌려 가린 비교: 받은 97문장 중 이 규칙에 걸린 것은
     위 둘(둘 다 뜻이 바뀜)뿐. 모든 새 내용어를 막으면 맞는 교정(cpyce -> spicy, proof -> prove)을 13개 잃었다
   걸리면 재첨삭을 버리고 원문을 둔다 (아래 되살리기는 한다). 아이가 같은 사람(their 등)을 이미 쓴 문장은 보지 않는다.

2) 되살리기 (salvage): 안전장치가 문장째 되돌리면 그 문장의 맞는 작은 교정("centerd -> centered", "it have ->
   it has")까지 사라져 아이 화면에 틀린 곳이 없는 것처럼 보였다. 원문으로 남은 문장마다 모델이 시도한 문장
   (재첨삭, 없으면 1차 첨삭)과 맞대어 아래 교정만 원문에 적용한다:
   - 단어 하나 -> 비슷한 철자·꼴의 단어 하나 (centerd -> centered, book -> books, have -> has, is -> are, a -> an)
   - 띄어쓰기만 (theprevious -> the previous, out side -> outside), 대소문자 (i -> I, korea -> Korea)
   - 관사 a/an/the와 쉼표 넣고 빼기, 문장 끝 부호 넣기, 겹친 문장부호 빼기 (??)
   부정어·agree/disagree·좋다/나쁘다 단어, 숫자, 한글, 따옴표가 걸린 수정은 살리지 않는다 (철자가 비슷해도
   agree -> disagree는 뜻이 뒤집힌다). 살린 문장이 안전장치를 다시 통과할 때만 쓴다.

가린 비교 (2026-12-14, 배치 기록·평가셋 모델 출력에서 지금과 달라지는 91문장): 새 쪽 83, 지금 쪽 4, 같음 4.
지금 쪽이 나은 것: 재첨삭 규칙이 맞는 교정을 버린 3 ("allow us to read", "So they can enjoy", "they may take
their dog" -> 마지막은 their 예외로 고침), 단수로 바꾼 1 ("my opponents" -> "my opponent").
"""
import re

from programs.essay.align import opcodes
from programs.essay.guard import (_FUNCTION, _HANGUL, _QUOTES, _SENT_END, _TOKEN, COMMON_WORDS, DEBATE_TERMS,
                                  SENTENCE_RULES, _close, _is_neg, _pol, _same_stem, guard, not_word_typo)

# ---- 1) 재첨삭 결과 검사 ----
_PERSON = {"we", "us", "you", "he", "she", "they", "them", "him", "her"}


def _words(s: str) -> list[str]:
    return [w.lower() for w in re.findall(r"[A-Za-z]+(?:['’][A-Za-z]+)?", s)]


def _content(s: str) -> list[str]:
    # 두 글자 이하는 보지 않는다 ("Ii"가 "AI"와 철자가 비슷하다고 짝지어졌다)
    return [w for w in _words(s) if w not in _FUNCTION and w not in _PERSON and len(w) > 2]


def _like(a: str, b: str) -> bool:
    return a == b or _close(a, b) or _same_stem(a, b)


def reordered(original: str, fixed: str) -> bool:
    """원문 내용어를 고친 문장에서 앞에서부터 찾아, 순서가 뒤집히면 True"""
    r = _content(fixed)
    used, pos = set(), []
    for w in _content(original):
        j = next((k for k, x in enumerate(r) if k not in used and _like(w, x)), None)
        if j is not None:
            used.add(j)
            pos.append(j)
    return any(b < a for a, b in zip(pos, pos[1:]))


def new_person(original: str, fixed: str) -> list[str]:
    """원문에 없던 사람 주어를 새로 넣었으면 그 말들. 대명사를 바꾼 것("it are" -> "they are")은 넣은 것이 아니라
    대명사 수가 늘었을 때만 본다"""
    ow, fw = _words(original), _words(fixed)
    pron = _PERSON | {"i", "it"}
    if sum(w in pron for w in fw) <= sum(w in pron for w in ow):
        return []
    o = set(ow)
    # 아이가 같은 사람을 이미 쓴 문장은 그 주어를 채운 것이다 ("may take their dog" -> "they may take their dog")
    used = [g for g in _PERSONS if g & o]
    return sorted({w for w in fw if w in _PERSON and w not in o and not any(w in g for g in used)})


# 재첨삭 새 낱말 검사에서 기능어로 보는 말 (일반 영어 문법: "sounds like", "be able to", "immersed herself")
_RETRY_FUNCTION = {"like", "able", "myself", "yourself", "himself", "herself", "itself", "ourselves", "yourselves",
                   "themselves"}


def _retry_content(s: str) -> list[str]:
    out = []
    for w in _words(s):
        w = w.replace("’", "'")
        if "'" in w:
            if not w.endswith("'s"):
                continue  # 축약형 (I'm, can't, doesn't)
            w = w[:-2]  # 소유격은 이름씨만 본다
        if w not in _FUNCTION and w not in _PERSON and w not in _RETRY_FUNCTION and len(w) > 2:
            out.append(w)
    return out


def _same_word(a: str, b: str) -> bool:
    """철자·꼴이 비슷한 말, -y/-ies 복수형 (baby -> babies)"""
    return _like(a, b) or any(x.endswith("ies") and x[:-3] + "y" == y for x, y in ((a, b), (b, a)))


def new_meaning(original: str, fixed: str, first: str) -> list[str]:
    """재첨삭이 원문에도 1차 첨삭에도 없던 내용어를 넣었으면 그 말들"""
    ref = _retry_content(original) + _retry_content(first)
    return [w for w in _retry_content(fixed) if not any(_same_word(w, x) for x in ref)]


def retry_problem(original: str, fixed: str, first: str | None = None) -> str | None:
    """재첨삭을 버릴 이유 (없으면 None). first: 같은 문장의 1차 첨삭 (안전장치가 되돌린 것)"""
    # 한글을 지운 재첨삭 (2026-12-15 배치 "l like to eat 마라탕" -> "I like to eat maratang."): 어차피 안전장치가
    # 한글 규칙으로 되돌리는데, 그때 같은 덩어리로 묶인 옆 줄의 재첨삭("cpyce" -> "spicy")까지 같이 되돌려졌다.
    # 미리 버리면 옆 줄 교정은 남는다
    if _HANGUL.search(original) and len(_HANGUL.findall(fixed)) < len(_HANGUL.findall(original)):
        return "korean"
    if reordered(original, fixed):
        return "reordered"
    if new_person(original, fixed):
        return "new_person"
    if first is not None and new_meaning(original, fixed, first):
        return "new_meaning"
    return None


# ---- 2) 되살리기 ----
# 서로 바꿔 써도 되는 꼴 (철자가 비슷하지 않아도 문법 교정이다)
_FORMS = [{"is", "are", "was", "were", "am", "be", "been"}, {"have", "has", "had"}, {"do", "does", "did"},
          {"a", "an"}, {"this", "these"}, {"that", "those"}, {"it's", "its"}, {"there", "their", "they're"},
          {"your", "you're"}, {"to", "too"}, {"then", "than"}, {"much", "many"}]
_ARTICLES = {"a", "an", "the"}
_PREPS = {"in", "on", "at", "of", "for", "to", "from", "with", "by", "about", "into", "onto", "as"}
# 철자가 비슷해도 뜻이 바뀌는 짝은 되살리지 않는다
# (able -> unable, unimportant -> important, he -> she, our -> your, would -> could, equality -> equity, movie -> move)
# 2026-12-21 모델 출력에서 되돌린 문장 1,313개: 막은 오류 0, 잃은 맞는 교정 2 (take -> talk, isequality -> inequality).
# 뜻이 뒤집히는 것을 막는 대비책으로 둔다
_NEG_PREFIX = ("un", "in", "im", "ir", "il", "dis", "non", "mis")
_PERSONS = [{"i", "me", "my", "mine"}, {"we", "us", "our", "ours"}, {"you", "your", "yours"}, {"he", "him", "his"},
            {"she", "her", "hers"}, {"they", "them", "their", "theirs"}, {"it", "its", "it's"}]
_MODALS = {"would", "could", "should", "will", "can", "might", "must", "may", "shall"}
_MODAL_PAIRS = [{"will", "would"}, {"can", "could"}, {"shall", "should"}, {"may", "might"}]


def _lev1(a: str, b: str) -> bool:
    """한 글자 넣기·빼기·바꾸기·맞바꾸기 차이"""
    if a == b or abs(len(a) - len(b)) > 1:
        return a == b
    if len(a) == len(b):
        d = [k for k in range(len(a)) if a[k] != b[k]]
        return len(d) == 1 or len(d) == 2 and d[1] == d[0] + 1 and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]]
    if len(a) > len(b):
        a, b = b, a
    return any(b[:k] + b[k + 1:] == a for k in range(len(b)))


def _meaning_swap(a: str, b: str) -> bool:
    """철자가 비슷해도 뜻이 바뀌는 바꿈 (a, b는 소문자)"""
    for p in _NEG_PREFIX:  # 부정 접두사 붙이기·떼기 (원문이 오타여도: unabel -> able)
        for x, y in ((a, b), (b, a)):
            if x.startswith(p) and not y.startswith(p) and len(x) - len(p) >= 3 and \
                    (x[len(p):] == y or _close(x[len(p):], y)):
                return True
    pa = next((k for k, g in enumerate(_PERSONS) if a in g), None)
    pb = next((k for k, g in enumerate(_PERSONS) if b in g), None)
    if pa is not None and pb is not None and pa != pb:
        return True
    if a in _MODALS and b in _MODALS:
        return not any(a in g and b in g for g in _MODAL_PAIRS)
    # 둘 다 있는 말: 같은 말의 꼴, 관사끼리, 전치사끼리, 한 글자 차이(fist -> first, form -> from)만
    if a in COMMON_WORDS and b in COMMON_WORDS and not _same_stem(a, b) and \
            not any(a in g and b in g for g in _FORMS) and not (a in _ARTICLES and b in _ARTICLES) and \
            not (a in _PREPS and b in _PREPS) and not _lev1(a, b):
        return True
    return False


def _risky(w: str) -> bool:
    """살리면 안 되는 말: 부정어·agree/disagree, 좋다/나쁘다, 숫자, 한글, 따옴표, 디베이트 용어"""
    return _is_neg(w) or _pol(w) is not None or any(ch.isdigit() for ch in w) or bool(_HANGUL.search(w)) or \
        w in _QUOTES or w.lower() in DEBATE_TERMS


def _is_word(w: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z]+(?:['’][A-Za-z]+)*", w))


def _safe(old: list[str], new: list[str], at_end: bool, prev: str | None) -> bool:
    if len(old) == len(new) == 1 and not_word_typo(old[0], new[0]):
        return True
    if any(map(_risky, old + new)):
        return False
    if _safe_one(old, new, at_end, prev):
        return True
    # 모델이 여러 말을 한 덩어리로 고친 것 ("it have electric" -> "it has electricity", "irst le" -> "first, let"):
    # 앞에서부터 짝지어 짝마다 안전하면 덩어리째 살린다. 하나라도 안 되면 덩어리째 원문
    i = j = 0
    while i < len(old) or j < len(new):
        # 띄어쓰기 짝을 먼저 본다 ("theprevious"가 "the"와 앞글자가 같다고 짝지어지지 않게)
        if i < len(old) and j + 1 < len(new) and _safe_one(old[i:i + 1], new[j:j + 2], False, None):
            i, j = i + 1, j + 2
        elif j < len(new) and i + 1 < len(old) and _safe_one(old[i:i + 2], new[j:j + 1], False, None):
            i, j = i + 2, j + 1
        elif i < len(old) and j < len(new) and _safe_one(old[i:i + 1], new[j:j + 1], False, None):
            i, j = i + 1, j + 1
        elif j < len(new) and (new[j] == "," or new[j].lower() in _ARTICLES and new[j] != "A"):
            j += 1
        elif i < len(old) and (old[i] == "," or old[i].lower() in _ARTICLES and old[i] != "A"):
            i += 1
        elif i >= len(old) and at_end and all(x in _SENT_END for x in new[j:]):
            j = len(new)
        else:
            return False
    return True


def _safe_one(old: list[str], new: list[str], at_end: bool, prev: str | None) -> bool:
    if len(old) == 1 and len(new) == 1:
        a, b = old[0], new[0]
        if _is_word(a) and _is_word(b):
            la, lb = a.lower(), b.lower()
            if _meaning_swap(la, lb):
                return False
            # 앞에 다른 말이 붙은 것은 철자 교정이 아니다 ("watching" -> "makeswatching")
            if la != lb and (lb.endswith(la) and len(lb) - len(la) > 1 or la.endswith(lb) and len(la) - len(lb) > 1):
                return False
            return la == lb or _close(la, lb) or _same_stem(la, lb) or any(la in s and lb in s for s in _FORMS) or \
                la in _ARTICLES and lb in _ARTICLES or la in _PREPS and lb in _PREPS
        return False
    # 띄어쓰기만 바뀜 (theprevious -> the previous, out side -> outside)
    if old and new and all(map(_is_word, old + new)) and len(old) != len(new) and \
            "".join(old).lower() == "".join(new).lower():
        return True
    # 관사·쉼표 넣고 빼기. 대문자 "A"는 문장 첫머리에서만 관사로 본다 (중간에서는 이름: "A country and B country")
    if all(x.lower() in _ARTICLES and (x != "A" or prev is None or prev in _SENT_END) or x == ","
           for x in old + new) and (not old or not new):
        return True
    # 문장 끝 부호 넣기 (문장 중간에 넣으면 문장이 나뉜다)
    if not old and at_end and all(x in _SENT_END for x in new):
        return True
    # 겹친 문장부호 빼기 ("crunchy.??" -> "crunchy.")
    if not new and old and all(x in _SENT_END for x in old) and prev in _SENT_END:
        return True
    return False


def _pure_typo(a: str, b: str) -> bool:
    """꼴은 그대로 두고 철자만 고친 것인지 (소문자). 꼴·붙은 말까지 바뀌면 되살리지 않은 옆 낱말과 안 맞는다:
    "there're" -> "there"(동사가 사라짐), "canbe" -> "can", "lettter is" -> "letters is", "reinfore to" -> "reinforced to" """
    if a[:-1] == b and a.isalpha() and a[-1] not in "syd":
        return True  # 끝에 군글자 하나 ("neede" -> "need"). -s, -y, -d는 꼴일 수 있다
    if not a.isalpha() or not b.isalpha() or a.startswith(b) or b.startswith(a) or a.endswith(b) or b.endswith(a):
        return False
    return all(a.endswith(x) == b.endswith(x) for x in ("s", "ed", "ing"))


def _typo_pairs(old: list[str], new: list[str]) -> list[bool]:
    """덩어리째로는 못 살릴 때, 자리마다 짝지어 살릴 짝 (2026-12-29 배치 "do mt neede battenies" -> "do not need batteries":
    mt -> not 때문에 옆의 철자 교정까지 버려졌다). 없는 낱말(오타)을 비슷한 철자의 흔한 낱말로 고친 것만 살린다.
    멀쩡한 낱말의 꼴을 바꾼 것은 옆 낱말과 맞물려서 따로 살리면 안 된다 ("not heroes" -> "a hero"에서 hero만 살리면 "not hero").
    낱말 수가 다르면 짝을 알 수 없어 살리지 않는다"""
    if len(old) != len(new):
        return [False] * len(old)
    return [_is_word(a) and len(a) >= 4 and a.lower() not in COMMON_WORDS and b.lower() in COMMON_WORDS and
            not _risky(a) and not _risky(b) and _pure_typo(a.lower(), b.lower()) and \
            _close(a.lower(), b.lower()) and _safe_one([a], [b], False, None)
            for a, b in zip(old, new)]


def _upper_ok(ow: list[str], cw: list[str], i: int, j: int, new_line: bool = False) -> bool:
    """대문자로 올린 것을 살릴지. 모델이 문장을 새로 나눈 자리(앞에 원문에 없는 문장부호·따옴표·줄바꿈을 넣음)의
    대문자는 살리지 않는다: 문장 경계는 되돌려져서 대문자만 남는다 ("voting rights My opponent").
    모델 문장의 한가운데에서 올린 것은 제목·이름이라 살린다 ("Steal the Show", "Western").
    2026-12-21: 전에는 흔한 낱말이면 모두 막아서 제목·이름의 맞는 대문자를 잃었다"""
    w = cw[j]
    if i == 0 or ow[i - 1] in _SENT_END or w == "I" or w[:2] in ("I'", "I’") or \
            len(w) > 1 and w.isupper() or w.lower() not in COMMON_WORDS:
        return True
    prev = cw[j - 1] if j > 0 else ""
    if new_line or not prev:
        return False
    if prev in _QUOTES and ow[i - 1] not in _QUOTES:  # 모델이 새로 넣은 따옴표: 안이 제목일 때만 ("See You Again", 문장이면 아니다)
        end = next((k for k in range(j, len(cw)) if cw[k] in _QUOTES or cw[k] in _SENT_END), len(cw))
        rest = [x for x in cw[j + 1:end] if x[:1].isalpha() and x.lower() not in _FUNCTION]
        return bool(rest) and all(x[:1].isupper() for x in rest)
    before = cw[j - 1:j] if j > 1 and cw[j - 2] not in _SENT_END else []  # 문장 첫 말은 원래 대문자라 뺀다
    if w.lower() in _FUNCTION and not any(x[:1].isupper() and x != "I" for x in before + cw[j + 1:j + 2]):
        return False  # the, we, of 같은 말은 옆 낱말도 대문자인 제목 안에서만 ("Like Us")
    return prev[-1:].isalnum() or prev == ow[i - 1] or prev in _QUOTES


def salvage(original: str, attempt: str) -> str:
    """원문 문장에 attempt의 안전한 교정만 적용한 문장. 살릴 것이 없거나 안전장치에 걸리면 원문 그대로"""
    o = [(m.group(), m.start()) for m in _TOKEN.finditer(original)]
    c = [(m.group(), m.start()) for m in _TOKEN.finditer(attempt)]
    if not o or not c:
        return original
    ow, cw = [t for t, _ in o], [t for t, _ in c]

    def span(toks, text, i, j):
        if i >= j:
            return ""
        end = toks[j][1] if j < len(toks) else len(text)
        return text[toks[i][1]:end]

    def new_line(i, j):  # 모델이 이 낱말 앞에 원문에 없던 줄바꿈을 넣었는가
        return i > 0 and j > 0 and "\n" in attempt[c[j - 1][1]:c[j][1]] and "\n" not in original[o[i - 1][1]:o[i][1]]

    out = [original[:o[0][1]]]
    for op, i1, i2, j1, j2 in opcodes([w.lower() for w in ow], [w.lower() for w in cw]):
        if op == "equal":
            # 대소문자: 올린 것은 문장 첫 말·I·약어·이름만 살린다 (i -> I, korea -> Korea, ai -> AI). 내린 것은 문장 첫 말이 아니고, 모델이 그 바로 뒤에
            # 마침표를 넣지 않았을 때만 ("nevy3M Today i" -> "Navy 3M today. I"는 문장 경계를 옮긴 것)
            for x in range(i2 - i1):
                i, j = i1 + x, j1 + x
                keep_new = ow[i] != cw[j] and not _risky(ow[i]) and (
                    cw[j][:1].isupper() and _upper_ok(ow, cw, i, j, new_line(i, j)) or
                    not cw[j][:1].isupper() and i > 0 and ow[i - 1] not in _SENT_END and
                    not (j + 1 < len(cw) and cw[j + 1] in _SENT_END and (i + 1 >= len(ow) or ow[i + 1] not in _SENT_END)))
                piece = span(o, original, i, i + 1)
                out.append(cw[j] + piece[len(ow[i]):] if keep_new else piece)
            continue
        old, new = ow[i1:i2], cw[j1:j2]
        prev = ow[i1 - 1] if i1 > 0 else None
        if _safe(old, new, at_end=i2 >= len(ow), prev=prev):
            text = span(c, attempt, j1, j2)
            if new and j1 > 0:
                # 앞 띄어쓰기는 모델 문장을 따른다 ("house, believe" -> "house believes"가 "housebelieves"로,
                # "'Mona Lisa' which" -> "'Mona Lisa', which"가 "'Mona Lisa' , which"로 붙거나 띄어지지 않게)
                cur = "".join(out)
                if attempt[c[j1][1] - 1].isspace():
                    if cur and not cur[-1].isspace():
                        text = " " + text
                elif cur[-1:].isspace():
                    out = [cur.rstrip()]
            if i2 < len(o) and text and not text[-1].isspace() and original[o[i2][1] - 1:o[i2][1]].isspace():
                text += " "  # 원문은 다음 말 앞이 띄어져 있다
            if not new and out and i2 < len(o):
                # 지운 자리: 원문에서 다음 말 앞 공백 처리 (앞에 붙은 공백이 두 번 생기지 않게).
                # 붙은 쉼표를 뺄 때는 모델처럼 띄운다 ("that,we" -> "that we"가 "thatwe"로 붙지 않게)
                text = ""
                cur = "".join(out)
                if 0 < j1 < len(c) and attempt[c[j1][1] - 1].isspace() and cur and not cur[-1].isspace():
                    text = " "
            out.append(text)
        else:
            for x, ok in enumerate(_typo_pairs(old, new)):
                i, j = i1 + x, j1 + x
                piece = span(o, original, i, i + 1)
                if ok:
                    w = cw[j]
                    if w[:1].isupper() and ow[i][:1].islower() and not _upper_ok(ow, cw, i, j, new_line(i, j)):
                        w = w[:1].lower() + w[1:]
                    piece = w + piece[len(ow[i]):]
                out.append(piece)
    fixed = re.sub(r"[ \t]{2,}", " ", "".join(out))
    fixed = re.sub(r"(?<=\w)\s+([,.!?;:])", r"\1", fixed)
    if ",," not in re.sub(r"\s", "", original):
        fixed = re.sub(r",(\s*,)+", ",", fixed)  # 이미 있는 쉼표 옆에 쉼표를 넣지 않게
    if not original[-1:].isspace():
        fixed = fixed.rstrip()  # 끝 부호를 지운 자리에 공백이 남지 않게 ("country. ." -> "country.")
    if fixed == original:
        return original
    _, rev = guard(original, fixed)
    return original if rev else fixed


def norm_sentence(x: str) -> str:
    """같은 문장인지 견줄 때 쓰는 꼴: 대소문자, 띄어쓰기, 쉼표·쌍점·쌍반점 앞뒤 띄어쓰기를 무시한다"""
    return " ".join(re.sub(r"\s*([,;:])\s*", r"\1 ", x).split()).lower()


def find_sentence(sentence: str, text: str, flags: int = 0) -> re.Match | None:
    """되돌린 문장(아이 원문)을 첨삭본에서 찾는다. 띄어쓰기는 무시한다: 줄을 꺾어 쓴 문장은 줄 앞 공백이 지워지고,
    쉼표를 붙여 쓴 문장("In conclusion,I")은 안전장치를 거치며 쉼표 뒤가 띄어져 있다 (2026-12-30 점검: 못 찾아서
    재첨삭도 되살리기도 못 받고 "allways" 같은 오타가 그대로 나갔다, 하루 1~7문장)"""
    words = re.sub(r"([,;:])", r" \1 ", sentence).split()
    if not words:
        return None
    rx = re.escape(words[0])
    for prev, w in zip(words, words[1:]):
        rx += (r"\s*" if prev in ",;:" or w in ",;:" else r"\s+") + re.escape(w)
    return re.search(rx, text, flags)


# ---- 3) 되돌린 문장 자리에 넣는 문장의 첫 대문자 ----
_WORD = re.compile(r"\s*([A-Za-z]+)")


def keep_start_case(before: str, original: str, new: str) -> str:
    """재첨삭·되살리기는 문장만 떼어 보고 첫 말을 대문자로 올린다. 글 속에서 그 앞이 문장 끝이 아니면
    아이가 쓴 소문자로 둔다 (2026-12-22 배치: "For example. scientists" -> 앞 마침표는 쉼표로 고쳐졌는데
    재첨삭의 "Scientists"가 남아 "For example, Scientists", 줄을 꺾어 쓴 "help people become\nand difficult times"
    -> "become\nAnd"). before: 글에서 이 문장 앞 전부, original: 아이 원문 문장, new: 넣을 문장.
    이름·약어(흔한 낱말이 아닌 말, AI)와 I는 그대로. 줄 첫머리는 윗줄이 문장 끝 부호 없이 5낱말 넘게 이어질 때만
    (짧은 윗줄은 제목일 수 있다)"""
    mo, mn = _WORD.match(original), _WORD.match(new)
    if not mo or not mn:
        return new
    wo, wn = mo.group(1), mn.group(1)
    if not wo[0].islower() or not wn[0].isupper() or wn == "I" or len(wn) > 1 and wn.isupper() or \
            wn.lower() not in COMMON_WORDS or not (wn.lower() == wo.lower() or _close(wo, wn)):
        return new
    b = before.rstrip(" \t")
    if not b:
        return new  # 글 첫머리
    if b.endswith("\n"):
        line = b.rstrip().rsplit("\n", 1)[-1].strip()
        if not line or not line[-1].isalnum() and line[-1] not in ",;" or len(line.split()) <= 5:
            return new
    elif not b[-1].isalnum() and b[-1] not in ",;":
        return new  # 문장 끝 부호, 따옴표, 괄호, 쌍점 뒤
    k = mn.start(1)
    return new[:k] + new[k].lower() + new[k + 1:]


def salvage_reverted(corrected: str, first_reverted: list, final_reverted: list, retried: list[dict]
                     ) -> tuple[str, list[dict]]:
    """원문으로 남은 문장마다 안전한 작은 교정만 살린다. 돌려주는 것: 첨삭본, 기록 [{original, attempt, salvaged}]"""
    cands: dict[str, tuple[str, str]] = {}
    for e in list(first_reverted) + list(final_reverted):
        reasons = set(e.reason.split(", "))
        # 한글 문장 삭제(korean)는 문장째: 모델이 한글을 지우고 뜻을 옮겨 쓴 문장이라 살릴 교정이 없다
        if reasons & set(SENTENCE_RULES) and "korean" not in reasons:
            cands.setdefault(norm_sentence(e.original), (e.original.strip(), e.corrected))
    for x in retried:  # 재첨삭이 있으면 그쪽이 아이 말에 더 가깝다 (엄격한 지시)
        if not x["kept"] and x.get("retry") and norm_sentence(x["retry"]) != norm_sentence(x["original"]):
            k = norm_sentence(x["original"])
            if k in cands:
                cands[k] = (cands[k][0], x["retry"])
    log = []
    for o, attempt in cands.values():
        m = find_sentence(o, corrected)
        if not m:
            continue  # 재첨삭으로 이미 고쳐졌거나 자리를 못 찾음
        s = keep_start_case(corrected[:m.start()], o, salvage(m.group(), attempt))
        if s != m.group():
            corrected = corrected[:m.start()] + s + corrected[m.end():]
            log.append({"original": m.group(), "attempt": attempt, "salvaged": s})
    return corrected, log
