"""/essay 에서 모델에게 보내는 지시문과 응답 형식.

첨삭 방식 (A): 틀린 것만 고친다. 맞게 쓴 부분은 아이가 쓴 단어·표현을 그대로 둔다.
Grammar 점수·총점·등급 계산과 HTML 생성은 서버가 한다 (모델은 JSON만 반환).
"""
from pydantic import BaseModel, Field

from core.grammar.rules import FIX_RULES
from programs.essay.rubric import grader_persona, rubric_text


class ModelScores(BaseModel):
    # grammar는 서버가 고친 양으로 계산 (programs/essay/rubric.py grammar_score)
    structure: int
    content: int


class ModelOutput(BaseModel):
    corrected: str = Field(description="The full essay with only the errors fixed.")
    scores: ModelScores
    suggestions: list[str] = Field(description="2-4 concrete suggestions for improvement, one sentence each.")


# 이름 규칙에서 "샘물3M" 예시를 빼고 한영 번역 금지를 넣었다 (2026-12-14, Gemma로 바꿀 때).
# 한글 반 이름 예시가 있으면 영어로 쓴 반 이름을 한글로 바꿔 쓸 수 있어서. 바꾼 뒤 개발셋에서 한글로 바꾼 반 이름 0건.
# 재첨삭 프롬프트(build_retry_messages)는 평가한 그대로 공통 규칙을 쓴다.
_NAME_RULES = (FIX_RULES
               .replace('(e.g., "Tom", "Navy 1M",\n  "샘물3M", "Jeju")', '(e.g., "Tom", "Navy 1M", "Jeju")')
               .replace("Never insert the student's grade level into the essay.",
                        "Never insert the student's grade level into the essay.\n"
                        "  Never translate a name between English and Korean."))
assert "샘물" not in _NAME_RULES and "translate" in _NAME_RULES

# 공통 교정 규칙(core/grammar/rules.py) + 에세이 전용 규칙
# "Fix EVERY real error" 두 항목과 끝의 다시 읽기는 Gemma용으로 넣었다 (2026-12-14). Gemma는 "아이 단어를 지켜라"를
# 곧이곧대로 따라 고칠 곳까지 남겼다. 넣고 나서 개발셋 100편 가린 비교 28 : 2. 예시는 평가셋에 없는 지어낸 문장.
# 더 넣어 봤다가 뺀 것 (개발셋 300편 가린 비교): 시제·조동사·주어 지키기 18 : 17, 반 이름 예시 빼기 17 : 22
CORRECTION_RULES = f"""How to correct (VERY IMPORTANT):
{_NAME_RULES}
- Fix EVERY real error in EVERY sentence. Keeping the student's words does NOT mean keeping their
  mistakes. These must always be fixed: verb forms (subject-verb agreement, tense, "can helps",
  "yesterday I go"), wrong prepositions ("interested about"), wrong word forms ("a health food"
  -> "a healthy food"), singular/plural, missing articles, and missing subjects or verbs.
- After a small change, check the sentence again. If it is still not correct English, make the next
  smallest change until it is correct, using the student's own words.
- NEVER change the meaning. Do not add or remove "not", "no", "never", or other negative words,
  and do not change the student's opinion or argument, even if it seems illogical.
- If a sentence is incomplete, complete it only with the student's own nearby words or the
  smallest needed word (e.g., a missing verb). NEVER add a new idea, reason, or clause the
  student did not write.
- Keep the same line breaks and paragraph order as the original.
- Return the WHOLE essay in "corrected", including sentences that needed no changes.
- Before answering, re-read every sentence of "corrected". Each one must be complete, correct English
  with the student's meaning. Fix any mistake that is still left."""

# GPT가 써 온 "Suggestions for Improvement" 100건을 보고 맞춘 형식 (한 문장에 10단어 안팎).
# 예시 문장을 넣었더니 모델이 글과 상관없이 그대로 베껴서 뺐다. 개수는 2~4개 (채우려고 지어내지 않게).
SUGGESTION_RULES = """How to write "suggestions" (Suggestions for Improvement):
- 2 to 4 items. Each item is ONE short sentence (about 8-15 words) that tells the student what to do.
  Write as many as THIS essay really needs: more for an essay with many problems, fewer for a
  strong one. Never invent an item just to fill the list.
- Each item covers a DIFFERENT area, chosen from what this essay actually needs:
  content (reasons, examples, staying on topic, repetition), organization (introduction, conclusion,
  transition words), grammar (name the main type of mistake you corrected), word choice or sentence variety.
- Base every item on real problems in THIS essay. Do not give generic advice the essay does not need.
- Talk about PATTERNS and skills, not single words. The student already sees each corrected word
  in red, so do NOT write items like "Change 'go' to 'went'" or "Spell 'because' correctly".
  At most ONE item may be about grammar or spelling, and it should name the type of mistake
  (e.g., "Pay attention to past tense verbs."). Write it ONLY if you actually corrected that type of
  mistake in this essay more than once; if you corrected almost nothing, write no grammar item.
- The suggestions must match the scores (for example, if Structure is low, say which part is
  missing or weak). Use simple words the student can understand. No praise.
- Never tell the student to add or fix something the essay already does well (e.g., do not ask for
  examples if each reason already has one, or for transition words if they are already used).
- If an area already has a full score, do not point out problems in it. For a strong essay, suggest
  a next step that would make it even better (e.g., answer a possible counterargument, explain
  an example in more depth, use more varied sentence structures or more precise words).
"""


