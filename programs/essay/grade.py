"""에세이 첨삭·채점: 모델 호출 -> 점수 보정 -> 아이용 HTML 생성."""
import os
import re

from fastapi import HTTPException
from pydantic import BaseModel, ValidationError

from core.llm import DEFAULT_MODEL, NUM_CTX, ollama_chat
from programs.essay.clean import (hide_korean_lines, is_korean_essay, restore_korean_lines, strip_scaffolding,
                                  unescape_angles)
from programs.essay.guard import SENTENCE_RULES, RevertedEdit, guard
from programs.essay.mistakes import mistake_types, mistakes_text
from programs.essay.prompt import (MAX_SUGGESTIONS, ModelOutput, RetryOutput, SideOutput, SuggestionOutput,
                                   build_messages, build_retry_messages, build_side_messages,
                                   build_suggestion_messages, suggestion_band)
from programs.essay.punct import fix_punct
from programs.essay.render import render
from programs.essay.salvage import find_sentence, keep_start_case, norm_sentence, retry_problem, salvage_reverted
from programs.essay.rubric import (DEFAULT_GRADE, KOREAN_ESSAY_SCORES, clamp, grade_for_level, grammar_score,
                                   letter_grade, total)
from programs.essay.stance import lexical_conflict, restated_motion, written_motion
from programs.essay.suggest_guard import facts_text, filter_suggestions
from programs.essay.terms import (fix_class_number, fix_class_spacing, fix_name_slot,
                                  fix_heading, fix_line_number, keep_un_negation)


class EssayScores(BaseModel):
    grammar: int
    structure: int
    content: int
    total: int


class EssayResponse(BaseModel):
    html: str                 # 아이들 화면에 그대로 보여줄 첨삭 HTML (인라인 style)
    corrected: str            # 고친 글 (텍스트)
    essay: str                # 양식 정리 후 원문 (비교 기준)
    scores: EssayScores
    grade: str                # A / B / C (총점으로 서버가 계산)
    suggestions: list[str]    # Suggestions for Improvement (한 문장씩)
    # 안전장치가 되돌린 수정 (뜻이 뒤집히거나 내용을 지어낸 것). 비어 있지 않으면 선생님 확인 권장
    reverted_edits: list[RevertedEdit]
    us_grade: int             # 채점에 적용한 미국 학년
    model: str
    # 되돌린 문장을 엄격한 지시로 다시 고친 결과 (2026-11-30). kept=False면 다시 걸려서 원문을 뒀다
    retried: list[dict] = []
    # 재첨삭 전 1차 첨삭에서 안전장치가 되돌린 수정 (reverted_edits는 재첨삭 뒤 최종). 배치 검토용 (programs/essay/details.py)
    first_reverted: list[RevertedEdit] = []
    # 되돌린 문장에서 살린 작은 교정 [{original, attempt, salvaged}] (2026-12-14). 배치 검토용
    salvaged: list[dict] = []


def _shouted(original: str, fixed: str) -> bool:
    """소문자로 쓴 단어를 대문자로만 바꿈 ("improve dr." -> "improve DR.", 평가셋 6691989)"""
    low = {w for w in re.findall(r"[A-Za-z]{2,}", original) if not w.isupper()}
    return any(w.isupper() and w not in low and any(w.lower() == x.lower() for x in low)
               for w in re.findall(r"[A-Za-z]{2,}", fixed))


