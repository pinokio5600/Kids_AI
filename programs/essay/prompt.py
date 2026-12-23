"""/essay 에서 모델에게 보내는 지시문과 응답 형식.

첨삭 방식 (A): 틀린 것만 고친다. 맞게 쓴 부분은 아이가 쓴 단어·표현을 그대로 둔다.
Grammar 점수·총점·등급 계산과 HTML 생성은 서버가 한다 (모델은 JSON만 반환).
"""
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from core.grammar.rules import FIX_RULES  # 재첨삭 프롬프트용
from programs.essay.rubric import grader_persona, rubric_text


# 답이 중간에 끊기지 않게 (2026-12-21): 모델이 글 안의 여는 따옴표를 \" 대신 " 로 쓰면 JSON 문자열이 거기서 끝난다
# ('The motion "A Nobel ...' -> 'The motion '에서 끝남. 12/21 배치 256편: 첨삭 1편, 제안 2편).
# 여는 따옴표는 공백 뒤에 오므로, 문자열이 공백으로 끝나지 못하게 하면 모델이 \" 나 ' 로 이어 쓴다.
# JSON으로 적힌 글자 기준의 규칙이라 pydantic 검사(pattern=)가 아니라 Ollama에 보내는 형식에만 넣는다.
_JSON_CHAR = r'([^"\\\x00-\x1F]|\\["\\/bfnrt])*'
_NO_CUT = {"pattern": rf'^{_JSON_CHAR}([^"\\\x00-\x1F ,:(]|\\")$'}
# 재첨삭은 문장 조각을 보내기도 해서 쉼표로 끝날 수 있다 -> 공백으로만 못 끝나게
_NO_CUT_PIECE = {"pattern": rf'^{_JSON_CHAR}([^"\\\x00-\x1F ]|\\")$'}


class ModelScores(BaseModel):
    # grammar는 서버가 고친 양으로 계산 (programs/essay/rubric.py grammar_score)
    structure: int
    content: int


class ModelOutput(BaseModel):
    corrected: str = Field(description="The full essay with only the errors fixed.", json_schema_extra=_NO_CUT)
    scores: ModelScores
    suggestions: list[Annotated[str, Field(json_schema_extra=_NO_CUT)]] = Field(
        description="2-4 concrete suggestions for improvement, one sentence each.")


