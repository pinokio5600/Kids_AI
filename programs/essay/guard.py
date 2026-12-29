"""모델 첨삭에서 위험한 수정을 걸러낸다 (모델이 지시를 안 따라도 막는 마지막 안전장치).

문장 단위로 되돌리는 것 (그 문장에 걸친 수정을 모두 원문으로):
  - negation: 문장 안 부정어(not, no, never, n't, cannot ...)와 disagree 개수가 달라짐,
      또는 좋다/나쁘다 단어(good, harm, beneficial, harmful ...) 순서가 바뀜 ("more harm than good" -> "more good than harm")
      -> 주장이 뒤집힐 수 있다 ("I agree" -> "I disagree"는 되돌리고 "I don't agree" -> "I disagree"는 통과)
      "should not be able to be erased" -> "should be erased", "if we don't erase" -> don't 삭제
      어순 교정("be not erased" -> "not be erased"), "isn't" -> "is not"은 개수가 같아서 통과
      제외하는 말(except, excluding) 개수도 따로 센다 ("award except participants" -> "award to participants")
      비교 "than good/harm"이 문장에서 사라짐 ("does more than good" -> "does more good": harm을 넣어야 할 자리에서 than을 지움)
      (2026-12-02 배치 검토)
      결론 문장(therefore, in conclusion ... 아이 철자 포함)에서 모의 주제 낱말을 다른 말로 바꿈
      ("therefor, heroes are born." -> "Therefore, heroes are made.", 2026-12-10). 첫 입장 문장의 motion 뒤 낱말로 본다
      줄 끝에 마침표 없이 다음 줄이 소문자로 이어진 문장은 맞바꾸기·결론 검사를 한 문장으로 보고, 걸리면 함께 되돌린다
      철자 틀린 disagree("adisgree", "dis agree")와 아포스트로피 대신 ; , "를 친 축약형("don;t")도 부정어로 센다
  - added_words: 원문 문장에 없던 내용어(기능어·철자 고친 단어 제외)를 한 곳에 2개 이상 덧붙이거나, [ ] ( ) 설명을 넣음
      ("...was clear", "Claudia from The Baby-Sitters Club", "[to act violently]", "some may not be treated equally")
  - deleted_words: 문장에서 내용어가 3개 이상 아예 사라짐 (반복된 말 지우기·어순 바꾸기는 통과)
      ("And you can see every day!" 통째 삭제, 문장 끝 잘라 먹기)
  - added_words(절): 원문 문장에 없던 접속사(if, because, when ...)와 함께 3단어 이상 새 절을 붙임
      ("...not understand the homework" -> "... if they are tired")
  - added_words(평가): 원문 문장에 없던 평가하는 말(important, significant, good, harmful ...)을 하나라도 넣음.
      끊긴 문장을 채우며 입장을 지어낸다 ("... scientific progress" -> "... scientific progress is important",
      아이는 해롭다는 쪽이었다. 2026-12-02 배치). 디베이트 틀 문장("Our first argument is that X.",
      "The government side said X.", "We have told you that X.")에 "is/are important"만 붙인 것은 통과 (사용자 결정)
  - added_words(중복): 원문 문장에 한 번 있던 3단어 이상 구절을 다시 넣어 두 번이 됨
      ("To remain scientific development, we should ... Prize to remain scientific development.")
  - number: 원문 문장의 수(3, 3,000, three, twenty-five, two hundred)가 첨삭 문장에서 사라지거나 다른 수로 바뀜
      ("received three Nobel Prizes" -> "received a Nobel Prize", 2026-12-22 배치). 숫자 <-> 낱말(5 -> five)은 통과.
      one은 보지 않는다 (one -> a, no one, one of는 수가 아니다). 서수(1st, second)도 보지 않는다
  - korean: 원문의 한글 문장(괄호 속 한글 번역 등, 한글 어절 3개 이상)을 지우거나 바꿈.
      2026-11-30 사용자 결정: 한글은 아이가 쓴 그대로 둔다.
      (2026-11-30 배치: 한글 번역을 지우고 그 뜻을 영어 문장에 옮기다 주장이 뒤집힌 글이 있었다)
  - name: 문장 중간의 대문자 단어 중 흔한 단어(common_words.txt)가 아닌 것을 철자가 많이 다른 말로 바꾸거나 지움.
      디베이트 용어 POI(Point of Information)는 흔한 단어 목록에 있어도, 줄 맨 앞이어도 지킨다 (2026-12-02)
      ("Gunham-do" -> "Dokdo", 사람 이름을 다른 이름으로, 이름 삭제). 철자 고치기(Japen -> Japan, GSP -> GPS)는 통과.
      문장째 되돌리는 이유: 모델이 "지우기 + 넣기" 두 덩어리로 바꾼 경우 하나만 되돌리면 글이 중복된다.
      원문 어디에도 없는 대문자 말(흔한 단어·달·요일·호칭이 아니고 원문 말의 철자 고치기도 아님)을 문장 중간에 새로 넣어도
      name (2026-12-11: 소문자 이름 줄 "leo AT km hoon" -> "Leo at K-Hoon", "korea" -> "Mexico", "Sea chefs" -> "Sea Sheeks")
수정 하나만 되돌리는 것 (같은 문장의 다른 교정은 살린다):
  - korean_word: 한글 단어를 영어로 바꾸거나 지움 ("in 티카 AT" -> "in Class AT", "호날두" -> "Ronaldo")
  - quote: 따로 떨어진 따옴표만 바꾸거나 넣고 뺌 ("..." -> '...', 닫는 따옴표 지움, 문장 앞에 ' 하나 끼워 넣기).
      소유격 아포스트로피(students')와 축약형(it's)은 따옴표로 보지 않는다.
      그 줄에서 다른 수정이 짝 따옴표를 바꿨으면 그 수정도 되돌려 짝을 지킨다 (2026-12-07 배치:
      motion,"X." -> motion that X.에서 닫는 따옴표만 남았다). 단어를 주고받은 수정이면 문장째.
negation의 좋다/나쁘다 순서는 danger/dangers와 dangerous를 같은 말로 보고 다시 맞춰 본다
  ("dangers online" -> "dangerous ... online"). 지키는 말(protect, safe, from ...)이 바뀌었으면 그대로 걸린다 (2026-12-07).
2026-11-24 300편 비교 검토에서 실제로 나온 실수들이 기준이다.
되돌린 내용은 reverted 목록으로 돌려줘서 선생님이 확인할 수 있게 한다.
"""
import re
from collections import Counter
from difflib import SequenceMatcher, get_close_matches
from pathlib import Path

from pydantic import BaseModel

from programs.essay.align import opcodes as align_opcodes

NEGATIONS = {"not", "no", "never", "cannot", "nor", "none", "nobody", "nothing", "neither", "nowhere", "without",
             # 아이들이 아포스트로피 없이 쓴 축약형 ("dont" -> "don't" 교정을 부정어 추가로 오판하지 않게)
             "dont", "doesnt", "didnt", "isnt", "arent", "wasnt", "werent", "cant", "couldnt", "wouldnt",
             "shouldnt", "wont", "havent", "hasnt", "hadnt", "aint", "mustnt", "neednt"}
# 한글은 한 덩어리로 (반 이름 "티카", "샘물1M" 등. 글자마다 쪼개지면 이름 보호가 안 된다)
# 한 토큰으로 묶는 아이 철자 (2026-12-10 배치): 따로 세면 부정어가 고쳐진 쪽에만 있어서 맞는 교정이 "주장 뒤집힘"으로 막혔다
#   - 띄어 쓴 disagree: "l dis agree" -> "I disagree"
#   - 아포스트로피 자리에 ; , " 를 친 부정 축약형: "don;t" "can,t" "didn"t" -> don't (토큰 글자만 '로 바꾼다. 길이는 같다)
_NT_BASES = "don|doesn|didn|can|couldn|won|wouldn|shouldn|isn|aren|wasn|weren|haven|hasn|hadn|mustn|needn|ain"
_NT_TYPO = re.compile(rf"(?i:\b(?:{_NT_BASES})[;,\"]t\b)")
_TOKEN = re.compile(r"(?i:\bdis[ \t]+ag+r+e+e?[ds]?\b)|" + _NT_TYPO.pattern +
                    r"|[A-Za-z0-9]+(?:['’`´][A-Za-z]+)*|[가-힣]+|[^\sA-Za-z0-9]")
_HANGUL = re.compile(r"[가-힣]")
# 원문 문장에 없던 접속사로 절을 새로 붙이면 내용을 지어낸 것 ("... the homework" -> "... the homework if they are tired")
CLAUSE_CONJ = {"if", "because", "when", "while", "although", "though", "unless", "since", "whereas"}
MIN_CLAUSE = 3  # 접속사 포함 이만큼 늘어나면 새 절로 본다
_SENT_END = {".", "!", "?"}


class RevertedEdit(BaseModel):
    original: str   # 원문 문장
    corrected: str  # 모델이 고치려던 문장 (적용 안 됨)
    reason: str     # negation, added_words, deleted_words, quote, name, number, korean, korean_word (여러 개면 쉼표로)


def _tokens(text: str) -> list[tuple[str, int]]:
    def norm(t):
        if _NT_TYPO.fullmatch(t):
            return t[:-2] + "'t"
        return re.sub(r"[’`´]", "'", t)
    return [(norm(m.group()), m.start()) for m in _TOKEN.finditer(text)]


def _against(w: str) -> bool:
    """반대 입장 단어 disagree. 철자 틀린 "disgree" "disaagree"도 센다.
    oppose/opposite/against는 세지 않는다: "opp side" -> "opposing side"(상대 팀), "protect against"(전치사) 같은
    맞는 교정이 걸렸다 (저장된 평가 결과 2040편)"""
    lw = w.lower()
    if lw.startswith("dis"):
        if SequenceMatcher(None, lw[:8], "disagree").ratio() < 0.75:
            return False
        # 철자가 disagree보다 dis로 시작하는 다른 흔한 낱말에 더 가까우면 그 낱말의 오타
        # ("Nobel Prize need to disapeer" -> "disappear"가 부정어 사라짐으로 막혔다, 2026-12-23 배치)
        if lw in _COMMON:
            return lw.startswith("disagree")
        near = get_close_matches(lw, _COMMON_DIS, n=1, cutoff=0.8)
        return not near or SequenceMatcher(None, lw, near[0]).ratio() <= SequenceMatcher(None, lw, "disagree").ratio()
    return _against_typo(lw)


def _against_typo(lw: str) -> bool:
    """dis로 시작하지 않는 disagree 오타 ("adisgree" "diagree" "desagree" "dsagree", 2026-12-10 배치):
    세지 않으면 "I adisgree" -> "I disagree"가 부정어 추가로 막히고, "adisgree" -> "agree"(입장 뒤집기)는 통과한다.
    흔한 단어(degree)와 d·s가 없는 말("iagree" = I agree, "digree" = degree일 수 있음)은 세지 않는다"""
    return len(lw) >= 6 and lw not in _COMMON and "d" in lw and ("s" in lw or "agree" in lw) and "gre" in lw \
        and SequenceMatcher(None, lw, "disagree").ratio() >= 0.8


_GOOD = {"good", "well", "better", "best", "benefit", "benefits", "beneficial", "helpful", "advantage", "advantages",
         "positive", "useful"}
# harmed/harming (2026-12-18 배치): "everyone gets harm" -> "gets harmed"가 나쁘다 단어가 사라진 것으로 걸려 되돌려졌다
_BAD = {"bad", "badly", "worse", "worst", "harm", "harms", "harmed", "harming", "harmful", "disadvantage",
        "disadvantages", "negative", "useless", "dangerous"}


def _pol(w: str) -> str | None:
    """좋다(+) / 나쁘다(-) 단어"""
    lw = w.lower()
    return "+" if lw in _GOOD else "-" if lw in _BAD else None


def _polarity(words: list[str]) -> list[str]:
    """문장 안 좋다/나쁘다 단어의 순서. 같은 표시가 이어지면 하나로 ("good and helpful" -> +)"""
    out = []
    for k, w in enumerate(words):
        p = _pol(w)
        if p and w.lower() == "well" and k > 0 and words[k - 1].lower() == "as":
            p = None  # "as well as"
        if p and (not out or out[-1] != p):
            out.append(p)
    return out


def _excl(w: str) -> bool:
    """제외하는 말 (2026-12-02): "Awarding an award except participants" -> "... to participants"로 뜻이 반대가 됐다.
    "except" -> "excluding", 철자 고치기("exapt" -> "except", "excepted" -> "excluded")는 1 -> 1이라 통과"""
    lw = w.lower()
    return lw.startswith("exclu") or lw.startswith("ex") and SequenceMatcher(None, lw[:6], "except").ratio() >= 0.7


