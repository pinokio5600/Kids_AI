"""아이가 과제 양식(템플릿)을 지우지 않고 제출한 부분을 걷어낸다.

예)  2025 Spring Semester 3-minute speech
     Topic : The smart device I want in the future
     [Introduction] ?Introduce yourself to everyone ex) Hi. I'm Tim. I'm in 샘물M.
     Hello, my name is Tom (이름) and I am in Navy 1M.
     ♡ Body
     wolf__________ are one of the endangered animals.
     Korea is a great [ex)great/beautiful] country.
이런 부분은 영어 실수가 아니므로, 첨삭·채점 전에 지워서 틀린 것으로 표시되지 않게 한다.
본문 문장 안의 한글 반 이름(예: "I'm in 샘물1M")은 아이가 쓴 문장이므로 그대로 둔다.
"""
import re

SECTION = r"(?:introduction|intro|body|conclusion|closing|opening)"
# 단락 번호: "Body 1", "Body1", "Body #2", "Body paragraph 1", "Body II"
# (2026-11-26: "Body 1"에서 "Body"만 지우고 "1"이 아이 화면에 남던 문제)
_NUM = r"(?:\s*(?:paragraph\s*)?#?\s*\d{1,2}\b|\s+(?:paragraph\s+)?[IV]{1,3}\b|\s+paragraph\b)?"
_MARKER = re.compile(
    rf"^\s*[♡♥★☆•*]?\s*(?:"
    rf"[<〈\[(（]\s*{SECTION}{_NUM}\s*[)）\]〉>]\s*[:：\-–]?"  # [Body 1] / <Intro>
    rf"|{SECTION}{_NUM}\s*(?:[:：\-–]|$)"                    # Body 1 / Intro: ... (줄 끝이나 구분 기호까지)
    rf")\s*",
    re.I,
)
# 괄호 없는 제목은 그 줄에 제목만 있거나 뒤에 : - 가 올 때만 제목으로 본다.
# "Body language is important."나 "Introduction of new rules ..." 같은 아이 문장은 그대로 둔다.

# 줄 전체를 지우는 패턴
_DROP_LINE = [
    re.compile(r"\bminute[\s-]+speech\b|\bsemester\b.*\bspeech\b", re.I),                  # 2025 Spring Semester 3-minute speech
    re.compile(r"introduce yourself to everyone", re.I),                                   # 과제 안내문
    re.compile(r"^\s*ex\)", re.I),                                                         # ex) Hi. I'm Tim ...
    re.compile(r"^[\s\d.,:()/~\-가-힣]*[가-힣][\s\d.,:()/~\-가-힣]*$"),                      # 한글로만 된 안내 줄
]
# Topic 줄: 주제만 지우고, 같은 줄에 이어 쓴 본문은 남긴다 (2026-12-14 배치 id 10724680:
# "Topic:The food I like Hello,my name is ... and l am in Nay2m."에서 자기소개 문장까지 줄째 지워져 아이 화면에서 사라졌다).
# 본문 시작: 인사말(Hello / Hi / My name is / Good morning), 또는 주제 문장 뒤의 질문이 아닌 문장.
# 주제에 딸린 질문("...color? Why?", "...live on Mars? If possible, would you move to Mars?")은 주제로 본다 (58k 원문 확인).
# 구분 기호는 : 말고 ; - 도 쓴다 ("Topic-The food I like" 12-16 배치, "Topic; What are tariffs" 58k 원문 4편)
_TOPIC_HEAD = re.compile(r"^\s*[<〈\[(（]?\s*topic\s*[)）\]〉>]?\s*[:：;\-–]", re.I)
# 구분 기호 없이 쓴 주제 줄 ("topic the food i like" 12-17 배치, "Topic. The world - famous ..." 58k):
# 글의 첫 줄이거나 앞 줄이 문장 부호로 끝난 둘째 줄일 때만 본다 (앞 문장이 "this / topic ." 로 줄바꿈된 글이 있다).
# "Topic is / was / of / name / sentence / that ..."은 아이가 쓴 문장이나 단락 이름이라 두지 않는다.
_TOPIC_LOOSE = re.compile(r"^\s*topic(?:\s+|\s*\.\s*)(?!(?:is|was|of|name|sentence|that)\b)(?=\S)", re.I)
_GREETING = re.compile(r"\b(?:hello|hi|hey|good\s+(?:morning|afternoon|evening)|my\s+name\s+is)(?=[\s,.!]|$)", re.I)
_SENT_BREAK = re.compile(r"[.?!]+[\"”’')\]]*\s+(?=[A-Z\"“])")


def _after_topic(line: str, head: re.Match) -> str:
    """Topic 줄에서 주제 뒤에 이어 쓴 본문 (없으면 "")"""
    rest = line[head.end():]
    g = _GREETING.search(rest)
    if g and g.start() > 0:
        return rest[g.start():].strip()
    m = _SENT_BREAK.search(rest)
    if m:
        tail = rest[m.end():].strip()
        # 물음표를 빠뜨린 짧은 질문("...color? Why")도 주제로 본다
        if len(tail.split()) >= 3 and \
                any(not x.rstrip("\"”’') ]").endswith("?") for x in re.split(r"(?<=[.?!])\s+", tail) if x.strip()):
            return tail
    return ""