def build_messages(essay: str, topic: str | None, grade: int | None) -> list[dict]:
    system = "\n\n".join([
        grader_persona(grade),
        "Scoring rubric:\n" + rubric_text(),
        CORRECTION_RULES,
        SUGGESTION_RULES,
        "Return only JSON with: corrected, scores {structure, content}, suggestions.",
    ])
    topic_line = (
        topic_text(topic)
        if topic else
        "Assignment topic: (not given) - infer it from the essay and judge whether the essay stays on it."
    )
    user = f"{topic_line}\n\nStudent essay:\n{essay}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


# 주제 (2026-11-30): 배치는 같은 숙제·교재 단원 글들에서 찾은 주제를 넘긴다 (programs/essay/topic.py).
# 주제 문장이 "~가 해롭다"여도 아이는 찬성·반대 어느 쪽이든 쓸 수 있다. 반대편 글을 주제에서 벗어났다고 보거나
# 아이 입장을 주제 문장 쪽으로 읽지 않게 한다.
def topic_text(topic: str) -> str:
    return (f"Assignment topic (from the class materials): {topic}\n"
            "Students may agree or disagree with a motion; either side is on topic. "
            "Read the student's own side from the essay (e.g., \"I agree\", \"I disagree\", "
            "\"does more good than harm\"); do not assume it from the topic.\n"
            "Never change the student's side words (agree / disagree, harm / good, for / against) or their "
            "conclusion, even if they seem to contradict the student's reasons.")


# ---- 개선 제안 전용 호출 (2026-11-26) ----
# 첨삭 호출(build_messages)은 그대로 두고 제안만 따로 만든다. 같은 호출에서 제안 지시를 바꾸면 첨삭까지
# 바뀌고 잡던 오류를 놓쳤다 (블라인드 비교 지금 38 : 새 17). 따로 만들면 고친 글을 보고 실제 실수를 짚어서
# 제안이 나아졌다 (블라인드 40편: 분리 18 : 기존 7, 비슷 15). 350편에 약 5분 더 걸린다.
# 영역 목록에 "transition words"를 예로 두면 모델이 거의 모든 글에 연결어 제안을 붙여서 뺐다.
# 2026-11-27: 제안의 70%가 이미 빨간 글씨로 보이는 문법·철자를 되풀이해서, "다음 글을 더 잘 쓰는 법"(이유 설명,
# 예시, 반론, 구성, 표현) 중심으로 바꿨다. 그 글의 내용을 짚게 하고 문법은 같은 실수 3번 이상일 때 1개까지.
# 블라인드 40편: 아이에게 더 도움 새 31 : 기존 9, 맞는 제안 84% (기존 39%), 엉뚱함 9% (기존 10%).
# 아이 의견의 반대편을 설명하라거나 이유를 번호로 잘못 부르는 실수가 있어서 그 두 줄을 넣었다.
# 실존 인물·사건 예시를 요구하면 아이가 지어낼 수 있어서 상상한 상황·일상 예시로 바꿨다 (블라인드 40편: 새 14 : 기존 7, 비슷 19,
# 엉뚱함 22% -> 16%). '제안 종류를 다 다르게'와 '아이 경험 예시'는 시험해 보니 없는 문제를 지어내고 노벨상 같은
# 주제에서 겪을 수 없는 경험을 요구해서 넣지 않았다 (기존 20 : 새 16).
SUGGESTION_ONLY_RULES = """How to write "suggestions" (Suggestions for Improvement):
- The student already sees every corrected mistake in red. The suggestions are NOT for repeating those
  corrections. They tell the student how to make their NEXT essay better as a writer.
- 2 to 4 items. Each item is ONE short sentence (about 10-20 words) telling the student what to do.
- Most items should be about writing skills, chosen from what THIS essay needs most:
  ideas (explain WHY a reason is true, add an example, answer what someone on the other side might say,
  stay on topic, avoid repeating the same point),
  organization (a clear opening that states the opinion, one reason per paragraph, a closing sentence),
  expression (more exact or vivid words, joining short sentences, varying how sentences start).
- When you ask for an example, never ask for a real or famous person, a real discovery, a news event, or a fact
  the student would have to look up (a child may make one up). Instead ask for an example the student can
  write without research: an imagined situation ("imagine a scientist who ..."), an everyday situation, or,
  only when the topic is about the student's own life, something they experienced.
- Make each item specific to THIS essay: mention which reason, example or part of the essay you mean,
  using the student's own topic words (e.g., name the reason that needs more support). An item that could be
  pasted onto any essay is not allowed.
- Grammar: write AT MOST ONE grammar item, and only if the program's mistake list below shows one type
  3 or more times. Write it as a habit to practice (name the type), without quoting words.
  Otherwise write no grammar item at all.
- First decide what the student's opinion is. Every item must help the student support THAT opinion better;
  never ask them to explain or give examples for the opposite side.
- Refer to a reason by what it says (e.g., "your reason about money for research"), never by its number
  ("first", "second", "third"), because essays often number them differently.
- Never ask the student to explain or describe something the essay already explains, or to add something
  the essay already has (see the facts below).
- Match the scores: if Structure or Content is low, say which part is missing or weak. For a strong essay,
  suggest a next step (e.g., answer a counterargument, deepen one example).
- Use simple words a child can understand. No praise."""