async def retry_reverted(text: str, corrected: str, reverted: list[RevertedEdit], model: str
                         ) -> tuple[str, list[RevertedEdit], list[dict]]:
    """문장째 되돌린 문장만 한 번의 호출로 다시 고친 뒤 안전장치를 다시 거친다.
    실패하거나 답 개수가 안 맞으면 처음 결과 그대로"""
    targets, firsts, origs = [], [], []
    for e in reverted:
        o = e.original.strip()
        # 되돌린 문장에도 대소문자 교정은 남아 있어서("because" -> "Because") 대소문자를 무시하고 찾는다.
        # 띄어쓰기도 무시한다 (줄을 꺾어 쓴 문장, 쉼표를 붙여 쓴 문장: salvage.py find_sentence)
        m = find_sentence(o, corrected, re.I)
        # 짝 안 맞는 "["는 과제 양식 조각이라 보내지 않는다 ("[purpose of the holiday ?" -> "What is the purpose ..." 지어냄)
        if set(e.reason.split(", ")) & set(SENTENCE_RULES) and any(ch.isalpha() and ch.isascii() for ch in o) \
                and o.count("[") == o.count("]") and m and m.group() not in targets:
            targets.append(m.group())
            firsts.append(e.corrected)
            origs.append(o)
    if not targets:
        return corrected, reverted, []
    payload = {
        "model": model,
        "messages": build_retry_messages(targets),
        "stream": False,
        "think": False,
        "format": RetryOutput.model_json_schema(),
        "options": {"num_ctx": NUM_CTX, "temperature": 0, "seed": 0},
    }
    try:
        fixed = RetryOutput.model_validate_json(await ollama_chat(payload, timeout=300)).sentences
    except (HTTPException, ValidationError):
        return corrected, reverted, []
    if len(fixed) != len(targets):
        return corrected, reverted, []
    new = corrected
    attempts = [f.strip() for f in fixed]
    # 재첨삭만 따로 보는 검사 (programs/essay/salvage.py retry_problem): 내용어 순서가 바뀌거나 새 사람 주어를 넣거나
    # 원문에도 1차 첨삭에도 없던 내용어를 넣으면 버린다
    problems = [None if not f or _shouted(o, f) else retry_problem(o, f, fa)
                for o, f, fa in zip(targets, attempts, firsts)]
    fixed = [f if f and not _shouted(o, f) and not p else o for o, f, p in zip(targets, attempts, problems)]
    for o, f, og in zip(targets, fixed, origs):
        if f != o:
            k = new.find(o)
            if k < 0:
                continue
            # 문장만 보고 올린 첫 대문자는 글 속 앞이 문장 끝일 때만 (salvage.py keep_start_case)
            new = new[:k] + keep_start_case(new[:k], og, f) + new[k + len(o):]
    new_corrected, new_reverted = guard(text, new)
    still = {norm_sentence(e.original) for e in new_reverted}
    log = [{"original": o, "retry": a or o, "kept": f != o and norm_sentence(o) not in still,
            **({"rejected": p} if p else {})}
           for o, a, f, p in zip(targets, attempts, fixed, problems)]
    return new_corrected, new_reverted, log


_MOTION_IN_TOPIC = re.compile(r'Motion: "(.+?)"')
SIDE_MESSAGES = {
    # agree/disagree나 결론 문장을 거꾸로 쓴 글, 이유가 중간에 편을 바꾸는 글 (2026-12-21, 12-23 하나로 합침: 사용자 결정)
    # 주제를 반대로 옮겨 쓴 글도 있어서 "주제를 다시 읽어 보라"고 한다
    "mismatch": "Check your side: read the motion again. Your opinion sentences and your reasons do not all support the same side.",
}
SIDE_MAX_TOKENS = 4096  # 보통 1,500~1,800. 같은 생각을 되풀이하면 끊는다 (12/17~12/19 배치에서 하루 한 편씩 180초)


async def side_mismatch(essay: str, topic: str | None, model: str) -> str | None:
    """서론과 결론의 입장이 엇갈리면 개선 제안 한 문장 (2026-11-30 사용자 결정: 고치지 않고 알려 준다).
    1단계 글자 규칙(stance.py)에 걸린 글만 2단계로 생각 모드가 뜻을 읽고 판정한다 (2026-12-01 사용자 결정).
    지난 일주일 1374편 중 6편이 걸렸다 (하루 0~2편, 편당 40초 안팎).
    2026-12-21: essay는 첨삭본. 이유는 한쪽인데 agree/disagree나 결론을 거꾸로 쓴 글도 알려 준다 (12-23 판정 mismatch 하나로)"""
    if os.getenv("ESSAY_SIDE_CHECK") != "1":
        return None
    hit = lexical_conflict(essay)
    if not hit:
        # 반대한다면서 결론에 모의 주제를 그대로 쓴 글 (2026-12-09 추가: 2주 1064편 중 4편)
        hit = restated_motion(essay, topic)
        if not hit:
            return None
    # 아이가 글에 옮겨 쓴 주제로 판정한다. 숙제 주제와 반대로 옮겨 쓴 글에 숙제 주제를 같이 주면 모델이 두 주제 사이에서
    # 생각을 되풀이하다 답을 못 내거나 글마다 다르게 판정했다 (2026-12-21, 12월 배치 36편 중 8편이 답 없음)
    m = _MOTION_IN_TOPIC.search(topic or "")
    motion = written_motion(essay, hit[0]) or (m.group(1) if m else None)
    payload = {
        "model": model,
        "messages": build_side_messages(essay, hit[0], hit[1], motion),
        "stream": False,
        "think": True,
        "format": SideOutput.model_json_schema(),
        "options": {"num_ctx": NUM_CTX, "num_predict": SIDE_MAX_TOKENS, "temperature": 0, "seed": 0},
    }
    try:
        out = SideOutput.model_validate_json(await ollama_chat(payload, timeout=300))
    except (HTTPException, ValidationError):
        return None
    return SIDE_MESSAGES.get(out.verdict)