# 단락 제목 뒤에 붙은 안내문: "[Body] ? Animals' appearance, ..."  "[Body] - ex) ..."
_HINT_AFTER_MARKER = re.compile(r"^\s*(?:[?\-–]|ex\))", re.I)
# 보기 힌트: "[ex)great/beautiful]"
_EX_HINT = re.compile(r"\s*\[\s*ex\)[^\]]*\]", re.I)
# 괄호 안 한글 메모: (이름), (주제쓰기), (노래부르면 럭키쿠폰-의무는 아님)
_PAREN = re.compile(r"\s*[(（]([^()（）]{1,60})[)）]")


def _drop_korean_paren(m: re.Match) -> str:
    inner = m.group(1)
    hangul = len(re.findall(r"[가-힣]", inner))
    latin = len(re.findall(r"[A-Za-z]", inner))
    # 한글이 섞인 괄호 메모는 지운다 (예: "(이는 Coco Chanel에서 비롯되었다.)")
    return "" if hangul >= 2 or (hangul and hangul >= latin) else m.group(0)


# 괄호 안 영어 양식 표시 (2026-12-11 배치 id 10708771: "my name is soobean (name) and I am in Navy 4M (class).",
# "I like to eat button mushroom soup. (name of food)", "It taste savory. (taste)"를 모델이 지워서 아이 화면에 취소선으로 나왔다).
# 아이가 단 괄호("intelligence (AI) assistant", "GPU (graphics processing unit).", "rationale (reason) was")는 남기려고
# 양식 말일 때만, 그리고 대부분 자리까지 본다 (58k 원문으로 확인):
#   - 슬롯 이름(_SLOT_WORDS): 문장 끝 부호 뒤나 줄 끝·문장 끝 부호 앞 ("soup. (name of food)", "Navy 4M (class).")
#   - (name) (class) (name of ...): 자리 상관없이 ("soobean (name) and")
#   - 질문 안내 (what part?) (Why?): 자리 상관없이. "what is/are ..."는 아이가 쓴 질문일 때가 있어 남긴다
#     ("i introduce (what is the true friendship?).")
#   - 고르기 안내 (taste/texture/smell/any other reason): 문장 끝 부호 뒤, 또는 바로 앞 말이 보기 중 하나일 때 (칸을 채움:
#     "because of its smell (teste/texture/smell/any other reason)."). 고르지 않은 칸("It tasted (good / bad)!",
#     "I am here to (affirm/dissent) the motion")은 지우면 문장이 깨지므로 남긴다
# 붙여 쓴 괄호(movie(cartoon), victim(s))와 단락 제목((Rebuttal), (Conclusion))은 건드리지 않는다.
_SLOT_WORDS = {"name", "class", "your name", "class name", "food", "taste", "sound", "smell", "texture", "reason", "job",
               "size", "location", "month", "year", "date", "season", "country", "city", "color", "colour", "disease",
               "place", "holiday", "tourist attraction", "famous landmark"}
_SLOT_ANYWHERE = {"name", "class", "your name", "class name"}
_EN_PAREN = re.compile(r"(?P<pre>[.!?]\s*|[ \t]+)\((?P<label>[A-Za-z][A-Za-z ,/'’?&.-]{0,50})\)(?=(?P<post>[ \t]*(?:[.!?]|$))?)")
_QUESTION = re.compile(r"^(?!what (?:is|are|was|were)\b)(?:what|which|how|why|where|when|who)\b.*\?$", re.I)


def _template_label(label: str, slot: bool, after_sentence: bool, prev: str = "") -> bool:
    """slot: 문장 끝 부호 뒤이거나 줄 끝·문장 끝 부호 앞, after_sentence: 문장 끝 부호 뒤, prev: 괄호 바로 앞 낱말"""
    lab = re.sub(r"\s+", " ", label.strip().lower())
    if _QUESTION.match(lab):
        return True
    if lab in _SLOT_ANYWHERE or lab.startswith("name of "):
        return True
    if not slot:
        return False
    if lab in _SLOT_WORDS:
        return True
    parts = [p.strip() for p in lab.split("/")]
    if len(parts) < 2 or not all(p and len(p.split()) <= 3 for p in parts):
        return False
    return after_sentence or prev.lower() in {w for p in parts for w in p.split()}


def _drop_english_label(m: re.Match) -> str:
    after_sentence = bool(m["pre"].strip())
    prev = re.findall(r"[A-Za-z]+$", m.string[:m.start()])
    if not _template_label(m["label"], after_sentence or m["post"] is not None, after_sentence, prev[0] if prev else ""):
        return m.group(0)
    return m["pre"] if m["pre"].strip() else ""