class SuggestionOutput(BaseModel):
    suggestions: list[str] = Field(description="2-4 concrete suggestions for improvement, one sentence each.")


# 학년별 제안 (2026-11-27): 2학년과 6학년이 같은 길이(평균 14.5단어)·같은 종류의 제안을 받고 있었다.
# 아이들은 영어가 외국어인 초·중학생이라 낮은 레벨일수록 짧고 쉬운 기본기 제안만 준다. 제안은 영어 그대로.
def suggestion_band(grade: int | None) -> str:
    g = grade or 2
    return "low" if g <= 3 else "mid" if g <= 5 else "high"


MAX_SUGGESTIONS = {"low": 2, "mid": 3, "high": 4}

_LEVEL_RULES = {
    "low": """Grade-level rules (these override the number and length of items above):
- This student is a young beginner who is learning English as a foreign language (U.S. grade 2-3 level).
- Write only 1 or 2 items. Each item has at most 10 words.
- Use only very common, short words a beginner knows. Write a direct, simple instruction
  (e.g., start with "Add", "Write", "Tell", "Use"). Do not use words like "specifically", "describe", "explain why".
- Only basic skills: write full sentences, give a reason with "because", add one more sentence about a reason,
  give a simple example, end with a sentence that says your opinion again.
- Do not ask about the other side's opinion or about paragraphs.""",
    "mid": """Grade-level rules (these override the number and length of items above):
- This student is an elementary school student learning English as a foreign language (U.S. grade 4-5 level).
- Write 2 or 3 items. Each item has at most 15 words, with simple, common words.
- Focus on: explaining why each reason is true, adding an example, a clear opening and closing sentence,
  joining short sentences. Answering the other side only if the essay is already strong.""",
    "high": """Grade-level rules (these override the number and length of items above):
- This student is an older elementary or middle school student learning English as a foreign language
  (U.S. grade 6-7 level).
- Write 2 to 4 items. Each item has at most 20 words.
- You may include deeper skills: answering the other side, one reason per paragraph, more exact words,
  varied sentences.""",
}


def suggestion_level_rules(grade: int | None) -> str:
    return _LEVEL_RULES[suggestion_band(grade)]


def build_suggestion_messages(essay: str, corrected: str, scores: dict, grade: int | None,
                              facts: str = "", mistakes: str = "", topic: str | None = None) -> list[dict]:
    """essay: 양식 정리한 원문, corrected: 안전장치를 거친 첨삭 글, scores: grammar/structure/content,
    facts: 프로그램이 확인한 '이 글이 이미 한 것' (suggest_guard.facts_text),
    mistakes: 프로그램이 센 '실제로 고친 실수 종류' (mistakes.mistakes_text, 2026-11-27)"""
    system = "\n\n".join([
        grader_persona(grade),
        "Scoring rubric:\n" + rubric_text(),
        SUGGESTION_ONLY_RULES,
        suggestion_level_rules(grade),
        'Return only JSON: {"suggestions": [...]}',
    ])
    user = (f"{topic_text(topic) + chr(10) + chr(10) if topic else ''}"
            f"Student essay:\n{essay}\n\n"
            f"The same essay with only the errors fixed (the student sees these fixes in red):\n{corrected}\n\n"
            f"Scores given: Grammar {scores['grammar']}/5, Structure {scores['structure']}/5, "
            f"Content {scores['content']}/10.")
    if facts:
        user += f"\n\n{facts}"
    if mistakes:
        user += f"\n\n{mistakes}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


