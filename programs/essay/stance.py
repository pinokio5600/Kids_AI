"""서론과 결론의 입장이 엇갈린 글 찾기 (2026-12-01).

1단계 글자 규칙: 아이가 직접 밝힌 입장 문장("I agree ...", "I disagree ...", "I don't agree ...", "I am against ...")
          중 첫 문장과 마지막 문장의 찬반 낱말이 다르면 걸린다. 빠르지만 틀릴 수 있다
          ("I agree AI helps us" / "I disagree that AI will attack people"는 같은 쪽인데 낱말은 다르다).
          harm/good으로 밝힌 입장("I think X does more harm than good" ... "I think X has more advantages than
          disadvantages")도 따로 비교한다 (2026-12-01 추가: 지난주 1374편에서 4편 더 걸림, 생각 모드 판정 4편 모두 맞음).
2단계 생각 모드: 걸린 글만 모델이 이유까지 읽고 입장이 정말 어긋나는지 판정한다 (편당 40초 안팎, 하루 몇 편).
어긋날 때만 고치지 않고 개선 제안으로 알려 준다 (2026-11-30 사용자 결정).
모의 주제를 결론에 그대로 쓴 글도 1단계에서 건다 (2026-12-09 추가, restated_motion): "I disagree with the motion,
"Heroes are born rather than made."" ... "Therefore, heroes are born rather than made." 처럼 반대한다고 해 놓고
결론에 모의 주제 문장을 자기 말로 옮겨 쓴 글. 2주 배치 1064편 중 4편, 생각 모드 판정 4편 모두 맞음
("I disagree that opinion"처럼 남의 의견에 반대한 글은 2단계가 "같다"로 거른다).
2026-12-21: 찬성한다고 해 놓고 결론에 주제를 뒤집어 쓴 글, 결론이 therefore 없이 글의 마지막 문장인 글도 건다.
1·2단계 모두 아이 원문이 아니라 첨삭본을 본다. 2단계는 agree/disagree를 거꾸로 쓴 글도 가려내 알려 준다 (사용자 결정).
2026-12-23: 아이가 옮겨 쓴 주제와 숙제 주제가 다르면 둘 다로 보고, 결론이 주제의 앞 주장만 뒤집어 쓴 글("heroes are not born ...")도 건다.
  2단계 판정은 same / mismatch / unclear 셋 (wrong_word와 different를 합침, 사용자 결정).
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
_SPLIT = re.compile(r"(?<=[.!?])\s+|(?<=[.!?][\"”])\s+|\n+")
# 남의 의견에 대한 찬반은 아이가 주제에 밝힌 입장이 아니다 (2026-12-21: "Some people say it does more good, but I disagree")
_OTHERS_SAY = re.compile(r"\b(?:people|others)\s+(?:may\s+|might\s+|also\s+)?(?:say|think|believe|argue)\b.*\bbut\s+[Il]\s+(?:dis)?agree",
                         re.I)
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
        side = None if _OTHERS_SAY.search(s) else stated_side(s)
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
_THANKS = re.compile(r"\bthank(?:s|\s+you)\b|\blistening\b", re.I)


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


def written_motion(text: str, first: str) -> str | None:
    """아이가 글에 직접 옮겨 쓴 주제 (없거나 세 낱말이 안 되면 None). first는 첫 입장 문장"""
    m = _motion_of(_unwrap(text), first, None)
    return m.strip() if m and len(_words(m)) >= 3 else None


def _coverage(mw: list[str], sw: list[str]) -> float:
    """주제 낱말 중 문장에 있는 비율 (순서는 보지 않는다)"""
    return sum(w in sw for w in set(mw)) / len(set(mw)) if mw else 0


def _words(s: str) -> list[str]:
    ws = _WORD.findall(s.lower())
    # than을 then으로 쓴 결론 ("AI pets are better then real pets")도 같은 말로 본다
    return ["than" if w == "then" and k and _comparative(ws[k - 1]) else w for k, w in enumerate(ws)]


def _same_claim(motion: str, s: str) -> bool:
    """문장이 주제를 거의 그대로 말한다 (낱말 85% 이상, 부정어 수 같음, 비교하는 두 말 순서 같음)"""
    mw, sw = _words(motion), _words(s)
    if len(_NEGW.findall(s)) != len(_NEGW.findall(motion)):
        return False
    best = max(SequenceMatcher(None, mw, sw[i:i + len(mw)]).ratio() for i in range(max(1, len(sw) - len(mw) + 1)))
    return best >= 0.85 and not _swapped(_contrasts(mw), _contrasts(sw))


def _opposite_claim(motion: str, s: str) -> bool:
    """문장이 주제를 뒤집어 말한다: 비교하는 두 말이 바뀌었거나("real pets are better than AI pets"),
    같은 말인데 부정어가 한쪽에만 있다 ("students should have homework")"""
    mw, sw = _words(motion), _words(s)
    if _coverage(mw, sw) < 0.8:
        return False
    neg_m, neg_s = len(_NEGW.findall(motion)), len(_NEGW.findall(s))
    if _swapped(_contrasts(mw), _contrasts(sw)):
        return neg_m == neg_s
    return (neg_m == 0) != (neg_s == 0)


_NEG_FORM = re.compile(r"\b(\w+?)n['’;]t\b", re.I)
_NEG_ONLY = {"not", "never", "no"}


def _head(mw: list[str]) -> list[str]:
    """비교하는 주제의 앞 주장 ("heroes are born rather than made" -> heroes are born). 없으면 []"""
    k = next((i for i, w in enumerate(mw) if w in ("rather", "than")), len(mw))
    return mw[:k] if 3 <= k < len(mw) else []


def _head_claim(motion: str, s: str) -> int:
    """문장에 주제의 앞 주장이 그대로 이어져 있으면 1(부정어 없이) / -1(부정어를 넣어 뒤집음), 없으면 0.
    결론이 주제를 다 옮기지 않고 앞 주장만 뒤집은 글 (2026-12-23 배치 "I agree ... heroes are born rather than made"
    ... "heroes are not born with special powers": 주제 낱말이 절반뿐이라 _opposite_claim에 안 걸렸다)"""
    head = _head(_words(motion))
    if not head or _NEGW.search(motion):
        return 0
    plain = _NEG_FORM.sub(r"\1", s.lower()).replace("cannot", "can")
    sw = [w for w in _words(plain) if w not in _NEG_ONLY]
    if not any(sw[i:i + len(head)] == head for i in range(len(sw) - len(head) + 1)):
        return 0
    return -1 if _NEGW.search(s) else 1


def restated_motion(text: str, topic: str | None = None) -> tuple[str, str, str] | None:
    """밝힌 입장과 결론의 주장이 어긋나면 (첫 입장 문장, 결론 문장, 모의 주제):
      - 반대한다면서 결론에 모의 주제를 그대로 씀 (2026-12-09)
      - 찬성한다면서 결론에 모의 주제를 뒤집어 씀 (2026-12-21, 배치 #221 "I agree" ... "real pets are better than AI pets")
    결론 문장: 첫머리가 therefore 류(아이 철자 포함)거나, 글의 마지막 문장 (끝인사는 건너뛴다).
    모의 주제: 아이가 옮겨 쓴 것. 그것이 숙제 주제와 다른 말이면 숙제 주제를 쓴다 (2026-12-21, #179)"""
    text = _unwrap(text)
    sides = side_sentences(text)
    if not sides:
        return None
    side, first = sides[0]
    motion = _motion_of(text, first, topic)
    t = _TOPIC_MOTION.search(topic or "")
    motions = [motion]
    if motion and t and _coverage(_words(t.group(1)), _words(motion)) < 0.6:
        # 아이가 옮겨 쓴 주제가 숙제 주제와 다르면 둘 다 본다 (숙제 주제 먼저). 2026-12-23 배치: 아이가 옮겨 쓴
        # "great heroes are made with hard work"에 반대하고 결론에 그 말을 그대로 썼는데, 숙제 주제로만 봐서 놓쳤다
        motions = [t.group(1), motion]
    motions = [m for m in motions if m and len(_words(m)) >= 3]
    sents = [s.strip() for s in _SPLIT.split(text or "") if s.strip()]
    start = next((i for i, s in enumerate(sents) if first in s or s in first), 0)
    rest = [s for s in sents[start + 1:] if not _THANKS.search(s)]
    for motion in motions:
        for s in rest:
            if not (s is rest[-1] or _CONC.search(s) or therefore_like([t for t, _ in _tokens(s)])) or _OTHER.search(s):
                continue
            if side == "against" and (_same_claim(motion, s) or _head_claim(motion, s) == 1) or \
                    side == "for" and (_opposite_claim(motion, s) or _head_claim(motion, s) == -1):
                return first, s, motion
    return None