def _neg_typo(w: str) -> bool:
    """부정어를 잘못 친 것 ("It is mot fair" -> "not"): 흔한 단어가 아니고 부정어와 한 글자만 다름.
    원문 쪽에서만 센다. "now" -> "not" 같은 진짜 단어 바꾸기는 그대로 걸린다"""
    lw = w.lower()
    return len(lw) >= 3 and lw not in _COMMON and lw not in NEGATIONS and \
        any(_close(lw, n) for n in ("not", "never", "cannot", "nothing", "nobody"))


_ADV = {"strongly", "totally", "really", "completely", "also", "absolutely", "very", "so", "still"}


def _stance_against(words: list[str], i: int, j: int) -> int:
    """words[i:j] 안에서 내가/우리가 반대한다는 against 개수 ("I against", "I am strongly against", "we're against").
    disagree와 같은 입장 단어로 센다 (2026-12-03 배치 id 10677545): 모델이 "I against that the prize is bad" ->
    "I disagree that ..."로 맞게 고쳤는데 against는 안 세고 disagree만 세서 부정어가 늘었다고 되돌렸고,
    재첨삭이 "I am against that Nobel Prize; it is bad"로 입장을 뒤집어 저장됐다.
    앞이 I/we가 아닌 against("protect against", "is against the law")는 세지 않는다.
    oppose는 세지 않는다: 아이들 철자(opposite, appose)와 팀 이름(the Opposition)에 맞는 교정이 걸렸다
    (2026-12-21 모델 출력 10,927건: oppose까지 세면 2편이 더 막히고 그중 1편은 맞는 교정 opposite -> opposed)"""
    n = 0
    for k in range(i, j):
        lw = words[k].lower()
        typo = len(lw) >= 6 and lw[0] == "a" and SequenceMatcher(None, lw, "against").ratio() >= 0.8  # againt, aginst
        if lw != "against" and not typo:
            continue
        p = k - 1
        while p >= 0 and words[p].lower() in _ADV:
            p -= 1
        w = words[p].lower() if p >= 0 else ""
        if w in ("am", "are") and p >= 1:
            w = words[p - 1].lower()
        n += w in ("i", "we", "l", "i'm", "we're", "im")  # l: 아이들이 I를 l로 쓴다
    return n


def _unglue(w: str) -> str:
    """I를 붙여 쓴 부정어에서 I 떼기: "Idisagree" "idont" -> "disagree" "dont" (2026-12-09 배치 "Idisagree" ->
    "I disagree"를 부정어 추가로 오판). 다른 말은 그대로"""
    rest = w[1:]
    if w[:1] in "Ii" and len(rest) >= 3 and (rest.lower() in NEGATIONS or rest.lower().endswith("n't") or _against(rest)):
        return rest
    return w


# 아이들이 잘못 쓴 부정 축약형도 부정어로 센다 (2026-12-16 Gemma 다시 돌리기에서 되돌려진 맞는 교정:
# "do nt" "does't" "didnot" "cant't" "could;nt" -> 모델이 not / doesn't로 고치면 부정어가 늘었다고 되돌렸다)
_NEG_GLUED = {"dont", "doesnt", "didnt", "isnt", "arent", "wasnt", "werent", "havent", "hasnt", "hadnt", "couldnt",
              "wouldnt", "shouldnt", "cant", "wont", "dosent", "dosnt", "doesent", "didint", "donot", "doesnot",
              "didnot", "isnot", "arenot", "wasnot", "werenot", "cannt", "nt",
              # 't가 잘린 것 ("my team didn'" -> 토큰 "didn"): 영어 낱말이 아니라서 넣는다. "don"(이름) "haven"(낱말)은 뺀다
              "didn", "doesn", "couldn", "wouldn", "shouldn", "isn", "wasn", "weren", "aren", "hasn", "hadn"}
# n 없이 't만 붙인 것은 앞이 조동사일 때만 부정어다 ("does't" "should't" "dont't" "cant't").
# "I't"(It 오타)를 부정어로 세면 모델이 맞게 지운 것을 되돌린다 (모델 출력 확인)
_AUX_T = {"do", "does", "did", "dose", "doe", "dos", "should", "shoud", "could", "coud", "would", "woud", "is", "was",
          "are", "were", "ca", "can", "cant", "dont", "have", "has", "had", "must", "wo", "need"}


_AUX_S = {"could", "would", "should", "does", "did", "is", "was", "were", "are", "has", "have", "had", "ca", "wo"}


_COMMON_LONG = None
# not으로 시작하지만 부정어가 아닌 영어 낱말 (변화형은 앞부분으로 본다: notebooks, notifications)
_NOT_STEMS = ("notebook", "notion", "notif", "notat", "notch", "noted", "notary", "notori", "nothing", "notic",
              "notab", "notwithstanding", "notting")


def _glued_not(w: str) -> str | None:
    """not / non을 뒷말에 붙여 쓴 것 ("notvaluabl" -> "valuabl", "nongovernmental" -> "governmental"): 흔한 단어
    (nothing, notice, nonsense)가 아니고 뒷말이 흔한 단어이거나 그 철자 틀린 것일 때 뒷말.
    세지 않으면 "notvaluabl" -> "not valuable", "nongovernmental" -> "non-governmental"이 부정어 추가로 막힌다 (2026-12-22)"""
    global _COMMON_LONG
    lw = w.lower()
    rest = lw[3:]
    if not lw.startswith(("not", "non")) or len(rest) < 4 or not rest.isalpha() or lw in _COMMON or \
            lw.startswith(_NOT_STEMS):
        return None
    if _COMMON_LONG is None:
        _COMMON_LONG = [x for x in _COMMON if len(x) >= 4]
    if any(x.startswith(lw[:3]) for x in get_close_matches(lw, _COMMON_LONG, n=3, cutoff=0.85)):
        return None  # not/non으로 시작하는 흔한 낱말의 철자 틀린 것 ("notiable" = notable)
    if rest in _COMMON:
        return rest
    return rest if get_close_matches(rest, _COMMON_LONG, n=1, cutoff=0.85) else None


def not_word_typo(a: str, b: str) -> bool:
    """a -> b가 not/non으로 시작하는 한 낱말의 철자 고치기인지 ("notfications" -> "notifications"가 not + fications로
    읽혀 부정어 사라짐으로 막혔다, 2026-12-29 배치). 뒷말이 멀쩡한 낱말이면 붙여 쓴 부정어로 보고 예외로 두지 않는다"""
    la, lb = a.lower(), b.lower()
    rest = _glued_not(a)
    return rest is not None and rest not in _COMMON and lb.isalpha() and lb[:3] == la[:3] and len(lb) >= 7 and \
        not _is_neg(b) and SequenceMatcher(None, la, lb).ratio() >= 0.9


# 조동사·be동사에 not을 붙여 쓴 것 ("shouldnot" "willnot" "havenot", 2026-12-28 배치). donot류는 _NEG_GLUED에 있다
_AUX_NOT = re.compile(r"(?:shoul?d|coul?d|woul?d|will|must|might|may|shall|have|has|had|need|do|does|did|is|are|was|were)not")


# 부정 축약형을 뒷말에 붙여 쓴 것 (2026-12-29 배치: "doesn'thave" "aren'alive" -> "doesn't have" "aren't alive"가
# 부정어 추가로 막혔다). 아이 글에는 can/won/don으로 시작하는 다른 말(candy, Wonju, donut)이 많아서 좁게 본다:
#   - 아포스트로피와 t가 있으면 뒷말을 가리지 않는다 ("don'tlike"). t가 빠졌으면 뒷말이 흔한 낱말일 때만 ("don'have")
#   - 아포스트로피가 없으면 n't 꼴이 다른 말과 안 헷갈리는 것만, 뒷말이 흔한 낱말일 때만 ("shouldntallow". cant·wont는 뺀다)
_NT_GLUED = re.compile(rf"({_NT_BASES})'([a-z]+)")
_NT_GLUED_BARE = re.compile(r"(?:do|does|did|is|are|was|were|have|has|had|could|would|should|must|need)nt([a-z]{3,})")


def _glued_nt(w: str) -> str | None:
    """부정 축약형에 붙은 뒷말 ("doesn'thave" -> "have"), 아니면 None"""
    lw = re.sub(r"[’`´]", "'", w.lower())
    m = _NT_GLUED.fullmatch(lw)
    if m:
        rest = m[2]
        if len(rest) > 1 and rest[0] == "t" and (rest[1:] in _COMMON or rest not in _COMMON):
            return rest[1:]  # "aren'table" -> able. "don'think"은 t가 빠진 think
        return rest if len(rest) > 1 and rest in _COMMON else None
    m = _NT_GLUED_BARE.fullmatch(lw)
    return m[1] if m and lw not in _COMMON and m[1] in _COMMON else None


def _without_typo(lw: str) -> bool:
    """without을 잘못 친 것 ("wihtout"). 다른 흔한 낱말에 더 가까우면 그 낱말의 오타다
    ("thougt" -> "thought"가 부정어 사라짐으로 막혔다, 2026-12-28 배치)"""
    if len(lw) < 6 or lw in _COMMON or not _close(lw, "without"):
        return False
    near = get_close_matches(lw, _COMMON, n=1, cutoff=0.8)
    return not near or SequenceMatcher(None, lw, near[0]).ratio() <= SequenceMatcher(None, lw, "without").ratio()


def _is_neg(w: str) -> bool:
    w = _unglue(w)
    lw = w.lower().replace("’", "'")
    # non: "not competive" -> "non-competitive" (2026-12-22 배치). 낱말로 떨어진 non은 부정 접두어로만 쓴다
    # without 오타 ("Wihtout", 2026-12-22 배치): 흔한 단어가 아니면 양쪽 다 부정어로 센다 ("Wihtout" -> "With"도 걸리게)
    return lw in NEGATIONS or lw == "non" or lw.endswith("n't") or lw in _NEG_GLUED or _against(w) or \
        _glued_not(w) is not None or _glued_nt(w) is not None or _without_typo(lw) or _AUX_NOT.fullmatch(lw) is not None or \
        lw.endswith("'t") and re.sub(r"n?'t$", "", lw) in _AUX_T or \
        lw.endswith("n's") and lw[:-3] in _AUX_S  # "couldn's" (t를 s로 침, 2026-12-16 개발셋)


# 부정어가 꾸미는 말을 찾을 때 건너뛰는 말 (조동사·be동사·관사·부사)
_NEG_SKIP = {"be", "is", "are", "am", "was", "were", "been", "being", "do", "does", "did", "to", "a", "an", "the",
             "any", "can", "could", "will", "would", "should", "must", "may", "might", "shall", "ever", "even",
             "always", "only", "just", "yet", "too", "at", "all", "quite"} | _ADV
_AUX = {"is", "are", "am", "was", "were", "be", "do", "does", "did", "can", "could", "will", "would", "should", "must",
        "may", "might", "have", "has", "had"}
_NEG_SELF = {"nothing", "nobody", "none", "nowhere", "neither", "nor"}  # 스스로 대상인 부정어


def _neg_head(words: list[str], k: int) -> str | None:
    """words[k] 부정어가 꾸미는 말: 뒤의 첫 낱말 (건너뛸 말·다른 부정어 빼고). disagree는 agree,
    no one / nothing처럼 스스로 대상인 것은 그 말. 문장부호에 닿으면 None"""
    w = _unglue(words[k]).lower()
    if _against(w):
        return "agree"
    if w in _NEG_SELF:
        return w
    if w == "no" and k + 1 < len(words) and words[k + 1].lower() in ("one", "body", "thing", "where"):
        return "no" + words[k + 1].lower()
    if _glued_not(w):
        return _glued_not(w)  # notvaluabl -> valuabl
    rest = words[k + 1:]
    if _glued_nt(w):
        rest = [_glued_nt(w)] + rest  # doesn'thave -> have
    if w == "non" and rest[:1] == ["-"]:
        rest = rest[1:]  # non-competitive -> competitive
    for x in rest:
        lx = x.lower()
        if not lx[:1].isalnum():
            return None
        if lx in _NEG_SKIP or _is_neg(x):
            continue
        return lx
    return None


def _neg(words: list[str]) -> int:
    # 반대 입장 단어도 부정어처럼 센다 (2026-11-30): 주제를 넘기자 모델이 "I agree" -> "I disagree",
    # "I believe" -> "I disagree"로 아이 입장을 바꿨다. "I don't agree" -> "I disagree"는 1 -> 1이라 통과
    return sum(map(_is_neg, words))