def strip_scaffolding(text: str) -> str:
    out = []
    seen = []  # 지금까지 나온 내용 있는 원문 줄
    for line in text.splitlines():
        if any(p.search(line) for p in _DROP_LINE):
            continue
        head = _TOPIC_HEAD.match(line)
        if not head and (not seen or (len(seen) == 1 and re.search(r"[.?!:)]\s*$", seen[0]))):
            head = _TOPIC_LOOSE.match(line)
        if line.strip():
            seen.append(line)
        if head:
            line = _after_topic(line, head)
            if not line:
                continue
        m = _MARKER.match(line)
        if m and _HINT_AFTER_MARKER.match(line[m.end():]):
            # 단락 제목 + 과제 안내문: 안내문만 지우고 제목은 남긴다
            # (2026-11-26 사용자 결정: Intro / Body / Conclusion 같은 단락 제목은 지우지 않는다)
            line = re.sub(r"[\s:：\-–]+$", "", m.group(0)).strip()
        line = _EX_HINT.sub("", line)
        line = _PAREN.sub(_drop_korean_paren, line)
        dropped = _EN_PAREN.sub(_drop_english_label, line)
        if dropped != line:  # "its taste. (taste/texture/smell)." -> "its taste. ." 남은 부호 정리
            line = re.sub(r"([.!?])[ \t]+[.!?](?=\s|$)", r"\1", dropped)
        if "_" in line:  # 빈칸 채우기 밑줄
            line = re.sub(r"\s*_+\s*", " ", line)
            line = re.sub(r" +([.,!?;:])", r"\1", line)
        out.append(re.sub(r"[ \t]{2,}", " ", line).strip())
    cleaned = "\n".join(out)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


# ---- 한글 줄 숨기기 (2026-11-30) ----
# 아이가 영어 문장 아래에 단 한글 번역 줄("[나는 ... 생각한다.]")을 모델에 보내면 모델이 그 줄을 지우고
# 뜻을 옆 영어 문장에 옮겨 쓴다. 안전장치가 되돌리면서 옆 영어 문장의 교정까지 잃었다 (2026-11-30 id 10666311).
# 한글 문장 줄은 모델에 보내지 않고, 첨삭이 끝난 뒤 같은 자리에 그대로 끼운다. 영어 문장 속 한글 단어("I like 호날두")는 그대로 보낸다.
_HANGUL_WORD = re.compile(r"[가-힣]+")
KOREAN_LINE_WORDS = 3  # 한글 어절이 이만큼 있고 영어 단어보다 많으면 한글 문장 줄


def is_korean_line(line: str) -> bool:
    k = len(_HANGUL_WORD.findall(line))
    return k >= KOREAN_LINE_WORDS and k > len(re.findall(r"[A-Za-z]+", line))


ENGLISH_PART_WORDS = 20  # 한글 없이 영어 단어가 이만큼 이어지면 영어로도 쓴 글


def is_korean_essay(text: str) -> bool:
    """영어 대신 한글로 쓴 글 (2026-12-28 사용자 결정: 에세이는 영어로 써야 하므로 최저 점수).
    글자의 절반 넘게 한글이고, 영어로 쓴 부분이 따로 없을 때만. 영어 글에 한글 번역을 붙인 글은 아니다"""
    korean, english = len(re.findall(r"[가-힣]", text)), len(re.findall(r"[A-Za-z]", text))
    longest = max(len(re.findall(r"[A-Za-z]+", part)) for part in re.split(r"[가-힣]+", text))
    return korean > english and longest < ENGLISH_PART_WORDS


def unescape_angles(text: str) -> str:
    """숙제 사이트가 아이가 친 < >를 &lt; &gt;로 저장한다. 그대로 두면 첨삭이 이것을 고쳐 아이 실수처럼 보인다 (2026-12-28 배치)"""
    return text.replace("&lt;", "<").replace("&gt;", ">")


def hide_korean_lines(text: str) -> tuple[str, dict[int, str]]:
    """(모델에 보낼 글, {원래 줄 번호: 한글 줄})"""
    lines = text.split("\n")
    hidden = {i: line for i, line in enumerate(lines) if is_korean_line(line)}
    return "\n".join(line for i, line in enumerate(lines) if i not in hidden), hidden


def restore_korean_lines(corrected: str, hidden: dict[int, str], sent_text: str) -> str | None:
    """숨긴 한글 줄을 제자리에 끼운다. sent_text: 모델에 보낸 글. 모델이 줄 수를 바꿔서 자리를 알 수 없으면 None"""
    if not hidden:
        return corrected
    lines, sent = corrected.split("\n"), sent_text.split("\n")
    sent_lines = len(sent)
    # 보낸 글 끝의 빈 줄은 모델 응답(strip)에서 사라진다 ("...damage.\n\n" + 숨긴 마지막 한글 줄)
    tail = len(sent) - len("\n".join(sent).rstrip("\n").split("\n"))
    if len(lines) == sent_lines - tail:
        lines += [""] * tail
    if len(lines) != sent_lines:
        return None
    out, it = [], iter(lines)
    for i in range(sent_lines + len(hidden)):
        out.append(hidden[i] if i in hidden else next(it))
    return "\n".join(out)
