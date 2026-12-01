"""서론과 결론의 입장이 엇갈린 글 찾기 (2026-12-01).

1단계 글자 규칙: 아이가 직접 밝힌 입장 문장("I agree ...", "I disagree ...", "I don't agree ...", "I am against ...")
          중 첫 문장과 마지막 문장의 찬반 낱말이 다르면 걸린다. 빠르지만 틀릴 수 있다
          ("I agree AI helps us" / "I disagree that AI will attack people"는 같은 쪽인데 낱말은 다르다).
2단계 생각 모드: 걸린 글만 모델이 뜻을 읽고 정말 다른 쪽인지 판정한다 (편당 40초 안팎, 하루 몇 편).
정말 다를 때만 고치지 않고 개선 제안으로 알려 준다 (2026-11-30 사용자 결정).
걸리지 않는 글(입장을 agree/disagree로 안 쓴 글, 이유만 반대쪽인 글)은 보지 않는다.
"""
import re

# 소문자 l을 I로 쓴 글이 많다 ("l disagree")
_I = r"\b[Il]\s+(?:also\s+|still\s+|really\s+|strongly\s+|completely\s+|totally\s+)?"
_AGAINST = re.compile(_I + r"(?:(?:do|did|does|can|could|would|will)\s*(?:not|n'?t|n’t)\s+(?:really\s+)?agree"
                      r"|(?:dis+a?g+r+e+e?|disargee|disagre)\b|am\s+(?:not\s+agree|against|disagree|on\s+the\s+against)"
                      r"|(?:don'?t|don’t|dont|not)\s+agree)", re.I)
_FOR = re.compile(_I + r"(?:agree|am\s+agree|am\s+for\b|am\s+on\s+the\s+(?:for|agree|pro))", re.I)
_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")


def stated_side(sentence: str) -> str | None:
    """문장에서 아이가 밝힌 찬반 ("for" / "against"), 없으면 None"""
    if _AGAINST.search(sentence):
        return "against"
    if _FOR.search(sentence):
        return "for"
    return None


def side_sentences(text: str) -> list[tuple[str, str]]:
    """(입장, 문장) 목록, 글 순서대로"""
    out = []
    for s in _SPLIT.split(text or ""):
        side = stated_side(s)
        if side:
            out.append((side, s.strip()))
    return out


def lexical_conflict(text: str) -> tuple[str, str] | None:
    """첫 입장 문장과 마지막 입장 문장의 찬반 낱말이 다르면 (첫 문장, 마지막 문장)"""
    sides = side_sentences(text)
    if len(sides) >= 2 and sides[0][0] != sides[-1][0]:
        return sides[0][1], sides[-1][1]
    return None