def _split_neg(ow: list[str], i: int, j: int, near: list[str]) -> int:
    """ow[i:j] 안에서 띄어 쓴 낱말의 앞 조각인 not/no/non 개수: 뒤 조각과 붙이면 교정문 근처(near)의 부정어 아닌
    한 낱말이 된다 ("turn off not if cations" -> "notifications", 2026-12-23 배치). 붙인 말과 철자가 거의 같아야 한다.
    뒤 조각에 3글자 넘는 흔한 낱말이 있으면 띄어 쓴 게 맞는 말이라 세지 않는다 ("not able" "not be able" -> "notable",
    "not worthy" -> "noteworthy", "no table"은 뜻이 바뀐다. 아이 글 58,000편에서 붙이면 비슷해지는 말 1,150개 대부분)"""
    targets = [t.lower() for t in near if t[:1].isalpha() and not _is_neg(t)]
    n = 0
    for k in range(i, j):
        if ow[k].lower() not in ("not", "no", "non"):
            continue
        for m in (2, 3, 4):
            parts = ow[k:k + m]
            if len(parts) < m or not all(x.isalpha() for x in parts):
                break
            if any(len(x) >= 3 and x.lower() in _COMMON for x in parts[1:]):
                break
            joined = "".join(parts).lower()
            if len(joined) < 7:  # "not in" -> "notion"
                continue
            if any(t[:3] == joined[:3] and len(t) >= 7 and SequenceMatcher(None, joined, t).ratio() >= 0.9
                   for t in targets):
                n += 1
                break
    return n


def _with_out(words: list[str], i: int, j: int) -> int:
    """words[i:j] 안에서 with 바로 뒤의 out 개수 = 띄어 쓴 without ("They will do nothing with out AI" -> "without",
    2026-12-22 배치). with가 수정 밖(같은 구간)에 있어도 센다: "with out AI" -> "with AI"는 out만 지운다"""
    return sum(words[k].lower() == "out" and k > 0 and words[k - 1].lower() == "with" for k in range(i, j))


# 평가하는 말: 원문 문장에 없던 것을 넣으면 내용(입장)을 지어낸 것 (2026-12-02 배치 "... progress is important")
EVALUATIVE = (_GOOD - {"well"}) | _BAD | {"important", "unimportant", "significant", "necessary", "unnecessary",
                                         "essential", "valuable", "right", "wrong", "fair", "unfair", "great",
                                         "terrible"}


def _same_stem(a: str, b: str) -> bool:
    """같은 말의 다른 꼴 (harm -> harmful, benefit -> beneficial, importance -> important, worried -> worry).
    짧은 쪽에서 끝 3글자까지만 달라도 된다 ("important"와 "impossible"은 앞 4글자만 같아서 다른 말)"""
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    short = min(len(a), len(b))
    return n >= 4 and n >= short - 3 or n == short >= 3


_DET = {"the", "a", "an", "its", "their", "our", "his", "her", "any", "some"}


def _than_pol(words: list[str]) -> int:
    """"than (the) good/harm/benefits" 개수 (관사·소유격은 건너뛴다).
    then을 than으로 잘못 쓴 것("And than the disadvantages ...")은 세지 않는다"""
    n = 0
    for k, w in enumerate(words):
        if w == "than" and k > 0 and words[k - 1] not in ("and", "but", "so", ",", "."):
            j = k + 1
            while j < len(words) and words[j] in _DET:
                j += 1
            n += j < len(words) and _pol(words[j]) is not None
    return n


def _contrasts(words: list[str]) -> list[tuple[list[str], list[str]]]:
    """비교·선택하는 두 쪽 (A 쪽 내용어, B 쪽 내용어): "A rather than B", "A than B", "A instead of B", "A over B".
    비교어 앞뒤로 내용어를 2개까지 (기능어는 건너뛰고, 문장부호에서 멈춤): "like cats more than dogs" -> ([cats, like],
    [dogs]), "elite sports over community sports" -> ([sports, elite], [community, sports])"""
    def side(rng):
        got = []
        for j in rng:
            w = words[j]
            if w == "-":  # e-books
                continue
            if not w[:1].isalnum() or len(got) == 3:
                break
            if w not in _FUNCTION and not w[:1].isdigit():
                got.append(w)
        return got

    out = []
    for k, w in enumerate(words):
        if w == "then" and k > 0 and _comparative(words[k - 1]):
            w = "than"  # 아이들이 than을 then으로 쓴다 ("AI pets are better then real pets", 2026-12-10 배치)
        if w == "than" or w == "over":
            a = k - 1 - (k >= 2 and w == "than" and words[k - 1] == "rather")
            b = k + 1
        elif w == "instead" and k + 1 < len(words) and words[k + 1] == "of":
            a, b = k - 1, k + 2
        else:
            continue
        x, y = side(range(a, -1, -1)), side(range(b, len(words)))
        if x and y:
            out.append((x, y))
    return out


_NOT_COMPARATIVE = {"after", "never", "ever", "over", "under", "together", "remember", "however", "whether", "either",
                    "neither", "later", "water", "number", "computer", "teacher", "player", "paper", "power", "danger",
                    "answer", "summer", "winter", "dinner", "sister", "brother", "mother", "father", "her", "per",
                    "matter", "letter", "order", "enter", "wonder", "consider", "offer", "suffer"}


def _comparative(w: str) -> bool:
    """then 앞이 비교하는 말이면 than을 잘못 쓴 것 (better then, more then, rather then, other then, bigger then)"""
    lw = w.lower()
    return lw in ("more", "less", "rather", "other", "better", "worse", "fewer") or \
        len(lw) > 4 and lw.endswith("er") and lw not in _NOT_COMPARATIVE and lw in _COMMON


def _swapped(o_pairs: list, c_pairs: list) -> bool:
    """원문에서 A 쪽에만 있던 말과 B 쪽에만 있던 말이 첨삭에서 서로 반대쪽으로 갔나
    ("born rather than made" -> "made rather than born"). 철자 고친 것은 같은 말로 본다"""
    def has(ws, x):
        return any(x == y or _close(x, y) or _same_stem(x, y) for y in ws)
    for oa, ob in o_pairs:
        a_only = [x for x in oa if not has(ob, x)]
        b_only = [x for x in ob if not has(oa, x)]

        def flipped(ca, cb):
            return any(has(cb, x) and not has(ca, x) for x in a_only) and \
                any(has(ca, x) and not has(cb, x) for x in b_only)
        # 원래 방향 비교가 첨삭의 다른 비교로 남아 있으면 엇갈려 짝지은 것이다
        # ("AI can perform better humans ... a human is better than AI" -> "better than humans ... better than AI")
        for i, (ca, cb) in enumerate(c_pairs):
            if flipped(ca, cb) and not any(flipped(y, x) for j, (x, y) in enumerate(c_pairs) if j != i):
                return True
    return False


def _ngrams(words: list[str], n: int = 3) -> list[tuple]:
    return [tuple(words[k:k + n]) for k in range(len(words) - n + 1)]


def _sentence_ids(toks: list[tuple[str, int]], text: str) -> list[int]:
    """토큰마다 몇 번째 문장인지. 마침표류 뒤나 줄바꿈에서 문장이 끝난다"""
    ids, sid = [], 0
    for k, (t, pos) in enumerate(toks):
        if k > 0:
            prev_t, prev_pos = toks[k - 1]
            gap = text[prev_pos + len(prev_t):pos]
            # 닫는 괄호는 앞 문장에 붙인다 ("[한글 번역.]"의 "]"가 다음 문장으로 가면 되돌릴 때 빠진다)
            if prev_t in _SENT_END and t not in _SENT_END and t not in (")", "]") or "\n" in gap or \
                    prev_t in (")", "]") and k >= 2 and toks[k - 2][0] in _SENT_END and t not in (")", "]"):
                sid += 1
        ids.append(sid)
    return ids


_QUOTES = set("\"'“”‘’`´")
# name도 문장째: 모델이 "지우기 + 넣기" 두 덩어리로 바꾼 경우 하나만 되돌리면 글이 중복된다
SENTENCE_RULES = ("negation", "added_words", "deleted_words", "name", "korean", "number")
MAX_ADDED = 1    # 문장에 없던 내용어 2개 이상 덧붙이면 되돌림 ("the difference was clear")
MAX_DELETED = 2  # 문장에서 내용어 3개 이상 사라지면 되돌림
KOREAN_SENTENCE = 3  # 한 수정에서 한글 어절이 이만큼 사라지면 한글 문장으로 보고 문장째 되돌림
# 내용어 개수에서 빼는 기능어 (관사·전치사·대명사·조동사 등은 문법 교정으로 넣고 빼는 게 정상)
_FUNCTION = set("""a an the this that these those it its they them their he him his she her we us our you your
i me my mine to of in on at for with by from about as into onto than then so and or but if because when
while is are was were be been being am do does did have has had will would can could should may might must
not no also there here what which who whom whose how why where very too just more most much many some any
all each other another one ones such own same up out over""".split()) | {"cannot"}  # "can not" -> "cannot"
DEBATE_TERMS = {"poi"}  # 대문자로 쓰면 고치지 않는 디베이트 용어 (흔한 단어 목록에 있어 이름 규칙이 못 지키는 것만)
NUMBER_WORDS = {w: str(n) for n, w in enumerate("zero one two three four five six seven eight nine ten".split())}
# 수 낱말 (number 규칙). 어느 주제에나 같은 영어 수 낱말
_UNITS = {w: n for n, w in enumerate("""zero one two three four five six seven eight nine ten eleven twelve thirteen
fourteen fifteen sixteen seventeen eighteen nineteen""".split())}
_TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
# 서수도 같은 수로 센다 ("19 century" -> "19th century", "twenty fifth" -> "25th", "3." -> "Third,")
_ORD = {w: n for n, w in enumerate("""zeroth first second third fourth fifth sixth seventh eighth ninth tenth eleventh
twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth""".split())}
_ORD |= {w + "ly": n for w, n in _ORD.items()}  # firstly, secondly
_ORD |= {w: 10 * n for n, w in enumerate("twentieth thirtieth fortieth fiftieth sixtieth seventieth eightieth ninetieth"
                                          .split(), 2)}
_SCALES = {"hundred": 100, "thousand": 1000, "million": 10 ** 6, "billion": 10 ** 9}
_SCALES |= {w + "s": n for w, n in _SCALES.items()}  # "ten millions of people" -> "ten million people"
# 대문자로 쓴 달 이름은 그 달 숫자로 센다 ("on 12. 27" -> "on December 27"). may는 옆이 숫자일 때만 ("May be" = maybe)
_MONTHS = {m: n for n, ms in enumerate("""jan,january feb,february mar,march apr,april may jun,june jul,july
aug,august sep,sept,september oct,october nov,november dec,december""".split(), 1) for m in ms.split(",")}
_DIGIT = re.compile(r"(\d+)(?:st|nd|rd|th|s)?")  # 19th, 1990s


_NUM_TYPOS = {"fourty": "forty", "fourtieth": "fortieth", "ninty": "ninety"}  # 흔한 수 낱말 철자 실수


def _num_word(lw: str) -> str | None:
    """수 낱말. 철자 비슷한 말로 넓히면 Threfore(three), thier(third), reight(eight)가 걸려서 흔한 실수만 본다"""
    lw = _NUM_TYPOS.get(lw, lw)
    return lw if lw in _UNITS or lw in _TENS or lw in _ORD else None