# 에세이 첨삭 규칙 (2026-12-16 다시 정리). /grammar의 공통 규칙(core/grammar/rules.py)을 가져다 쓰지 않고
# 여기에 따로 둔다. 빼기 실험(개발셋 300편, 한 덩어리씩 빼고 다르게 고친 곳 60곳을 가린 채 판정)에서
# 빼도 나빠지지 않은 것은 뺐다:
#   Guam 예시, "불분명하면 최소로", "고친 뒤 다시 확인", "뜻 바꾸지 마라(not 등)", "미완성 문장 채우기",
#   "끝에 다시 읽기", 첨삭 호출 안의 긴 제안 규칙(제안은 따로 부르는 호출이 만든다).
#   다 뺀 판(6,437자 -> 3,347자) vs 이전: 개발셋 18 : 16, 평가셋 1,200편 26 : 16, 최근 배치 222편 10 : 12.
#   뜻 뒤집기(not 지우기 등)는 안전장치(guard.py)가 막는다.
# 남긴 것과 이유 (빼 보니 나빠짐):
#   이름 규칙: 6 : 21 (한글 반 이름 띄어씀, 아이 이름 철자 바꿈). "샘물3M" 예시는 빼고 한영 번역 금지를 넣었다
#     (2026-12-14, 예시가 있으면 영어 반 이름을 한글로 바꿔 씀).
#   "Fix EVERY real error": Gemma는 "아이 단어를 지켜라"를 곧이곧대로 따라 고칠 곳까지 남겼다. 넣고 28 : 2.
#   "틀린 것만", "다시 쓰지 마라", 줄바꿈, 전체 반환: 빼면 과잉 수정·줄 합치기·글 잘림.
# 문구를 바꿔 봤다가 버린 것 (slimB 기준): 줄바꿈 더 엄격히 7 : 20, 다시 읽기 문구 14 : 15,
#   지어내기 금지 9 : 10, 반 이름 예시 바꾸기(대문자 못 고침), 규칙 순서 23 : 16(p=0.34), 비슷한 규칙 합치기 9 : 16,
#   "단수 하나 때문에 It tastes를 They taste로 바꾸지 마라" 15 : 13. 시제·조동사·주어 지키기 18 : 17.
# 지어낸 예시 2개 (2026-12-17 추가): 틀린 것은 다 고치고 아이 말은 그대로 두는 모습을 보여 준다.
#   개발셋 22 : 8 (p=0.016), 평가셋 1,200편 21 : 11. 지금 프롬프트만 고치던 진짜 오류 약 4문장을 놓치고
#   새로 약 45문장을 더 고친다. 예시의 "soccer, and" 때문에 and 앞 쉼표가 늘어난다
#   (평가셋 398 -> 576, 디베이트 첫 줄 "... Minister, and I am here" 183줄 중 39 -> 141). 맞는 교정이라 둔다.
#   쉼표를 뺀 예시는 쉼표가 원래대로(424) 돌아오지만 효과도 사라졌다 (개발셋 15 : 11, 평가셋 22 : 25).
#   예시 단어(park, soccer 등)가 아이 글 첨삭에 섞여 들어간 일은 없었다.
# Because 조각 문장 붙이기 (2026-12-17 추가): 아이들이 이유를 "Because ~." 따로 쓰는데 그대로 남았다.
#   평가셋 1,200편: 남은 조각 문장 109 -> 65 (원문 165), 가린 비교 33 : 30 (Because 관련 곳만 7 : 2),
#   줄 수 바뀐 글 391 -> 362, C 23 -> 20, 속도 같음. 개발셋 14 : 8. because가 두 번 든 문장이
#   3개 늘었고 그중 어색한 것 2개 (이유 안에 이유). 같은 줄일 때만 붙여 줄바꿈 규칙과 부딪히지 않게 했다.
# 그 밖에 이 판(slimB) 위에서 시험하고 버린 것 (개발셋, 바꾼 쪽 : 기준):
#   채점 부분 빼기 17 : 15 (첨삭과 채점이 서로 방해하지 않음), 빠진 주어는 앞뒤 문장 주어로 19 : 19,
#   아이 따옴표 그대로 15 : 23, 이름 예시 Jeju -> Gangnam 16 : 16, 주제 줄의 찬반 문장 빼기 10 : 16,
#   첨삭 규칙을 채점 역할 앞으로 11 : 14 (채점이 짜짐: C 6 -> 19편), thinking 켜기 (한 편 약 170초, 답이 비어 실패).
# 재첨삭 프롬프트(build_retry_messages)는 평가한 그대로 공통 규칙(FIX_RULES)을 쓴다.
CORRECTION_RULES = """How to correct (VERY IMPORTANT):
- Fix ONLY real errors: grammar, spelling, capitalization, punctuation, and missing or
  wrong small words (articles, prepositions, verb forms) that make a sentence incorrect.
- Do NOT rewrite or "improve" sentences that are already correct.
  Keep the student's own words, word choices, and ideas. Do not replace a correct word with a
  "better" one, and do not add new sentences or new information.
- NEVER replace names of people, places, schools, or classes (e.g., "Tom", "Navy 1M", "Jeju"). You may only fix their capitalization and spacing
  (e.g., "navy1m" -> "Navy 1M"). Never insert the student's grade level into the essay.
  Never translate a name between English and Korean.
- Fix EVERY real error in EVERY sentence. Keeping the student's words does NOT mean keeping their
  mistakes. These must always be fixed: verb forms (subject-verb agreement, tense, "can helps",
  "yesterday I go"), wrong prepositions ("interested about"), wrong word forms ("a health food"
  -> "a healthy food"), singular/plural, missing articles, and missing subjects or verbs.
- A sentence that starts with "Because" and has no main clause is a fragment. Join it to the
  sentence before it when both are on the same line: remove the period and write "because".
  Leave "Why? Because ..." as it is.
- Keep the same line breaks and paragraph order as the original.
- Return the WHOLE essay in "corrected", including sentences that needed no changes.

Examples (original -> corrected):
"yesterday i go to park with my freind. we play soccer, it was very fun"
-> "Yesterday I went to the park with my friend. We played soccer, and it was very fun."
"I think robot pet is more better because they dont need food."
-> "I think robot pets are better because they don't need food.\""""

