"""서론과 결론의 입장이 엇갈린 글 찾기 (2026-12-01).

1단계 글자 규칙: 아이가 직접 밝힌 입장 문장("I agree ...", "I disagree ...", "I don't agree ...", "I am against ...")
          중 첫 문장과 마지막 문장의 찬반 낱말이 다르면 걸린다. 빠르지만 틀릴 수 있다
          ("I agree AI helps us" / "I disagree that AI will attack people"는 같은 쪽인데 낱말은 다르다).
          harm/good으로 밝힌 입장("I think X does more harm than good" ... "I think X has more advantages than
          disadvantages")도 따로 비교한다 (2026-12-01 추가: 지난주 1374편에서 4편 더 걸림, 생각 모드 판정 4편 모두 맞음).
2단계 생각 모드: 걸린 글만 모델이 뜻을 읽고 정말 다른 쪽인지 판정한다 (편당 40초 안팎, 하루 몇 편).
정말 다를 때만 고치지 않고 개선 제안으로 알려 준다 (2026-11-30 사용자 결정).
걸리지 않는 글(입장을 agree/disagree, harm/good으로 안 쓴 글, 이유만 반대쪽인 글)은 보지 않는다.
"""
import re

# 소문자 l을 I로 쓴 글이 많다 ("l disagree")
_I = r"\b[Il]\s+(?:also\s+|still\s+|really\s+|strongly\s+|completely\s+|totally\s+)?"
_AGAINST = re.compile(_I + r"(?:(?:do|did|does|can|could|would|will)\s*(?:not|n'?t|n’t)\s+(?:really\s+)?agree"
                      r"|(?:dis+a?g+r+e+e?|disargee|disagre)\b|am\s+(?:not\s+agree|against|disagree|on\s+the\s+against)"
                      r"|(?:don'?t|don’t|dont|not)\s+agree)", re.I)
_FOR = re.compile(_I + r"(?:agree|am\s+agree|am\s+for\b|am\s+on\s+the\s+(?:for|agree|pro))", re.I)
_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")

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
    for sides in (side_sentences(text), harm_good_sentences(text)):
        if len(sides) >= 2 and sides[0][0] != sides[-1][0]:
            return sides[0][1], sides[-1][1]
    return None