def _numbers(words: list[str], glued: bool = False) -> list[str]:
    """낱말들 속 수의 값: 숫자 (3,000 / 3000 / 3.5 / 19th / 1990s), 수 낱말 (three, twenty-five, two hundred,
    a hundred, ten millions, fourty), 서수 낱말 (third, twenty fifth, secondly), 대문자 달 이름 (December = 12).
    글자에 붙은 숫자(Alth0ugh, Because6it, 3lesons)는 오타가 많아 뺀다 (glued: 첨삭 쪽은 센다, "2 M" -> "2M").
    과제 양식 칸 번호 "<<2"도 뺀다. 1은 뺀다 (one -> a, no one, one of, first)"""
    out: list[int | float] = []
    run = None  # 이어지는 수 낱말: [앞 큰 단위까지 합, 지금 덩어리]

    def end():
        nonlocal run
        if run is not None:
            out.append(run[0] + run[1])
            run = None

    def digit(t):
        return bool(_DIGIT.fullmatch(t))
    k = 0
    while k < len(words):
        lw = re.sub(r"['’`´]s$", "", words[k].lower())  # 소유격 2025's
        nxt = words[k + 1].lower() if k + 1 < len(words) else ""
        nw = _num_word(lw)
        if nw in _UNITS or nw in _TENS or nw in _ORD:
            if run is None:
                run = [0, 0]
            elif run[1] % 100 and (nw in _TENS or run[1] % 10):  # "three four"는 수 두 개
                end()
                run = [0, 0]
            run[1] += _UNITS.get(nw, 0) + _TENS.get(nw, 0) + _ORD.get(nw, 0)
            if nw in _ORD:
                end()  # 서수는 끝 말 (twenty fifth)
        elif lw in _SCALES:
            if run is None:
                run = [0, 1]  # "a hundred", "hundred"
            if lw.startswith("hundred"):
                run[1] *= 100
            else:
                run[0] += run[1] * _SCALES[lw]
                run[1] = 0
        elif lw in ("-", "and") and run is not None and _num_word(nxt):
            pass  # twenty-five, two hundred and five
        else:
            end()
            if words[k][:1].isupper() and lw in _MONTHS and \
                    (lw != "may" or digit(nxt) or k > 0 and digit(words[k - 1].lower())):
                out.append(_MONTHS[lw])
            elif re.fullmatch(r"\d+", lw) and k > 0 and (words[k - 1] == "<" or words[k - 1] == ";" and k > 1
                                                          and words[k - 2].lower() == "lt"):
                pass  # 양식 칸 번호 "<<2", "&lt;&lt;2"
            elif re.fullmatch(r"\d+", lw):
                num = lw
                while k + 2 < len(words) and words[k + 1] == "," and re.fullmatch(r"\d{3}", words[k + 2]):
                    num += words[k + 2]
                    k += 2
                if k + 2 < len(words) and words[k + 1] == "." and re.fullmatch(r"\d+", words[k + 2]):
                    out.append(float(num + "." + words[k + 2]))
                    k += 2
                else:
                    out.append(int(num))
            elif digit(lw):
                out.append(int(_DIGIT.fullmatch(lw).group(1)))
            elif glued:
                out += [int(x) for x in re.findall(r"\d+", lw)]
        k += 1
    end()
    return [str(x) for x in out if x != 1]


_COMMON = {w for w in (Path(__file__).with_name("common_words.txt").read_text(encoding="utf-8").split())
           if not w.startswith("#")}
_COMMON_DIS = [x for x in _COMMON if x.startswith("dis") and not x.startswith("disagree")]
COMMON_WORDS = _COMMON  # suggest_guard에서도 쓴다 (철자 제안 확인)
_TEMPLATE = set("([<{")
# 대문자로 쓰지만 이름이 아닌 말 (지어낸 이름 검사에서 통과): 달, 요일, 호칭, 방위 (korea -> South Korea)
_NOT_NAMES = set("""january february march april may june july august september october november december
monday tuesday wednesday thursday friday saturday sunday mr mrs ms dr jr sr st south north east west""".split())
# 나라 이름과 그 나라 말·사람 (철자가 닮지 않은 것만. China/Chinese, Korea/Korean은 _same_stem이 잡는다).
# 이름 규칙에서 서로 바꾸는 것은 이름을 바꾼 게 아니다 (2026-12-22 배치 "when French was in great danger" -> "France")
_NATION = {frozenset(p.split("/")) for p in """france/french spain/spanish netherlands/dutch switzerland/swiss
wales/welsh scotland/scottish ireland/irish denmark/danish finland/finnish poland/polish
philippines/filipino""".split()}
# 아포스트로피 없이 쓴 축약형 (Im -> I'm)
_NO_APOS = {"im", "ive", "id", "ill", "youre", "theyre", "hes", "shes", "thats", "whats", "lets", "its"} | NEGATIONS


def _qfam(t: str) -> str:
    """따옴표 종류: 큰따옴표 / 작은따옴표"""
    return '"' if t in '"“”' else "'"


def _para_ids(toks: list[tuple[str, int]], text: str) -> list[int]:
    """토큰마다 몇 번째 줄(문단)인지"""
    ids, p = [], 0
    for k, (t, pos) in enumerate(toks):
        if k > 0 and "\n" in text[toks[k - 1][1] + len(toks[k - 1][0]):pos]:
            p += 1
        ids.append(p)
    return ids


def _quote_tokens(toks, text) -> list[int]:
    """따옴표 토큰 위치. 소유격 아포스트로피(students' / patients')는 뺀다"""
    out = []
    for k, (t, pos) in enumerate(toks):
        if t and all(ch in _QUOTES for ch in t):
            if t == "'" and k > 0 and toks[k - 1][0].lower().endswith("s") and \
                    toks[k - 1][1] + len(toks[k - 1][0]) == pos:
                continue
            # 단어 안에 양쪽이 붙은 ` ´ 는 따옴표가 아니라 잘못 친 글자 ("Nobel prize-`centered", 12-17 배치)
            if text[pos:pos + len(t)] in ("`", "´") and 0 < k < len(toks) - 1 \
                    and (toks[k - 1][0][-1:].isalpha() or toks[k - 1][0] == "-") and toks[k - 1][1] + len(toks[k - 1][0]) == pos \
                    and toks[k + 1][1] == pos + len(t) and toks[k + 1][0][:1].isalpha():
                continue
            out.append(k)
    return out


def _close(a: str, b: str) -> bool:
    """철자 고치기 정도로 비슷한가 (Japen -> Japan, Tje -> The, Space X -> SpaceX)"""
    a, b = a.lower(), b.lower()
    if SequenceMatcher(None, a, b).ratio() >= 0.75 or sorted(a) == sorted(b):
        return True  # 철자, 글자 순서(GSP -> GPS)
    return len(a) == len(b) and sum(x != y for x, y in zip(a, b)) <= 1


def _content(words) -> list[str]:
    return [w.lower() for w in words if w[:1].isalpha() and w.lower() not in _FUNCTION]


_COPULA = {"is", "are", "was", "were", "be", "been", "being", "am", "isn't", "aren't", "wasn't", "weren't"}
_PRED_ADV = {"very", "so", "really", "more", "most", "less", "least", "not", "too", "also", "quite", "much", "even",
             "still", "always", "never", "extremely", "pretty"}