# ---- 되돌린 문장 재첨삭 (2026-11-30) ----
# 안전장치(guard.py)는 문장에 지어낸 말이 하나라도 있으면 그 문장의 수정을 모두 되돌린다. 그러면 같은 문장의 맞는 교정
# ("a very bed" -> "a very bad")도 잃는다 (2026-11-30 배치: 되돌림 있는 글 26/73). 되돌린 문장만 모아 더 엄격한 지시로
# 한 번 더 고치게 하고, 결과는 다시 안전장치를 거친다.
RETRY_RULES = f"""You fix English sentences written by a young student learning English as a foreign language.
{FIX_RULES}
- STRICT: Fix ONLY spelling, grammar, capitalization, and punctuation mistakes.
  Keep every word the student wrote unless that word itself is wrong.
  Do not add any new noun, verb, adjective, or idea. Do not explain or complete the student's thought.
  You may add or change only small words (a, an, the, is, are, to, of, in, for, it, that, they ...).
- Never add or remove "not", "no", "never", or other negative words.
  If a negative sentence is missing a verb, add the missing small words and keep the negative word:
  "X doesn't harm than good" -> "X doesn't do more harm than good",
  "X does not more harm than good" -> "X does not do more harm than good".
- If a part is too unclear to fix without guessing, leave that part exactly as written.
- Return exactly one fixed sentence for each input sentence, in the same order."""


class RetryOutput(BaseModel):
    sentences: list[str] = Field(description="The fixed sentences, one for each input sentence, same order.")


def build_retry_messages(sentences: list[str]) -> list[dict]:
    numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(sentences, 1))
    return [{"role": "system", "content": RETRY_RULES + '\n\nReturn only JSON: {"sentences": [...]}'},
            {"role": "user", "content": f"Sentences ({len(sentences)}):\n{numbered}"}]


# ---- 입장 판정 (2026-11-30, 12-01 바꿈) ----
# 서론과 결론의 입장이 엇갈리면 고치지 않고 개선 제안으로 알려 준다 (사용자 결정).
# 첨삭에서 고치게 하면 모델이 어느 쪽에 맞출지 잘못 골라 아이의 맞는 결론을 뒤집었다.
# 모든 글을 생각 모드로 판정하면 편당 40초(많은 날 4시간)라서, 글자 규칙에 걸린 글만 이 프롬프트로 다시 본다.
SIDE_RULES = """You check one student essay. The student states an opinion near the beginning and again at the end.
A simple word check found that these two sentences use different side words (agree / disagree, or "more harm than good" / "more good than harm").
Decide whether they really take DIFFERENT sides, by reading what each sentence agrees or disagrees WITH.
  "same"      - both sentences support the same position. Different words can still mean the same side:
                "I agree that AI will help people" and "I disagree that AI will attack people" are the same side.
                Also "same" if one of them is about someone else's opinion ("they disagree", "I respect the agree team").
  "different" - the student clearly takes one side at the beginning and the opposite side at the end
                (e.g., "I agree with the motion that X" ... "In conclusion, I disagree with the motion that X";
                "I think X does more harm than good" ... "In conclusion, X has more advantages than disadvantages").
  "unclear"   - you cannot tell.
Answer "different" only when you are sure. Use the rest of the essay only to understand what each sentence refers to."""


class SideOutput(BaseModel):
    verdict: str = Field(description='"same", "different", or "unclear"')
    reason: str = Field(description="one short sentence")


def build_side_messages(essay: str, first: str, last: str, motion: str | None = None) -> list[dict]:
    """입장 검사 2단계 (programs/essay/stance.py): 글자 규칙에 걸린 두 문장이 정말 다른 쪽인지"""
    head = f"Motion: {motion}\n\n" if motion else ""
    return [{"role": "system", "content": SIDE_RULES + '\n\nReturn only JSON: {"verdict": ..., "reason": ...}'},
            {"role": "user", "content": f"{head}Beginning opinion sentence: {first}\n"
                                        f"Ending opinion sentence: {last}\n\nStudent essay:\n{essay}"}]