# 첨삭 호출 안의 제안 지시는 한 줄만 둔다. 실제 제안은 따로 부르는 호출(build_suggestion_messages)이 만들고,
# 이 호출의 suggestions는 쓰지 않는다. 긴 규칙을 빼도 첨삭은 나빠지지 않았다 (2026-12-16 빼기 실험).
SUGGESTION_RULES = 'Also write 2-4 short "suggestions" for improvement.'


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
# 아이 입장을 주제 문장 쪽으로 읽지 않게 한다. "입장 단어를 바꾸지 마라" 문장은 빼도 나빠지지 않아 뺐다 (2026-12-16).
def topic_text(topic: str) -> str:
    return (f"Assignment topic (from the class materials): {topic}\n"
            "Students may agree or disagree with a motion; either side is on topic. "
            "Read the student's own side from the essay (e.g., \"I agree\", \"I disagree\", "
            "\"does more good than harm\"); do not assume it from the topic.")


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
    suggestions: list[Annotated[str, Field(json_schema_extra=_NO_CUT)]] = Field(
        description="2-4 concrete suggestions for improvement, one sentence each.")


# 학년별 제안 (2026-11-27): 2학년과 6학년이 같은 길이(평균 14.5단어)·같은 종류의 제안을 받고 있었다.
# 아이들은 영어가 외국어인 초·중학생이라 낮은 레벨일수록 짧고 쉬운 기본기 제안만 준다. 제안은 영어 그대로.
def suggestion_band(grade: int | None) -> str:
    g = grade or 2
    return "low" if g <= 3 else "mid" if g <= 5 else "high"


MAX_SUGGESTIONS = {"low": 2, "mid": 3, "high": 4}