def _op_reasons(o, c, oq, cq, i1, i2, j1, j2, sent, o_words, c_words, o_sentence: str = "",
                c_sentence: list[str] | None = None, c_start: frozenset = frozenset()) -> list[str]:
    """o_words / c_words: 이 수정이 속한 문장의 원문 / 첨삭 단어 집합 (소문자), o_sentence: 원문 문장,
    c_sentence: 첨삭 문장 단어 (순서대로), c_start: 첨삭 글에서 문장(줄) 첫 단어 위치"""
    ow, cw = [t for t, _ in o], [t for t, _ in c]
    old, new = ow[i1:i2], cw[j1:j2]
    why = []
    # 덧붙이기: 원문 문장에 없던 내용어를 한 곳에 MAX_ADDED개 넘게, 또는 [ ] ( ) 설명을 새로 넣음
    def is_new(w):
        """철자 고치기(cumputer -> computer), 띄어쓰기(hardwork -> hard work), 활용(worried -> worry),
        숫자를 글자로(5 -> five)는 새 내용이 아니다"""
        return w not in o_words and NUMBER_WORDS.get(w) not in o_words and \
            not any(w in x or _close(w, x) or _same_stem(w, x) for x in o_words if len(x) > 2)
    added = [w for w in _content(new) if is_new(w)]
    # 한글 단어를 영어로 옮긴 것 (세월호 -> Sewol, 연합뉴스 -> Yonhap News)은 덧붙이기가 아니다:
    # 문장의 한글 단어 수만큼은 새 영어 단어로 치지 않는다
    hangul_n = sum(bool(_HANGUL.match(x)) for x in o_words)
    if any(_HANGUL.match(w) for w in old):
        added = []
    elif hangul_n:
        added = added[2 * hangul_n:]
    # 새 절: 원문 문장에 없던 접속사 + 원문에 없던 내용어. 아이 말을 접속사로 정리하는 교정
    # ("people eat only vegetables then they feel bad" -> "... feel bad when they eat only vegetables")는 통과
    def conj_in_original(w):  # "becauseif"처럼 붙여 쓴 것도 원문에 있는 걸로 본다
        return any(x == w or x.startswith(w) or x.endswith(w) for x in o_words)
    new_clause = (len(new) - len(old) >= MIN_CLAUSE and added and
                  any(w.lower() in CLAUSE_CONJ and not conj_in_original(w.lower()) for w in new))
    # 평가하는 말을 새로 넣음. 같은 말의 다른 꼴(harm -> harmful)과 철자 고치기는 통과:
    # 철자는 조금 느슨하게 본다 ("nessessery" -> "necessary", "worth" -> "worse", "more bad" -> "worse")
    def respelled(w, x):
        return _same_stem(w, x) or SequenceMatcher(None, w, x).ratio() >= 0.6 or _pol(w) and _pol(w) == _pol(x)
    # 원문 문장에 이미 있는 평가 단어라도 "is/are + 평가 단어" 서술어를 새로 만들면 지어낸 것이다 (2026-12-07):
    # "The next important reason is that smartphone." -> "... smartphones are important."가 important가 이미 있어서 통과했다.
    # 개수는 철자 고치기·같은 쪽 말까지 한 무리로 센다 ("imporyant" -> "important", "more good" -> "better",
    # "she is danger" -> "she was dangerous"는 늘어난 게 아니다). 서술어 자리만 본다 ("the right to vote" 같은 명사는 통과)
    o_list = [w.lower() for w in o_sentence.split()]
    c_list = [w.lower() for w in c_sentence] if c_sentence is not None else None

    def grew(w):
        def same(x):
            # 철자 기준은 respelled(0.6)보다 엄격하게: between이 better로 세어졌다
            return bool(x == w or len(x) >= 2 and (_same_stem(w, x) or _close(w, x) or _pol(w) and _pol(w) == _pol(x)))
        return sum(map(same, c_list)) > sum(map(same, o_list))

    def predicate(w):
        """첨삭에 넣은 w 앞이 be동사 (부사는 건너뛴다): are important / is more important / it's important"""
        for k in range(j1, j2):
            if cw[k].lower() != w:
                continue
            p = k - 1
            while p >= 0 and cw[p].lower() in _PRED_ADV:
                p -= 1
            if p >= 0 and (cw[p].lower() in _COPULA or cw[p].lower().endswith(("'s", "’s"))):
                return True
        return False
    new_eval = [w for w in _content(new) if w in EVALUATIVE and (
        w not in o_words and not any(respelled(w, x) for x in o_words if len(x) >= 2)  # "bd" -> "bad"
        or c_list is not None and w in o_words and predicate(w) and grew(w))]
    if len(added) > MAX_ADDED or new_clause or new_eval or \
            any(w in ("[", "(") for w in new) and not any(w in ("[", "(") for w in old):
        why.append("added_words")
    # 지우기: 첨삭 문장에서 아예 사라진 내용어가 MAX_DELETED개 넘음 (반복된 말 지우기, 어순 바꾸기는 통과)
    # (한글 단어가 영어로 옮겨져 사라진 것은 삭제로 치지 않는다)
    if len([w for w in _content(old) if not _HANGUL.match(w) and w not in c_words
            and not any(w in x or _close(w, x) for x in c_words if len(x) > 2)]) > MAX_DELETED:
        why.append("deleted_words")
    # 따옴표: 따로 떨어진 따옴표 토큰을 넣거나 빼거나 바꾸고, 나머지 단어는 (대소문자 빼고) 그대로
    q_old = [k for k in range(i1, i2) if k in oq]
    q_new = [k for k in range(j1, j2) if k in cq]
    if q_old or q_new:
        rest_old = [ow[k].lower() for k in range(i1, i2) if k not in oq]
        rest_new = [cw[k].lower() for k in range(j1, j2) if k not in cq]
        if rest_old == rest_new:
            why.append("quote")
    # 한글을 지우거나 바꿈: 반 이름("in 티카 AT" -> "in Class AT"), 단어("호날두" -> "Ronaldo"), 한글 번역 문장 전부.
    # 2026-11-26에는 이름 자리 밖의 한글 단어는 영어로 바꿔도 됐지만, 2026-11-30 사용자 결정으로 한글은 모두 그대로 둔다.
    # 한글 단어 하나("호날두" -> "Ronaldo")는 그 수정만 되돌린다 (문장째 되돌리면 같은 문장의 영어 교정까지 잃는다).
    # 한글 문장(번역 "[나는 ... 생각한다.]")을 지우거나 문장 경계를 넘는 수정은 문장째 되돌린다:
    # 모델이 한글을 지우고 그 뜻을 옆 영어 문장에 옮겨 넣기 때문이다 (2026-11-30 id 10666311).
    lost = [k for k in range(i1, i2) if _HANGUL.match(ow[k]) and ow[k] not in new]
    if lost:
        multi_sent = len({sent[k] for k in range(i1, i2)}) > 1
        why.append("korean" if len(lost) >= KOREAN_SENTENCE or multi_sent else "korean_word")
    # 디베이트 용어 (POI = Point of Information): 흔한 단어 목록에 "poi"가 있어서 이름 규칙이 못 지킨다.
    # 줄 맨 앞("POI: ...")에도 쓰니 자리와 상관없이, 대문자로 쓴 것을 지우거나 다른 말로 바꾸면 되돌린다 (2026-12-02)
    def caps(x):  # "POI", "POIs"
        return x.rstrip("s").isupper()
    if any(caps(w) and w.lower().rstrip("s") in DEBATE_TERMS and  # POI -> POIs(복수)는 통과
           not any(caps(x) and x.lower().rstrip("s") == w.lower().rstrip("s") for x in new) for w in old):
        why.append("name")
    # 이름: 문장 중간의 대문자 단어 중 흔한 단어가 아닌 것을, 철자가 비슷하지 않은 말로 바꾸거나 지움
    # (괄호 안 과제 양식 "(Reason)", "[Job]"을 지우는 건 괜찮다)
    if not any(w in _TEMPLATE for w in old):
        for k in range(i1, i2):
            w = ow[k]
            if not w[:1].isupper() or w in ("I", "A") or k == 0 or sent[k - 1] != sent[k]:
                continue
            bare = w.lower().replace("’", "'")
            if bare.split("'")[0] in _COMMON or bare in _NO_APOS or any(ch.isdigit() for ch in w):
                continue  # 흔한 단어(It's, I'm 포함), 숫자 섞인 말(Agust7th)
            if w == "Ii" and "I" in new:
                continue  # I를 잘못 친 것 (2026-12-09 배치 "Ii disagree" -> "I disagree"). 로마 숫자 II는 그대로 지킨다
            if w == "II" and "I" in new and _ii_is_i(ow, k):
                continue  # "In conclusion, II disagree" -> "I disagree" (2026-12-10 배치)
            if any(_close(w, x) for x in new) or _close("".join(old), "".join(new)):
                continue
            if any(frozenset((bare, x.lower())) in _NATION for x in new):
                continue  # French -> France
            # 하이픈·&만 넣음 ("QnA" -> "Q&A", "WiFi" -> "Wi-Fi"): 글자가 그대로 새 말에 있다
            lw = re.sub(r"[^a-z0-9]", "", bare)
            if len(lw) >= 3 and any(
                    re.sub(r"[^a-z0-9]", "", "".join(new[a:b]).lower().replace("&", r)) == lw
                    for a in range(len(new)) for b in range(a + 3, min(a + 6, len(new)) + 1, 2)
                    if all(new[t] in "-&" for t in range(a + 1, b, 2)) for r in ("", "n", "and")):
                continue
            why.append("name")
            break
    # 지어낸 고유명사: 원문 어디에도 없고 흔한 단어도 아닌 대문자 말을 새로 넣음 (2026-12-11 배치 id 10671389:
    # 소문자로 쓴 이름 줄 "leo AT km hoon" -> "Leo at K-Hoon"). 위 규칙은 원문의 대문자 말만 보고, km은 흔한 단어라 못 잡았다.
    # 통과: 대소문자만(minyoung -> Minyoung, 정렬에서 같은 말), 띄어쓰기·하이픈만(super man -> Superman, kpop -> K-pop),
    # 원문 말의 철자 고치기(villans -> Villains, chrismas -> Christmas), 흔한 단어, 한글 (korean_word가 따로 본다)
    # 문장 첫머리는 보지 않는다 (However, Consequently, Hello는 흔한 단어 목록에 없다: 목록은 소문자로 쓴 말만 모았다).
    # 복수·소유격은 원형으로 (TV -> TVs, AI -> AIs), 원문 글자에 그대로 든 말은 띄어 쓴 것 (koreahealthpages -> Korea Health Pages,
    # 415TWH -> 415 TWh), 달·요일·호칭은 이름이 아니다 (12.27 -> December 27, Mt/ -> Mr.)
    if "name" not in why:
        def letters(ws):
            return re.sub(r"[^a-z0-9]", "", "".join(ws).lower())
        if letters(old) != letters(new):
            o_all = {t.lower() for t, _ in o}
            o_text = letters(t for t, _ in o)

            def compound(j):
                """하이픈·&로 붙여 쓴 말 전체의 글자 (Wi-Fi -> wifi, Q&A -> qa, qna, qanda)"""
                a = b = j
                while a >= 2 and cw[a - 1] in "-&" and c[a - 2][1] + len(cw[a - 2]) == c[a - 1][1] == c[a][1] - 1:
                    a -= 2
                while b + 2 < len(cw) and cw[b + 1] in "-&" and c[b][1] + len(cw[b]) == c[b + 1][1] == c[b + 2][1] - 1:
                    b += 2
                if a == b:
                    return set()
                parts = [cw[k] for k in range(a, b + 1)]
                return {letters(p.replace("&", r) for p in parts) for r in ("", "n", "and")}
            for j in range(j1, j2):
                x = cw[j]
                lx = x.lower().replace("’", "'").split("'")[0]
                base = {lx, lx[:-1] if lx.endswith("s") else lx, lx[:-2] if lx.endswith("es") else lx}
                if j in c_start or not x[:1].isupper() or not x[:1].isalpha() or x in ("I", "A") or \
                        any(b in _COMMON or b in o_all or b in _NO_APOS or b in _NOT_NAMES for b in base) or \
                        len(lx) >= 3 and any(len(b) >= 3 and b in o_text for b in base):
                    continue
                # 하이픈·&만 넣은 말 (2026-12-22 배치 "block wifi" -> "Wi-Fi", "QnA" -> "Q&A")
                if any(len(w) >= 3 and w in o_text for w in compound(j)):
                    continue
                if any(frozenset((lx, w)) in _NATION for w in o_all):
                    continue  # French -> France
                # 한두 글자 말과는 비교하지 않는다 (K와 I가 "한 글자 차이"로 비슷하다고 나온다)
                # 숫자와 붙여 쓴 원문 말은 글자 부분과도 비교한다: 반 이름 "Nay2m" / "nevy3M" -> "Navy 2M" / "Navy 3M"
                # (2026-12-14 배치 id 10724680, 10722154: 통째로 비교하면 비슷하지 않아 문장째 되돌렸다)
                glued = {p for w in o_all if any(ch.isdigit() for ch in w) for p in re.findall(r"[a-z]+", w)}
                if any(_close(x, w) or _same_stem(lx, w) for w in o_all | glued if w[:1].isalpha() and len(w) > 2):
                    continue
                why.append("name")
                break
    return why


# I 뒤에 오는 말 (II를 I로 친 것인지 볼 때): 1인칭 동사·조동사·부사
_I_NEXT = {"am", "agree", "think", "believe", "feel", "will", "would", "can", "could", "should", "also", "really",
           "strongly", "totally", "like", "want", "hope", "have", "had", "was", "do", "did", "don't", "didn't",
           "can't", "won't", "tell", "know", "say", "said", "must", "need", "love", "always", "never", "just"}


def _ii_is_i(ow: list[str], k: int) -> bool:
    """ow[k] == "II"가 로마 숫자가 아니라 I를 두 번 친 것인가: 앞이 대문자 낱말(World War II, Elizabeth II)이나
    war가 아니고, 뒤가 I 다음에 오는 말(II disagree, II am, II think). "World war II has"는 지킨다"""
    prev = ow[k - 1] if k > 0 else ""
    nxt = ow[k + 1] if k + 1 < len(ow) else ""
    if prev[:1].isupper() and prev != "I" or prev.lower() == "war":
        return False
    return nxt.lower() in _I_NEXT or _is_neg(nxt) and _neg_head(ow, k + 1) == "agree"


def _line_groups(o: list[tuple[str, int]], text: str, sent: list[int]) -> list[list[int]]:
    """문장 번호 묶음: 줄 끝에 마침표류 없이 다음 줄이 소문자 낱말로 이어지면 한 묶음 (아이가 줄을 꺾어 쓴 문장)"""
    groups: list[list[int]] = []
    for k, (t, pos) in enumerate(o):
        if k and sent[k] == sent[k - 1]:
            continue
        if k and groups:
            pt, pp = o[k - 1]
            if "\n" in text[pp + len(pt):pos] and pt not in _SENT_END and t[:1].islower():
                groups[-1].append(sent[k])
                continue
        groups.append([sent[k]])
    return groups


# 결론 문장 첫머리 (아이 철자 포함: therefor, therfore, there fore)
_CONC_START = {"therefore", "thus", "hence"}
_CONC_TWO = {("in", "conclusion"), ("to", "sum"), ("to", "conclude"), ("in", "summary")}


def therefore_like(tokens: list[str]) -> bool:
    """문장 첫머리가 therefore거나 아이가 잘못 쓴 therefore인가 (입장 검사 stance.py도 쓴다).
    그대로 쓴 말(there, three, furthermore)은 아니다. 띄어 쓴 "there fore", 쉼표가 붙은 "there for,"는 맞다
    (아이 원문 58,434편 문장 첫머리: therefor 309, therfore 290, there for 119, there fore 106, terefore 12)"""
    ws = [w.lower() for w in tokens[:3]]
    if not ws or not ws[0][:1].isalpha():
        return False
    if ws[0] == "therefore" or ws[0] not in _COMMON and len(ws[0]) >= 6 and \
            SequenceMatcher(None, ws[0], "therefore").ratio() >= 0.8:
        return True
    return ws[:2] == ["there", "fore"] or ws[:3] == ["there", "for", ","]


def _conclusion(words: list[str]) -> bool:
    ws = [w.lower() for w in words if w[:1].isalpha()]
    if not ws:
        return False
    return ws[0] in _CONC_START or therefore_like(words) or tuple(ws[:2]) in _CONC_TWO


# 모의 주제 낱말에서 빼는 말 (입장·형식 낱말)
_META_WORDS = {"agree", "motion", "motions", "i", "l", "against", "think", "believe", "strongly", "debate", "topic",
               "house", "thbt", "thw", "opinion", "idea", "statement", "this", "today"}


def _motion_words(ow: list[str], sent: list[int]) -> set[str]:
    """첫 입장 문장(agree/disagree/motion이 있는 첫 문장, 앞 세 문장 안)에서 모의 주제 부분의 내용어:
    motion 뒤 (없으면 agree/disagree 뒤), 거기 내용어가 2개 안 되면 바로 다음 따옴표 문장.
    "I disagree with the motion, heroes are born." -> {heroes, born}"""
    by: dict[int, list[str]] = {}
    for k, w in enumerate(ow):
        by.setdefault(sent[k], []).append(w)
    ids = sorted(by)
    def words(ws):
        return {w for w in _content(ws) if w not in _META_WORDS and not _against(w) and len(w) >= 2}
    for n, s in enumerate(ids[:3]):
        ws = by[s]
        at = next((i for i, w in enumerate(ws) if w.lower() in ("motion", "motions")), None)
        if at is None:
            at = next((i for i, w in enumerate(ws) if w.lower() == "agree" or _is_neg(w) and _neg_head(ws, i) == "agree"),
                      None)
        if at is None:
            continue
        got = words(ws[at + 1:])
        if len(got) < 2 and n + 1 < len(ids) and by[ids[n + 1]][0] in _QUOTES:
            got |= words(by[ids[n + 1]])
        return got
    return set()


def _motion_replaced(c_seq, g, ops, owner, ow, cw, motion) -> bool:
    """결론 문장에서 모의 주제 낱말을 다른 말로 바꿈 ("therefor, heroes are born." -> "Therefore, heroes are made.",
    2026-12-10 배치 id 10711297). 아이 결론이 주제와 반대여도 고치지 않는다 (입장 검사가 개선 제안으로 알려 준다).
    철자 고치기·같은 말의 다른 꼴(phone -> smartphones)·좋다/나쁘다 같은 쪽 말(more good -> better)은 통과"""
    c_all = {w.lower() for t in g for w in c_seq.get(t, [])}
    def kin(a, b):  # vote -> voting은 e를 떼고 본다
        return a == b or a in b or b in a or _close(a, b) or _same_stem(a, b) or \
            _same_stem(a.rstrip("e"), b.rstrip("e")) or bool(_pol(a)) and _pol(a) == _pol(b)
    for (_, i1, i2, j1, j2), s in zip(ops, owner):
        if s not in g:
            continue
        old, new = _content(ow[i1:i2]), _content(cw[j1:j2])
        gone = [w for w in old if w in motion and w not in c_all and not any(kin(w, x) for x in new)]
        if gone and any(not any(kin(x, w) for w in old) for x in new):
            return True
    return False