KOREAN_ESSAY_SUGGESTION = "Please write your essay in English."


def korean_essay_response(text: str, us_grade: int, model: str) -> EssayResponse:
    """한글로 쓴 글: 첨삭하지 않고 최저 점수와 영어로 쓰라는 안내만 준다 (2026-12-28 사용자 결정). 모델을 부르지 않는다"""
    rubric = {**KOREAN_ESSAY_SCORES, "total": total(KOREAN_ESSAY_SCORES)}
    grade = letter_grade(rubric["total"])
    suggestions = [KOREAN_ESSAY_SUGGESTION]
    return EssayResponse(html=render(text, text, None, rubric, grade, suggestions), corrected=text, essay=text,
                         scores=EssayScores(**rubric), grade=grade, suggestions=suggestions, reverted_edits=[],
                         us_grade=us_grade, model=model)


async def grade_essay(essay: str, topic: str | None = None, level_name: str | None = None,
                      model: str | None = None, think: bool = False) -> EssayResponse:
    """에세이를 첨삭(틀린 것만 고침)하고 채점해서 아이용 HTML과 함께 반환."""
    essay = unescape_angles(essay)
    us_grade = grade_for_level(level_name) or DEFAULT_GRADE
    model = model or DEFAULT_MODEL
    # 양식 정리보다 먼저 본다: 한글로만 된 줄은 안내문으로 보고 지워져서 글이 통째로 비기도 한다
    if is_korean_essay(essay):
        return korean_essay_response(essay.strip(), us_grade, model)
    text = strip_scaffolding(essay)
    if not text:
        raise HTTPException(status_code=422, detail="과제 양식을 빼고 나니 에세이 내용이 없습니다.")
    # 한글 문장 줄은 모델에 보내지 않고 첨삭 뒤 제자리에 끼운다 (programs/essay/clean.py hide_korean_lines)
    model_text, hidden = hide_korean_lines(text)
    if not model_text.strip():
        model_text, hidden = text, {}
    payload = {
        "model": model,
        "messages": build_messages(model_text, topic, us_grade),
        "stream": False,
        "think": think,
        "format": ModelOutput.model_json_schema(),
        # 같은 글이면 같은 결과가 나오도록 무작위성 제거
        "options": {"num_ctx": NUM_CTX, "temperature": 0, "seed": 0},
    }
    content = await ollama_chat(payload, timeout=600)
    try:
        out = ModelOutput.model_validate_json(content)
    except ValidationError:
        raise HTTPException(status_code=502, detail=f"모델 응답 형식이 잘못됐습니다: {content[:500]}")

    model_out = out.corrected.strip()
    # 모델이 줄바꿈을 글자 "\n"으로 쓰는 경우가 있다 (아이 화면에 \n이 그대로 보였다, 2026-11-30 평가 1/440)
    if "\\n" in model_out and "\\n" not in model_text:
        model_out = model_out.replace("\\n", "\n")
    # 줄 수가 달라 자리를 못 찾으면 한글 줄 없는 첨삭을 그대로 넘긴다 (안전장치가 한글 줄 삭제를 문장째 되돌린다)
    model_out = restore_korean_lines(model_out, hidden, model_text) or model_out
    corrected, reverted = guard(text, model_out)
    first_reverted = reverted
    corrected, reverted, retried = await retry_reverted(text, corrected, reverted, model)
    # 원문으로 남은 문장에서 안전한 작은 교정(철자·꼴·띄어쓰기·대소문자·관사·쉼표)만 살린다 (programs/essay/salvage.py)
    corrected, salvaged = salvage_reverted(corrected, first_reverted, reverted, retried)
    # un- 부정어에서 un-만 떨어져 뜻이 뒤집힌 것 되돌리기 ("unimportant" -> "important", "unvaluable" -> "invaluable")
    corrected = keep_un_negation(text, corrected)
    # 비어 있는 이름 칸 ("my name is  and"): 모델이 넣은 말 대신 [your name]으로 이름이 빠졌다고 알려 준다
    corrected = fix_name_slot(text, corrected)
    # 원문에 없는 반 번호를 지어 넣은 것 빼기 ("lm navym" -> "Navy 1M" -> "Navy M"), 아이가 쓴 번호를 바꾼 것 되돌리기.
    # 띄어쓰기 규칙보다 먼저: 되돌린 번호도 아이가 붙여 썼으면 붙인다 ("Nany2m" -> "Navy 1M" -> "Navy 2M" -> "Navy2M")
    corrected = fix_class_number(text, corrected)
    # 붙여 쓴 반 이름은 띄우지 않는다 ("nevy3M" -> "Navy3M", programs/essay/terms.py)
    corrected = fix_class_spacing(text, corrected)
    # 문장마다 매긴 줄 번호를 모델이 당기거나 민 것 되돌리기 ("6. Also" -> "5. Also", programs/essay/terms.py)
    corrected = fix_line_number(text, corrected)
    # 문장부호·대소문자 실수 (따옴표 종류, ", But", ". we", 줄 끝 관사 등)는 마지막에 규칙으로 (programs/essay/punct.py)
    corrected = fix_punct(text, corrected)
    # 모델이 지운 단락 제목([Body], ♡ Introduction, (Rebuttal)) 되살리기: 맨 마지막에 원문 그대로 넣는다 (programs/essay/terms.py)
    corrected = fix_heading(text, corrected)
    # grammar는 모델이 고친 양으로 서버가 계산 (programs/essay/rubric.py grammar_score)
    scores = clamp({**out.scores.model_dump(), "grammar": grammar_score(text, corrected)})
    total_score = total(scores)
    grade = letter_grade(total_score)
    rubric = {**scores, "total": total_score}
    # 개선 제안은 고친 글과 점수를 보고 따로 만든다 (첨삭 호출이 함께 낸 제안은 이 호출이 실패할 때만 쓴다).
    # 제안 호출에는 프로그램이 센 '실제로 고친 실수 종류'를 같이 준다 (programs/essay/mistakes.py)
    # 글이 이미 잘한 것을 하라는 제안(연결어·예시·결론·쉼표)은 지운다 (programs/essay/suggest_guard.py)
    raw = [x.strip() for x in out.suggestions if x.strip()]
    try:
        sug_payload = {
            "model": model,
            "messages": build_suggestion_messages(text, corrected, scores, us_grade, facts_text(text),
                                                  mistakes_text(mistake_types(text, corrected)), topic),
            "stream": False,
            "think": False,
            "format": SuggestionOutput.model_json_schema(),
            "options": {"num_ctx": NUM_CTX, "temperature": 0, "seed": 0},
        }
        sug = SuggestionOutput.model_validate_json(await ollama_chat(sug_payload, timeout=300))
        raw = [x.strip() for x in sug.suggestions if x.strip()] or raw
    except (HTTPException, ValidationError):
        pass
    suggestions, _ = filter_suggestions(text, raw, corrected)
    # 입장이 서로 안 맞으면 첫 제안으로 알려 준다 (학년별 개수 제한에 잘리지 않게 맨 앞)
    # 아이가 화면에서 보는 첨삭본으로 본다: 철자가 고쳐져 있고, 이미 고쳐진 낱말을 또 지적하지 않는다
    side = await side_mismatch(corrected, topic, model)
    if side:
        suggestions = [side] + suggestions
    suggestions = suggestions[:MAX_SUGGESTIONS[suggestion_band(us_grade)]]  # 학년별 개수 (낮은 레벨은 2개까지)
    return EssayResponse(
        html=render(text, corrected, None, rubric, grade, suggestions),
        corrected=corrected,
        essay=text,
        scores=EssayScores(**rubric),
        grade=grade,
        suggestions=suggestions,
        reverted_edits=reverted,
        us_grade=us_grade,
        model=model,
        retried=retried,
        first_reverted=first_reverted,
        salvaged=salvaged,
    )
