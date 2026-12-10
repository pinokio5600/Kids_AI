"""서론과 결론의 입장이 엇갈린 글 찾기 (2026-12-01).

1단계 글자 규칙: 아이가 직접 밝힌 입장 문장("I agree ...", "I disagree ...", "I don't agree ...", "I am against ...")
          중 첫 문장과 마지막 문장의 찬반 낱말이 다르면 걸린다. 빠르지만 틀릴 수 있다
          ("I agree AI helps us" / "I disagree that AI will attack people"는 같은 쪽인데 낱말은 다르다).
          harm/good으로 밝힌 입장("I think X does more harm than good" ... "I think X has more advantages than
          disadvantages")도 따로 비교한다 (2026-12-01 추가: 지난주 1374편에서 4편 더 걸림, 생각 모드 판정 4편 모두 맞음).
2단계 생각 모드: 걸린 글만 모델이 뜻을 읽고 정말 다른 쪽인지 판정한다 (편당 40초 안팎, 하루 몇 편).
정말 다를 때만 고치지 않고 개선 제안으로 알려 준다 (2026-11-30 사용자 결정).
모의 주제를 결론에 그대로 쓴 글도 1단계에서 건다 (2026-12-09 추가, restated_motion): "I disagree with the motion,
"Heroes are born rather than made."" ... "Therefore, heroes are born rather than made." 처럼 반대한다고 해 놓고
결론에 모의 주제 문장을 자기 말로 옮겨 쓴 글. 2주 배치 1064편 중 4편, 생각 모드 판정 4편 모두 맞음
("I disagree that opinion"처럼 남의 의견에 반대한 글은 2단계가 "같다"로 거른다).
걸리지 않는 글(입장을 agree/disagree, harm/good으로 안 쓴 글, 이유만 반대쪽인 글)은 보지 않는다.
"""
import re
from difflib import SequenceMatcher

from programs.essay.guard import _comparative, _contrasts, _swapped, _tokens, therefore_like

# 소문자 l을 I로 쓴 글이 많다 ("l disagree")
_I = r"\b[Il]\s+(?:also\s+|still\s+|really\s+|strongly\s+|completely\s+|totally\s+)?"
# 아이 철자 (2026-12-10): "dis agree", "adisgree", "diagree", "desagree", "don;t agree" (guard.py와 같은 말을 disagree로 본다)
_AGAINST = re.compile(_I + r"(?:(?:do|did|does|can|could|would|will)\s*(?:not|n['’;,\"]?t)\s+(?:really\s+)?agree"
                      r"|(?:dis+a?g+r+e+e?|disargee|disagre|dis\s+a?g+r+e+e?|adisa?gree|diagree|d[eu]sagree|dsagree"
                      r"|diasa?gree)\b|am\s+(?:not\s+agree|against|disagree|on\s+the\s+against)"
                      r"|(?:don['’;,\"]?t|dont|not)\s+agree)", re.I)
_FOR = re.compile(_I + r"(?:agree|am\s+agree|am\s+for\b|am\s+on\s+the\s+(?:for|agree|pro))", re.I)
_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")
# 줄을 꺾어 쓴 문장 잇기 (2026-12-10 배치 id 10698365 "therefore,AI pets are\n an better then real pets."):
# 줄 끝에 마침표류·따옴표가 없고 다음 줄이 소문자로 시작하면 한 문장 (guard.py _line_groups와 같은 기준)
_WRAP = re.compile(r"(?<=[^.!?\"”'’\s])[ \t]*\n[ \t]*(?=[a-z])")


def _unwrap(text: str) -> str:
    return _WRAP.sub(" ", text or "")

# "more harm than good" / "more advantages than disadvantages" (사이에 낱말 3개까지: "more good things than harm")
_POS = (r"good|goods|benefits?|beneficial|advantages?|helpful|help|positive|positives|pros|useful|merits?"
        r"|good\s+(?:things|effects?|points?)")
_NEG = r"harm|harms|harmful|bad|disadvantages?|damage|negative|negatives|cons|problems?|bad\s+(?:things|effects?|points?)"
_MORE = re.compile(rf"\bmore\s+({_POS}|{_NEG})\b(?:\s+\w+){{0,3}}?\s+than\s+(?:{_POS}|{_NEG})\b", re.I)
# 아이 자신의 의견 문장만 본다 ("Some people think it does more harm than good"는 남의 의견)
_OPINION = re.compile(r"\b[Il]\s+(?:\w+\s+)?(?:think|believe|agree|disagree|feel|oppose)|\bin\s+my\s+opinion\b"
                      r"|\bin\s+conclusion\b|\bmy\s+(?:opinion|answer)\b", re.I)
# 반대·부정이면 뒤집는다: "I disagree that X does more harm than good", "I oppose ...", "... is wrong", "doesn't do more harm"
_FLIP = re.compile(r"\b[Il]\s+(?:\w+\s+)?oppose|\bis\s+(?:wrong|not\s+(?:true|right))\b"
                   r"|\b(?:not|n't|doesn'?t|don'?t)\b[^.]*\bmore\b", re.I)


def stated_side(sentence: str) -> str | None:
    """문장에서 아이가 밝힌 찬반 ("for" / "against"), 없으면 None"""
    if _AGAINST.search(sentence):
        return "against"
    if _FOR.search(sentence):
        return "for"
    return None