def _sentence_labels(o: list[tuple[str, int]], text: str) -> set[int]:
    """문장마다 매긴 번호의 토큰 위치 ("1 These days, ... 2 However, some ... 3 I think ...", 2026-12-29 점검).
    번호는 내용이 아니라서 첨삭에서 떼도 된다. 내용에 든 수("3 dogs")와 헷갈리지 않게 아래를 모두 지킬 때만:
      - 1이나 2부터 하나씩 커지며 3개 이상 이어진다 ("1These"처럼 첫 번호를 붙여 쓴 글이 있어 2부터도 본다)
      - 번호 뒤(마침표·괄호는 건너뛴다) 같은 줄에 대문자 낱말이 온다. 줄 맨 앞 번호면 소문자 낱말도 된다
      - 번호와 번호 사이에 낱말이 3개 이상 있다"""
    cand = []
    for k, (t, pos) in enumerate(o):
        if not re.fullmatch(r"\d{1,2}", t):
            continue
        n = k + 2 if k + 1 < len(o) and o[k + 1][0] in (".", ")") else k + 1
        if n >= len(o) or not o[n][0][:1].isalpha() or "\n" in text[pos:o[n][1]]:
            continue
        line_start = not text[text.rfind("\n", 0, pos) + 1:pos].strip(" \t(")
        if line_start or o[n][0][:1].isupper():
            cand.append((k, int(t)))
    best: list[int] = []
    for a, (k, v) in enumerate(cand):
        if v > 2:
            continue
        run = [k]
        for k2, v2 in cand[a + 1:]:
            if v2 == v + 1 and sum(t[:1].isalpha() for t, _ in o[run[-1] + 1:k2]) >= 3:
                run.append(k2)
                v = v2
        best = max(best, run, key=len)
    return set(best) if len(best) >= 3 else set()