# low: 2026-12-17 "1 or 2 items" -> "2 items" + 기본기를 다 한 글엔 이 글의 한 부분을 짚게 함.
#   학원 양식을 잘 따른 2~3학년 글은 기본기 목록을 이미 다 해서 제안이 0개가 되던 문제.
#   평가셋 1,200편: 제안 0개 글 42 -> 5, 막연한 제안 282 -> 236, 2~3학년 평균 제안 1.42 -> 1.86.
#   개발용 300편 가린 비교 19 : 2 (같음 39). 따라 쓸 다음 단계 예시를 넣은 판은
#   "Use a new word you learned." 를 51번 베껴 버림.
#   2026-12-21 "pick one part" -> "pick at least one part": 잘 쓴 글에서 모델이 한 부분만 쓰고 멈췄다.
#   2~3학년 79편: 제안이 1개인 글 10 -> 2, 제안 내용은 나빠지지 않음.
_LEVEL_RULES = {
    "low": """Grade-level rules (these override the number and length of items above):
- This student is a young beginner who is learning English as a foreign language (U.S. grade 2-3 level).
- Write 2 items. Each item has at most 10 words.
- Use only very common, short words a beginner knows. Write a direct, simple instruction
  (e.g., start with "Add", "Write", "Tell", "Use"). Do not use words like "specifically", "describe", "explain why".
- Only basic skills: write full sentences, give a reason with "because", add one more sentence about a reason,
  give a simple example, end with a sentence that says your opinion again.
- If the essay already does all of these, pick at least one part of THIS essay (a reason, an example, a feeling)
  and tell how to make it better. Name that part.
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
    sentences: list[Annotated[str, Field(json_schema_extra=_NO_CUT_PIECE)]] = Field(
        description="The fixed sentences, one for each input sentence, same order.")


def build_retry_messages(sentences: list[str]) -> list[dict]:
    numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(sentences, 1))
    return [{"role": "system", "content": RETRY_RULES + '\n\nReturn only JSON: {"sentences": [...]}'},
            {"role": "user", "content": f"Sentences ({len(sentences)}):\n{numbered}"}]


# ---- 입장 판정 (2026-11-30, 12-01 바꿈) ----
# 서론과 결론의 입장이 엇갈리면 고치지 않고 개선 제안으로 알려 준다 (사용자 결정).
# 첨삭에서 고치게 하면 모델이 어느 쪽에 맞출지 잘못 골라 아이의 맞는 결론을 뒤집었다.
# 모든 글을 생각 모드로 판정하면 편당 40초(많은 날 4시간)라서, 글자 규칙에 걸린 글만 이 프롬프트로 다시 본다.
# 2026-12-21 사용자 결정: agree/disagree를 거꾸로 쓴 글도 알려 준다. 예전 질문은 "입장이 정말 다른가"만 물어서, 모델이
# "disagree는 잘못 쓴 말이고 속뜻은 같다"고 알아채고도 same으로 답해 안내가 안 나갔다 (12/19~12/21 배치 #45, #78, #134).
# 2026-12-23: wrong_word와 different를 mismatch 하나로 합쳤다 (사용자 결정). 둘 다에 해당하는 글(이유가 편을 바꾸고 결론도
# 거꾸로)에서 모델이 둘 사이를 오가다 생각 토큰 상한에 걸려 답이 비었다 (12-23 배치 #8, #24). 어느 쪽이든 안내는 나간다.
SIDE_RULES = """You check one student debate essay. The student says "agree" or "disagree" about a motion (or says that
something does more harm or more good), gives reasons, and ends with a conclusion.
A simple word check found that the two sentences below may not fit together.
Step 1. Read the reasons. Which position do they support?
Step 2. Check the opening sentence, the conclusion, and the final claim ("Therefore, ..."). Does each one say that same position?
Verdict:
  "same"     - everything fits. Different words can still mean the same side: "I agree that AI will help people" and
               "I disagree that AI will attack people". Also "same" if one sentence is about someone else's opinion
               ("they disagree", "Some people say ...").
  "mismatch" - something does not fit: the opening sentence, the conclusion, or the final claim says the opposite of the
               reasons (the student mixed up "agree" and "disagree" or copied the wrong claim, e.g., "I disagree with the
               motion that dogs are better than cats because dogs are friendly"), or the reasons themselves change sides.
  "unclear"  - you cannot tell.
Decide once and answer. Do not go over the same question again."""


class SideOutput(BaseModel):
    verdict: Literal["same", "mismatch", "unclear"]
    reason: str = Field(description="one short sentence")


def build_side_messages(essay: str, first: str, last: str, motion: str | None = None) -> list[dict]:
    """입장 검사 2단계 (programs/essay/stance.py): 글자 규칙에 걸린 두 문장이 정말 다른 쪽인지"""
    head = f"Motion: {motion}\n\n" if motion else ""
    return [{"role": "system", "content": SIDE_RULES + '\n\nReturn only JSON: {"verdict": ..., "reason": ...}'},
            {"role": "user", "content": f"{head}Beginning opinion sentence: {first}\n"
                                        f"Ending opinion sentence: {last}\n\nStudent essay:\n{essay}"}]