def harm_good_side(sentence: str) -> str | None:
    """아이 의견 문장이 harm/good 중 어느 쪽이 더 크다고 하는지 ("good" / "harm"), 없으면 None"""
    # 한 문장에 둘 다 쓰면 마지막 것이 아이의 결론이다 ("... does more harm than good to X does more good than harm")
    m = ([None] + list(_MORE.finditer(sentence)))[-1]
    if not m or not _OPINION.search(sentence):
        return None
    side = "good" if re.fullmatch(_POS, m.group(1), re.I) else "harm"
    if stated_side(sentence) == "against" or _FLIP.search(sentence):
        side = "harm" if side == "good" else "good"
    return side


def side_sentences(text: str) -> list[tuple[str, str]]:
    """(입장, 문장) 목록, 글 순서대로"""
    out = []
    for s in _SPLIT.split(text or ""):
        side = stated_side(s)
        if side:
            out.append((side, s.strip()))
    return out


def harm_good_sentences(text: str) -> list[tuple[str, str]]:
    """(harm/good, 문장) 목록, 글 순서대로"""
    out = []
    for s in _SPLIT.split(text or ""):
        side = harm_good_side(s)
        if side:
            out.append((side, s.strip()))
    return out


def lexical_conflict(text: str) -> tuple[str, str] | None:
    """첫 입장 문장과 마지막 입장 문장의 찬반 낱말(agree/disagree 또는 harm/good)이 다르면 (첫 문장, 마지막 문장)"""
    text = _unwrap(text)
    for sides in (side_sentences(text), harm_good_sentences(text)):
        if len(sides) >= 2 and sides[0][0] != sides[-1][0]:
            return sides[0][1], sides[-1][1]
    return None


# 모의 주제 찾기: 첫 입장 문장의 따옴표 안, "motion (that) ..." 뒤, 다음 줄 따옴표 안, 없으면 숙제 주제(topic.py)
_QUOTE = re.compile(r'["“”]([^"“”]{8,200})["“”]?')
_AFTER_MOTION = re.compile(r'\bmotion\b\s*(?:,|:|that|which is|is)?\s*["“]?([^"“”]{8,200})', re.I)
_TOPIC_MOTION = re.compile(r'Motion:\s*"(.+?)"')
# 아이 결론 문장 ("Therefore, ...", "In conclusion, ...")
_CONC = re.compile(r"^\s*(?:therefore|so|thus|in conclusion|in summary|to sum up|that'?s why|this is why"
                   r"|for these reasons)\b", re.I)
_NEGW = re.compile(r"\b(?:not|no|never|dont|doesnt|cant|shouldnt|isnt|arent|cannot)\b|n['’;,\"]t\b|\bdis\w*agree"
                   r"|\bdis\s+agree", re.I)
# 결론이 다시 반대를 밝히거나 남의 말을 옮기면 보지 않는다 ("Therefore, I am against the motion that ...")
_OTHER = re.compile(r"\b(?:against|oppose|wrong|motion|opponents?|they said|other team|some people)\b", re.I)
_WORD = re.compile(r"[a-z0-9]+")


def _motion_of(text: str, first: str, topic: str | None) -> str | None:
    m = _QUOTE.search(first) or _AFTER_MOTION.search(first)
    if m:
        return m.group(1)
    nxt = text[text.find(first) + len(first):].lstrip().split("\n")[0]
    q = _QUOTE.search(nxt)
    if q:
        return q.group(1)
    t = _TOPIC_MOTION.search(topic or "")
    return t.group(1) if t else None


def restated_motion(text: str, topic: str | None = None) -> tuple[str, str, str] | None:
    """모의 주제에 반대한다고 밝힌 뒤, 결론 문장에 모의 주제를 거의 그대로(낱말 85% 이상, 부정어 수 같음,
    비교하는 두 말 순서 같음) 쓰면 (첫 입장 문장, 결론 문장, 모의 주제).
    결론 첫머리는 아이 철자도 본다 ("therefor," "there fore", 2026-12-10 배치 id 10711297)"""
    text = _unwrap(text)
    sides = side_sentences(text)
    if not sides or sides[0][0] != "against":
        return None
    first = sides[0][1]
    motion = _motion_of(text, first, topic)
    if not motion:
        return None
    mw = _WORD.findall(motion.lower())
    if len(mw) < 3:
        return None
    sents = [s.strip() for s in _SPLIT.split(text or "") if s.strip()]
    start = next((i for i, s in enumerate(sents) if first in s or s in first), 0)
    for s in sents[start + 1:]:
        if not (_CONC.search(s) or therefore_like([t for t, _ in _tokens(s)])) or _OTHER.search(s) or \
                len(_NEGW.findall(s)) != len(_NEGW.findall(motion)):
            continue
        sw = _WORD.findall(s.lower())
        # than을 then으로 쓴 결론 ("AI pets are better then real pets")도 같은 말로 본다
        sw = ["than" if w == "then" and k and _comparative(sw[k - 1]) else w for k, w in enumerate(sw)]
        best = max(SequenceMatcher(None, mw, sw[i:i + len(mw)]).ratio() for i in range(max(1, len(sw) - len(mw) + 1)))
        if best >= 0.85 and not _swapped(_contrasts(mw), _contrasts(sw)):
            return first, s, motion
    return None