def guard(original: str, corrected: str) -> tuple[str, list[RevertedEdit]]:
    """(안전한 첨삭 글, 되돌린 문장 목록)"""
    o, c = _tokens(original), _tokens(corrected)
    if not o or not c:
        return corrected, []
    ow, cw = [t for t, _ in o], [t for t, _ in c]
    sent = _sentence_ids(o, original)
    # 대소문자는 빼고, 순서를 지키는 LCS로 맞춘다 (programs/essay/align.py): "nobel prize"를 10번 쓴 글에서 모두 "Nobel Prize"로 고치면 대소문자까지 비교할 때
    # 줄 맞춤이 어긋나 여러 문장에 걸친 큰 덩어리가 생기고, 부정어 개수가 문장마다 엇갈려 글 전체가 되돌려졌다
    # (2026-11-27 id 10670461). 대소문자 교정은 equal 구간에서 첨삭 글 그대로 나간다.
    opcodes = align_opcodes([w.lower() for w in ow], [w.lower() for w in cw])
    ops = [op for op in opcodes if op[0] != "equal"]

    # 첨삭 글에서 문장(줄) 첫 단어 위치: 문장 끝 부호나 줄바꿈 뒤 (여는 따옴표·괄호는 건너뛴다). 지어낸 이름 검사에서 뺀다
    starts = set()
    for k, (t, pos) in enumerate(c):
        if k == 0 or c[k - 1][0] in _SENT_END or "\n" in corrected[c[k - 1][1] + len(c[k - 1][0]):pos] or \
                c[k - 1][0] in "\"“'‘([" and k - 1 in starts:
            starts.add(k)
    c_start = frozenset(starts)

    # 수정 덩어리마다: 속한 문장(시작 위치 기준), 문제 종류
    delta: dict[int, int] = {}
    delta_ex: dict[int, int] = {}
    owner, op_why = [], []
    why_by_sent: dict[int, set] = {}
    oq, cq = set(_quote_tokens(o, original)), set(_quote_tokens(c, corrected))
    # 문장별 단어 집합: 원문은 문장 번호로, 첨삭은 같은 구간(equal)과 그 문장에 속한 수정 덩어리로
    o_sent: dict[int, list] = {}  # 문장별 원문 단어 (디베이트 틀 문장 찾기용)
    for k, w in enumerate(ow):
        o_sent.setdefault(sent[k], []).append(w)
    o_words: dict[int, set] = {}
    for k, w in enumerate(ow):
        o_words.setdefault(sent[k], set()).add(w.lower())
    c_words: dict[int, set] = {}
    c_seq: dict[int, list] = {}  # 문장별 첨삭 단어 (순서대로, 좋다/나쁘다 순서 비교용)
    for op, i1, i2, j1, j2 in opcodes:
        if op == "equal":
            for k in range(i2 - i1):
                c_words.setdefault(sent[i1 + k], set()).add(cw[j1 + k].lower())
                c_seq.setdefault(sent[i1 + k], []).append(cw[j1 + k])
        else:
            c_words.setdefault(sent[min(i1, len(sent) - 1)], set()).update(w.lower() for w in cw[j1:j2])
            c_seq.setdefault(sent[min(i1, len(sent) - 1)], []).extend(cw[j1:j2])
    # 빠진 닫는 따옴표 채우기는 quote로 되돌리지 않는다 (2026-12-15 Gemma 배치 다시 돌리기 198편 중 7편:
    # 디베이트 주제를 'X. 로 열고 닫지 않은 줄). 원문 그 줄에 그 따옴표가 홀수 개이고, 하나만 넣었고,
    # 넣은 자리가 문장 끝 부호 바로 뒤일 때만. 따옴표 종류 바꾸기, 새 따옴표 짝 넣기는 지금처럼 되돌린다
    o_para = _para_ids(o, original)
    oq_line: dict = {}
    for x in oq:
        oq_line[(o_para[x], _qfam(ow[x]))] = oq_line.get((o_para[x], _qfam(ow[x])), 0) + 1

    def closes_pair(i1, i2, j1, j2):
        added = [x for x in range(j1, j2) if x in cq]
        if len(added) != 1 or any(x in oq for x in range(i1, i2)):
            return False
        x = added[0]
        if x == 0 or cw[x - 1] not in _SENT_END or not o_para:
            return False
        line = o_para[min(max(i1 - 1, 0), len(o_para) - 1)]
        return oq_line.get((line, _qfam(cw[x])), 0) % 2 == 1

    # 쉼표·마침표를 닫는 따옴표 안으로 옮기기 ('"Love Shot",' -> '"Love Shot,"', 미국식)도 되돌리지 않는다
    # (2026-12-16 개발셋 300편 되돌림 116건 중 따옴표 36건, 그 가운데 가장 흔한 경우). 같은 따옴표와 부호의 순서만 바뀐 것.
    # 정렬하면 "따옴표 지우기 + 부호 뒤에 같은 따옴표 넣기" 두 덩어리로 나온다. 넣은 따옴표는 다음 문장 쪽에
    # 붙어서, 한쪽 문장만 되돌리면 따옴표가 빠지거나 겹친다 ('song of the year. / "X"."). 두 덩어리는 함께 되돌린다
    q_partner: dict = {}
    for a, b in zip(ops, ops[1:]):
        if (a[0] == "delete" and a[2] - a[1] == 1 and a[1] in oq and a[2] < len(ow) and ow[a[2]] in (",", ".")
                and b[0] == "insert" and b[1] == b[2] == a[2] + 1 and b[4] - b[3] == 1 and b[3] in cq
                and cw[b[3]] == ow[a[1]] and cw[b[3] - 1] == ow[a[2]]):
            q_partner[a[1:]], q_partner[b[1:]] = b[1:], a[1:]

    def punct_into_quote(i1, i2, j1, j2):
        return (i1, i2, j1, j2) in q_partner

    for _, i1, i2, j1, j2 in ops:
        s = sent[min(i1, len(sent) - 1)]
        owner.append(s)
        d = _neg(cw[j1:j2]) - _neg(ow[i1:i2]) + _stance_against(cw, j1, j2) - _stance_against(ow, i1, i2) + \
            _with_out(cw, j1, j2) - _with_out(ow, i1, i2) + _split_neg(ow, i1, i2, cw[max(0, j1 - 2):j2 + 2]) + \
            sum(any(not_word_typo(w, x) for x in cw[j1:j2]) for w in ow[i1:i2])
        if d > 0:  # 늘어난 부정어가 원문의 부정어 오타를 고친 것이면 늘어난 게 아니다 ("mot fair" -> "not fair")
            d -= min(d, sum(map(_neg_typo, ow[i1:i2])))
        if d < 0:  # know를 no로 잘못 쓴 것을 고치면 줄어든 게 아니다 ("i dont no" -> "I don't know", 12-17 배치).
            # 주어나 부정어 바로 뒤의 no만 ("have no friends" -> "know friends"는 뜻이 바뀐다)
            d += min(-d, sum(ow[k].lower() == "no" and k > 0 and (ow[k - 1].lower() in ("i", "you", "we", "they")
                                                                   or _is_neg(ow[k - 1])) for k in range(i1, i2)),
                     sum(w.lower() in ("know", "knows") for w in cw[j1:j2]) - sum(w.lower() in ("know", "knows") for w in ow[i1:i2]))
        delta[s] = delta.get(s, 0) + d
        # 제외하는 말은 부정어와 따로 센다 ("except participants" -> "those who did not participate"도 뜻이 바뀐다)
        delta_ex[s] = delta_ex.get(s, 0) + sum(map(_excl, cw[j1:j2])) - sum(map(_excl, ow[i1:i2]))
        why = _op_reasons(o, c, oq, cq, i1, i2, j1, j2, sent, o_words.get(s, set()), c_words.get(s, set()),
                          " ".join(o_sent.get(s, [])), c_seq.get(s, []), c_start)
        if why == ["quote"] and (closes_pair(i1, i2, j1, j2) or punct_into_quote(i1, i2, j1, j2)):
            why = []
        op_why.append(why)
        if why:
            why_by_sent.setdefault(s, set()).update(why)
        if "korean" in why:
            # 한글 문장 삭제가 여러 문장에 걸치면 걸친 문장 모두 ("[한글 번역.]" 삭제가 다음 문장의 "]"까지 이어질 때).
            # 다른 이유에는 넓히지 않는다: "dr.skill"처럼 마침표로 잘린 문장까지 되돌려 옆 교정을 잃는다
            for t in {sent[min(x, len(sent) - 1)] for x in range(i1, max(i2, i1 + 1))}:
                why_by_sent.setdefault(t, set()).add("korean")
    for s in set(delta) | set(delta_ex):
        if delta.get(s, 0) != 0 or delta_ex.get(s, 0) != 0:
            why_by_sent.setdefault(s, set()).add("negation")
    # 수가 사라지거나 바뀜 (2026-12-22 배치 "received three Nobel Prizes" -> "a Nobel Prize"). 문장을 합치거나 나누며
    # 옆 문장으로 옮겨 간 수는 통과 (옆 문장 첨삭에 원문보다 늘어난 수)
    # 통과: 같은 숫자를 다시 끊어 씀 ("105,846,000"), two -> both,
    # 수 낱말을 철자 비슷한 말로 잘못 쓴 것 고치기 ("failed to five" -> "give", "Animal Farm two" -> "too")
    # 아이가 문장마다 매긴 번호를 뗀 것도 통과 (_sentence_labels). 첨삭에 그대로 남은 번호는 세던 대로 센다
    labels_off: dict[int, Counter] = {}
    labels = _sentence_labels(o, original)
    for _, i1, i2, _, _ in ops:
        for k in labels.intersection(range(i1, i2)):
            labels_off.setdefault(sent[k], Counter())[str(int(ow[k]))] += 1
    for s in set(owner):
        o_s, c_s = o_sent.get(s, []), c_seq.get(s, [])
        if sum(w[:1].isalnum() for w in o_s) <= 1:
            continue  # 번호만 있는 줄 ("2.")
        grown = Counter(w.lower() for w in c_s) - Counter(w.lower() for w in o_s)
        o_s = [w for w in o_s if not (_num_word(w.lower()) and
                                      any(_close(w.lower(), x) and not _num_word(x) for x in grown))]
        c_nums = _numbers(c_s, glued=True)
        lost = Counter(_numbers(o_s)) - Counter(c_nums) - labels_off.get(s, Counter())
        if lost:
            near_c = Counter(_numbers(c_seq.get(s - 1, []) + c_seq.get(s + 1, []), glued=True))
            near_o = Counter(_numbers(o_sent.get(s - 1, []) + o_sent.get(s + 1, [])))
            lost -= near_c - near_o
        if lost:
            lost -= Counter({"2": grown.get("both", 0)})
            new_nums = set(c_nums) - set(_numbers(o_s))
            lost = Counter({v: n for v, n in lost.items()
                            if not ((len(v) >= 3 or v == "0") and any(v in x for x in new_nums))})
        if lost:
            why_by_sent.setdefault(s, set()).add("number")
    # 부정어가 다른 말로 옮겨 감 (2026-12-09 배치 id 10694136): 개수는 같은데
    # "no one who birth no have ability" -> "no one who is not born has the ability".
    # 재첨삭 지시(부정어를 넣거나 빼지 마라)를 지키려고 개수만 맞춰 엉뚱한 자리에 not을 넣었다.
    # 같은 문장에서 지운 부정어와 넣은 부정어를 짝지어, 아래 중 하나도 아니면 걸린다:
    #   (1) 자리가 같음: 앞에 있는 내용어 개수 (앞쪽 같은 구간, 그 수정 안) -> 뒤 낱말만 바꿔 씀
    #       ("isn't to accord" -> "aren't in accord", "can't be a" -> "cannot become", "no have" -> "don't have")
    #   (2) 꾸미는 말이 같음 (같은 수정 안 또는 사이에 아이 내용어가 없을 때): "I no can go" -> "I cannot go",
    #       "don't agree" -> "disagree"
    #   (3) 꾸미는 말이 상대 부정어 바로 뒤(내용어 4개 안)에 있고, 그 사이 원문에 절 경계(but, because, 쉼표 ...)가 없음
    #       -> 아이가 엉뚱한 자리에 쓴 not을 제자리로 옮긴 것 ("why Trump doesn't stop" -> "why doesn't Trump stop",
    #       "is not still" -> "is still not",
    #       "that should not South Korea and Japan should normalize" -> "that South Korea and Japan should not normalize")
    #       뒤 내용어가 같아도 된다 ("why shouldn't the immigrants have the right" ->
    #       "why the immigrants shouldn't have the right")
    #       단, 조동사·be동사를 두고 not만 내용어를 건너가면 안 된다 ("AI is not smart and people are smart")
    # 같은 말이 두 번 나와도 절을 넘으면 걸린다 ("Phones are not good ... but books are good" -> "... books are not good"),
    # 꾸미는 말이 없는 부정어(문장 끝 "not.")는 그런 것끼리만 짝짓는다
    # ("Kids are not dangerous but phones are." -> "Kids are dangerous but phones are not.")
    # 2026-12-21 모델 출력 확인 (첨삭 10,927건, 되돌린 문장 1,313개): 아이 문장 1개에서 뜻이 바뀐 것을 막고,
    # 맞는 교정 3개를 잃는다 ("every hero was not born a hero" -> "not every hero was born a hero").
    # 교정을 놓치는 것보다 뜻이 바뀌는 쪽이 더 나빠서 그대로 둔다
    def contentish(w):
        lw = w.lower()
        return w[:1].isalnum() and lw not in _FUNCTION and lw not in _NEG_SKIP and not _is_neg(w)

    def near(words, k):  # 부정어 뒤 내용어 4개 (문장부호에서 멈춤)
        out = []
        for x in words[k + 1:]:
            if not x[:1].isalnum() or len(out) == 4:
                break
            if contentish(x):
                out.append(x.lower())
        return out

    def same(x, h):
        return x == h or bool(x and h and (_close(x, h) or _same_stem(x, h)))

    anchor, n = [], 0  # anchor[k]: 원문 k 앞, 같은 문장의 같은 구간(equal) 내용어 개수
    eq = [False] * len(ow)
    for op, i1, i2, _, _ in opcodes:
        if op == "equal":
            eq[i1:i2] = [True] * (i2 - i1)
    for k, w in enumerate(ow):
        if k and sent[k] != sent[k - 1]:
            n = 0
        anchor.append(n)
        n += eq[k] and contentish(w)
    anchor.append(n)
    rem: dict[int, list] = {}
    add: dict[int, list] = {}
    for (_, i1, i2, j1, j2), s in zip(ops, owner):
        a = anchor[i1]
        rem.setdefault(s, []).extend((_neg_head(ow, k), (a, sum(map(contentish, ow[i1:k]))), near(ow, k), k)
                                     for k in range(i1, i2) if _is_neg(ow[k]))
        # 넣은 부정어의 원문 자리: 수정 안에서 같은 순번 ("student" -> "students don't"면 student 뒤)
        add.setdefault(s, []).extend((_neg_head(cw, k), (a, sum(map(contentish, cw[j1:k]))), near(cw, k),
                                      min(i1 + k - j1, i2)) for k in range(j1, j2) if _is_neg(cw[k]))
    breaks = {"but", "because", "so", "while", "although", "though", "if", "when", "that", "which", "who", "or",
              "whereas", "unless", "since", ",", ";", ":"}
    for s in rem:
        if not rem[s] or not add[s]:
            continue  # 한쪽만 있으면 개수 검사가 맡는다
        left = list(rem[s])
        for h, pos, nb, at in add[s]:
            def ok(r):
                x, p, rn, k = r
                if p == pos or p[0] == pos[0] and same(x, h):
                    return True
                crossed = ow[min(k, at):max(k, at)]
                # 조동사·be동사를 제자리에 두고 not만 떠남 ("AI is not smart and people are smart" ->
                # "AI is smart and people are not smart"): 다른 서술어로 옮긴 것
                left_behind = k > 0 and eq[k - 1] and ow[k - 1].lower() in _AUX and \
                    any(map(contentish, crossed))
                # 문장 끝 생략 ("countries that do not have the G7" -> "countries that the G7 does not."):
                # 넣은 부정어 뒤에 꾸미는 말이 없으면, 지운 부정어가 꾸미던 말(have)도 첨삭에서 빠졌을 때만 통과
                # ("Dogs do not need charging like robots do." -> "Dogs need charging like robots do not."는
                # need가 남아 걸린다)
                gone = x is not None and not any(eq[j] for j in range(k + 1, len(ow))
                                                 if ow[j].lower() == x and sent[j] == sent[k])
                return (h is None and gone or any(same(x, y) for y in nb) or any(same(h, y) for y in rn) or
                        bool(nb[:1]) and nb[0] in rn) \
                    and not any(w.lower() in breaks for w in crossed) and not left_behind
            m = next((i for i, r in enumerate(left) if ok(r)), None)
            if m is None:
                why_by_sent.setdefault(s, set()).add("negation")
                break
            left.pop(m)
    # 좋다/나쁘다 단어의 순서가 바뀜 ("more harm than good" -> "more good than harm",
    # "not only beneficial" -> "not only harmful"): 부정어 없이 주장이 뒤집힌다 (2026-11-30)
    # 철자 교정(한 단어 -> 비슷한 철자의 한 단어: "bed" -> "bad", "hatm" -> "harm", "harming" -> "harm")은
    # 원문 쪽도 고친 단어로 보고 비교한다. 철자가 다른 말로 바꾼 것("beneficial" -> "harmful")만 걸린다
    # 단어 수가 다른 교정("is a bed things" -> "are bad things", "goodI" -> "good. I")도 수정 안에서 철자가 가까운 원문 단어를 찾는다
    o_norm = list(ow)
    for op, i1, i2, j1, j2 in opcodes:
        if op != "replace":
            continue
        for j in range(j1, j2):
            if not _pol(cw[j]):
                continue
            best = max(range(i1, i2), key=lambda k: SequenceMatcher(None, ow[k].lower(), cw[j].lower()).ratio())
            if SequenceMatcher(None, ow[best].lower(), cw[j].lower()).ratio() >= 0.6:
                o_norm[best] = cw[j]
    o_seq: dict[int, list] = {}
    for k, w in enumerate(o_norm):
        o_seq.setdefault(sent[k], []).append(w)
    # 원문 문장에 있던 구절(내용어 3개)을 단어 3개 이상 새로 넣으며 다시 써서 두 번이 됨
    # ("... aspire to the Nobel Prize to remain scientific development"). 기능어는 빼고 비교한다:
    # 모델이 "to remain in scientific development"처럼 in을 끼워 넣어도 같은 구절이다.
    # 고친 단어 수가 비슷한 교정("patient" -> "patients", "FQuntum" -> "quantum")은 보지 않는다
    for (_, i1, i2, j1, j2), s in zip(ops, owner):
        if (j2 - j1) - (i2 - i1) < 3:
            continue
        o_join = "".join(_content(o_seq.get(s, [])))
        c_grams = _ngrams(_content(c_seq.get(s, [])))
        for g in _ngrams(_content(cw[j1:j2])):
            if c_grams.count(g) > o_join.count("".join(g)) >= 1:
                why_by_sent.setdefault(s, set()).add("added_words")
                break
    for s in {sent[min(i1, len(sent) - 1)] for _, i1, _, _, _ in ops}:
        os_, cs_ = o_seq.get(s, []), c_seq.get(s, [])
        if _polarity(os_) != _polarity(cs_):
            why_by_sent.setdefault(s, set()).add("negation")
        ol, cl = [w.lower() for w in os_], [w.lower() for w in cs_]
        # 비교 "than good / than harm"이 문장에서 사라짐 ("does more than good" -> "does more good", 2026-12-02).
        # 겹친 than 하나 지우기("more than harm than good" -> "more harm than good")는 하나가 남아서 통과
        if _than_pol(ol) and not _than_pol(cl):
            why_by_sent.setdefault(s, set()).add("negation")
        # 비교하는 두 말을 맞바꿈 ("born rather than made" -> "made rather than born", 2026-12-09 배치 id 10694136):
        # 좋다/나쁘다 단어가 아니면 위 순서 검사가 못 본다
        if _swapped(_contrasts(ol), _contrasts(cl)):
            why_by_sent.setdefault(s, set()).add("negation")
    # 줄바꿈으로 끊긴 한 문장 (2026-12-10 배치 id 10698365): 줄 끝에 마침표 없이 다음 줄이 소문자로 이어지면
    # 한 문장으로 보고 맞바꾸기·결론 주장 바꾸기를 본다. "therefore,AI pets are\n an better then real pets."가
    # 두 문장으로 나뉘어 "real pets are better than AI pets"로 맞바꾼 것을 못 봤다. 걸리면 이어진 문장을 모두 되돌린다
    # (하나만 되돌리면 "AI pets are better than AI pets"가 된다). 다른 규칙은 지금처럼 줄 단위로 본다
    groups = _line_groups(o, original, sent)
    joined: list[list[int]] = []  # 묶음째 되돌린 줄들: 선생님 확인·재첨삭에도 한 문장으로 넘긴다
    op_sent = {sent[min(i1, len(sent) - 1)] for _, i1, _, _, _ in ops}
    motion = _motion_words(ow, sent)
    for g in groups:
        if not op_sent & set(g):
            continue
        os_ = [w for t in g for w in o_seq.get(t, [])]
        cs_ = [w for t in g for w in c_seq.get(t, [])]
        flip = len(g) > 1 and _swapped(_contrasts([w.lower() for w in os_]), _contrasts([w.lower() for w in cs_]))
        replaced = bool(motion) and _conclusion(o_sent.get(g[0], [])) and \
            _motion_replaced(c_seq, g, ops, owner, ow, cw, motion)
        if flip or replaced:
            for t in g:
                why_by_sent.setdefault(t, set()).add("negation")
            if len(g) > 1:
                joined.append(g)
    # 한글 단어를 지우고 번역어를 문장의 다른 자리에 넣었으면 ("crisis of 세월호" -> "the Sewol crisis")
    # 지운 것만 되돌리면 "the Sewol crisis of 세월호"로 겹친다 -> 문장째 되돌린다
    for (_, i1, i2, j1, j2), s, why in zip(ops, owner, op_why):
        if "korean_word" in why_by_sent.get(s, ()) and "korean_word" not in why and \
                any(w[:1].isupper() and w != "I" and w.lower() not in o_words.get(s, ()) for w in cw[j1:j2]):
            why_by_sent[s].add("korean")
    bad_sent = {s for s, w in why_by_sent.items() if w & set(SENTENCE_RULES)}
    # 따옴표 짝 (2026-12-07 배치): 닫는 따옴표만 지운 수정은 quote로 되돌렸는데, 여는 따옴표는 다른 단어와 함께
    # 바뀌어 통과하면 (motion,"X." -> motion that X.) 짝 없는 따옴표 하나가 아이 화면에 남는다.
    # quote로 되돌린 수정이 있는 줄에서, 살아 있는 수정들이 바꾼 따옴표 개수가 홀수면(짝이 깨짐) 그 수정들도 되돌린다.
    # 짝을 맞춰 넣거나 뺀 것(짝수)은 그대로 둔다. 따옴표마다 결과에서 놓이는 줄로 센다
    # (줄바꿈 앞에 넣은 닫는 따옴표 "Hunters.”\nFirst"는 원문에서 다음 줄 수정이지만 앞줄 따옴표다).
    # 그 수정 하나만 되돌리되, 같은 문장의 다른 수정과 단어를 주고받았으면(어순 바꾸기가 두 덩어리로 나뉨) 문장째 되돌린다.
    # 하나만 되돌리면 글이 겹치거나 아이 단어가 빠진다 ("we met first the computer’" -> "we first the computer’",
    # "‘danger system’" -> "‘danger system'dangerous systems'")
    para = _para_ids(o, original)
    cpara = _para_ids(c, corrected)
    cmap: list = [None] * len(c)  # 첨삭 토큰 -> 원문 줄 번호 (같은 구간으로, 없으면 첨삭에서 같은 줄의 가까운 토큰으로)
    for op, i1, i2, j1, j2 in opcodes:
        if op == "equal":
            for x in range(i2 - i1):
                cmap[j1 + x] = para[i1 + x]
    for rng in (range(len(c)), range(len(c) - 1, -1, -1)):
        last = None
        for j in rng:
            if cmap[j] is not None:
                last = (cpara[j], cmap[j])
            elif last and last[0] == cpara[j]:
                cmap[j] = last[1]

    def inner(toks, x):
        """소유격·축약형 아포스트로피 (2025‘s, don‘t, 아이가 큰따옴표로 친 person"s): 따옴표 짝으로 세지 않는다.
        붙여 쓴 따옴표("which is"There")는 센다"""
        if x == 0 or x + 1 >= len(toks):
            return False
        (pt, pp), (t, pos), (nt, npos) = toks[x - 1], toks[x], toks[x + 1]
        return pp + len(pt) == pos and pos + len(t) == npos and pt[-1:].isalnum() and \
            nt.lower() in ("s", "t", "re", "ve", "ll", "d", "m")

    oqp = {x for x in oq if not inner(o, x)}
    cqp = {x for x in cq if not inner(c, x)}

    def op_sents(i1, i2):
        return {sent[min(x, len(sent) - 1)] for x in range(i1, max(i2, i1 + 1))}

    def q_moves(n, fam=None):
        """수정 n이 바꾼 따옴표: [(원문 줄, +1 넣음 / -1 뺌)]"""
        _, i1, i2, j1, j2 = ops[n]
        here = para[min(i1, len(para) - 1)] if i1 < i2 or i1 == 0 else para[i1 - 1]
        out_ = [(para[x], -1) for x in range(i1, i2) if x in oqp and (fam is None or _qfam(ow[x]) == fam)]
        out_ += [(cmap[x] if cmap[x] is not None else here, 1) for x in range(j1, j2)
                 if x in cqp and (fam is None or _qfam(cw[x]) == fam)]
        return out_

    def quote_only(i1, i2, j1, j2):
        return [ow[x].lower() for x in range(i1, i2) if x not in oq] == \
            [cw[x].lower() for x in range(j1, j2) if x not in cq]

    def reverting(n):
        _, i1, i2, _, _ = ops[n]
        return bool(op_sents(i1, i2) & bad_sent or op_why[n])

    def words(seq):
        return [w.lower() for w in seq if w[:1].isalnum()]

    def moved(n):
        """같은 문장의 다른 (살아 있는) 수정과 단어를 주고받았나 (철자 고친 것까지: computer/computers)"""
        _, i1, i2, j1, j2 = ops[n]
        a, b = words(ow[i1:i2]), words(cw[j1:j2])
        for m, (_, k1, k2, l1, l2) in enumerate(ops):
            if m == n or reverting(m) or not op_sents(k1, k2) & op_sents(i1, i2):
                continue
            ma, mb = words(ow[k1:k2]), words(cw[l1:l2])
            if any(x == y or _close(x, y) for x in b for y in ma) or any(x == y or _close(x, y) for x in a for y in mb):
                return True
        return False

    changed = True
    while changed:
        changed = False
        # 안전장치가 따옴표만 바꾼 수정을 되돌린 줄만 본다. 따옴표가 바뀐 줄을 모두 보면 아이가 친 아포스트로피·따옴표
        # 실수를 고친 것("children 's" -> "children's", "cant'" -> "can't", 빠진 닫는 따옴표 채우기)까지 되돌렸다
        check = {p for n in range(len(ops)) if "quote" in op_why[n] for p, _ in q_moves(n)}
        for fam in ('"', "'"):
            net: dict[int, int] = {}
            who: dict[int, list] = {}
            for n in range(len(ops)):
                if reverting(n):
                    continue
                for p, d in q_moves(n, fam):
                    net[p] = net.get(p, 0) + d
                    who.setdefault(p, []).append(n)
            for p in sorted(check):
                # 그 줄이 홀수면 그 줄 수정을, 앞뒤 줄까지 합쳐 홀수면 세 줄 수정을 (모델이 줄을 합치거나 나누면
                # 따옴표가 어느 줄 것인지 흐려진다. 두 줄에 하나씩 깨지면 합친 수가 짝수라 줄 단위로도 본다)
                if net.get(p, 0) % 2:
                    rows = [p]
                elif sum(net.get(q, 0) for q in (p - 1, p, p + 1)) % 2:
                    rows = [p - 1, p, p + 1]
                else:
                    continue
                for n in dict.fromkeys(n for q in rows for n in who.get(q, [])):
                    if reverting(n):
                        continue
                    _, i1, i2, j1, j2 = ops[n]
                    if quote_only(i1, i2, j1, j2) or not moved(n):
                        op_why[n] = op_why[n] + ["quote"]
                    else:
                        bad_sent |= op_sents(i1, i2)
                    for t in op_sents(i1, i2):
                        why_by_sent.setdefault(t, set()).add("quote")
                    changed = True
            if changed:
                break
    if not why_by_sent:
        return corrected, []

    def span(toks, text, i, j):
        """토큰 i..j-1이 차지하는 글자 (뒤따르는 공백 포함, 다음 토큰 직전까지)"""
        if i >= j:
            return ""
        end = toks[j][1] if j < len(toks) else len(text)
        return text[toks[i][1]:end]

    out = [corrected[:c[0][1]]]
    k = 0
    for op, i1, i2, j1, j2 in opcodes:
        new = span(c, corrected, j1, j2)
        if op == "equal":
            # 대소문자만 바뀐 말은 정렬에서 같은 말이라, 문장을 되돌려도 첨삭본 글자가 남는다. 일부러 이렇게 둔다:
            # 되돌린 문장에서도 대소문자 교정("Second, Dangerous" -> dangerous, Ai -> AI)이 살아남는다.
            # 모델이 문장 경계를 옮긴 문장("nevy3M Today i" -> "Navy 3M today. I")을 되돌리면 "today"가 소문자로 남는
            # 일이 있지만, 원문 글자로 돌리면 맞는 교정(i -> I, jewish -> Jewish, Because -> because)을 많이 잃는다
            # (2026-12-21 모델 출력에서 되돌린 문장 1,313개 중 148개가 달라짐)
            out.append(new)
            continue
        s, why = owner[k], op_why[k]
        k += 1
        touches = {sent[min(x, len(sent) - 1)] for x in range(i1, max(i2, i1 + 1))}
        if (i1, i2, j1, j2) in q_partner:
            p1, p2 = q_partner[(i1, i2, j1, j2)][:2]
            touches |= {sent[min(x, len(sent) - 1)] for x in range(p1, max(p2, p1 + 1))}
        if touches & bad_sent or why:
            old = span(o, original, i1, i2)
            # 여는 따옴표로 끝나면 원문처럼 붙여 둔다 (motion,"children -> motion," children 방지, 2026-12-07)
            # 여는 따옴표인지: “ ‘는 여는 것, ”는 닫는 것, 곧은 따옴표는 그 줄에서 앞에 나온 같은 종류가 짝수 개면 여는 것
            q = i2 - 1
            opening = old[-1:] in _QUOTES and i2 < len(o) and o[i2][1] == o[q][1] + len(ow[q]) and q in oq and \
                (ow[q] in "“‘" or ow[q] not in "”’" and
                 sum(x < q and para[x] == para[q] and _qfam(ow[x]) == _qfam(ow[q]) for x in oqp) % 2 == 0)
            # 원문에서 바로 뒤에 붙어 있던 따옴표 앞에도 공백을 넣지 않는다 ("and'Superposition' logic" -> "...Superposition ' logic" 방지)
            glued_quote = i2 < len(o) and i2 in oq and o[i2][1] == o[i2 - 1][1] + len(ow[i2 - 1]) if i2 > 0 else False
            if old and not old[-1].isspace() and new[-1:].isspace() and not opening and not glued_quote:
                old += new[len(new.rstrip()):]
            # 되돌린 자리 앞 띄어쓰기는 원문을 따른다: 단어가 붙거나("speechis") 기호 앞에 공백이 생기지 않게
            if 0 < i1 < len(o) and not old:
                # 끼워 넣기만 한 수정을 되돌림: 원문에서 다음 토큰 앞이 붙어 있으면 앞 공백도 지운다 ("homework ." 방지)
                prev = "".join(out)
                if not original[o[i1][1] - 1:o[i1][1]].isspace():
                    if prev[-1:] == " ":
                        out[:] = [prev.rstrip(" ")]
                elif prev and not prev[-1].isspace():
                    # 원문은 띄어 썼는데 넣은 것("Hello, my"의 ", ")만 빠지면 붙어 버린다 ("Hellomy")
                    old = original[o[i1][1] - 1:o[i1][1]]
            elif 0 < i1 < len(o):
                orig_space = original[o[i1][1] - 1:o[i1][1]].isspace()
                prev = "".join(out)
                if orig_space and prev and not prev[-1].isspace():
                    # 원문의 공백 그대로 (줄바꿈이면 줄바꿈: "Hunters.\nFirrst"가 한 줄로 붙지 않게, 2026-12-07)
                    old = original[o[i1 - 1][1] + len(o[i1 - 1][0]):o[i1][1]] + old
                elif not orig_space and old and prev[-1:] == " " and prev.rstrip(" "):
                    out[:] = [prev.rstrip(" ")]  # 줄바꿈은 지우지 않는다
                elif not orig_space and j1 == j2 and old[-1:].isspace() and prev[-1:].isspace() and prev.rstrip():
                    # 줄 끝에서 지운 토큰을 되돌림 (smartphone."\n\n -> smartphones.\n\n): 원문에서 앞 토큰에 붙어 있었으니
                    # 줄바꿈은 되돌린 토큰 뒤(old에 들어 있음)로 간다. 안 그러면 따옴표 하나가 빈 줄 뒤 따로 선다 (2026-12-07 배치)
                    out[:] = [prev.rstrip()]
            out.append(old)
        else:
            out.append(new)

    # 선생님 확인용: 되돌린 문장의 원문과 모델이 고치려던 문장
    # 줄을 꺾어 쓴 한 문장을 묶음째 되돌렸으면 한 문장으로 넘긴다: 줄마다 따로 재첨삭하면 모델이 조각을 문장으로
    # 채우며 내용을 지어낸다 (2026-12-10 dry-run: "an better then real pets." -> "... AI pets are a better than real pets.")
    in_joined = {t: g for g in joined for t in g}
    edits = []
    for s in sorted(why_by_sent):
        unit = in_joined.get(s, [s])
        if s != unit[0]:
            continue
        idx = [i for i, x in enumerate(sent) if x in unit]
        orig_s = original[o[idx[0]][1]:o[idx[-1]][1] + len(o[idx[-1]][0])]
        js = []
        for op, i1, i2, j1, j2 in opcodes:
            if op == "equal":
                lo, hi = max(i1, idx[0]), min(i2, idx[-1] + 1)
                if lo < hi:
                    js += list(range(j1 + lo - i1, j1 + hi - i1))
            elif i1 <= idx[-1] and (i2 > idx[0] or (i1 == i2 and i1 >= idx[0])):
                js += list(range(j1, j2))
        model_s = corrected[c[min(js)][1]:c[max(js)][1] + len(c[max(js)][0])] if js else ""
        why = set().union(*(why_by_sent.get(t, set()) for t in unit))
        reason = ", ".join(r for r in ("negation", "added_words", "deleted_words", "quote", "name", "number", "korean",
                                                  "korean_word") if r in why)
        edits.append(RevertedEdit(original=orig_s, corrected=model_s, reason=reason))
    return "".join(out), edits
