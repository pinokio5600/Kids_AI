"""원문과 고친 글을 비교해서 아이들이 보는 첨삭 HTML을 만든다.

모델은 HTML을 직접 쓰지 않고, 서버가 여기서 항상 같은 규칙으로 만든다.
  - 지운 부분: 빨간 취소선
  - 추가·수정한 부분: 빨간 굵은 글씨
  - 선생님 메모: 초록 괄호
  - 끝부분: 총평 + 항목별 점수 + 등급
아이들 화면에서 CSS 파일 없이도 보이도록 인라인 style만 쓴다.
"""
import html
import re

from programs.essay.align import opcodes

STYLE_DEL = "color: rgb(255, 0, 0); text-decoration: line-through;"
STYLE_INS = "color: rgb(255, 0, 0); font-weight: bold;"
STYLE_NOTE = "color: rgb(0, 176, 80);"
STYLE_FEEDBACK = "margin-top: 16px; padding-top: 8px; border-top: 1px solid rgb(200, 200, 200);"

# 단어(축약형 포함), 숫자, 그 밖의 기호 하나씩 + 뒤따르는 공백
_TOKEN = re.compile(r"([A-Za-z0-9]+(?:['’][A-Za-z]+)*|[^\sA-Za-z0-9])(\s*)")


def _tokenize(text: str) -> list[tuple[str, str, int]]:
    """(토큰, 뒤 공백, 시작 위치) 목록. 앞쪽 공백은 버린다."""
    return [(m.group(1), m.group(2), m.start()) for m in _TOKEN.finditer(text)]


def _norm(tok: str) -> str:
    return tok.replace("’", "'")


def _esc(text: str) -> str:
    return html.escape(text, quote=False)


def _ws(space: str) -> str:
    """공백을 HTML로: 빈 줄은 문단 구분, 줄바꿈은 <br>"""
    if "\n" not in space:
        return " " if space else ""
    return "<br><br>" if space.count("\n") >= 2 else "<br>"


def _note_positions(corrected: str, notes: list[dict]) -> dict[int, list[str]]:
    """메모를 붙일 위치(고친 글 기준 문자 위치) -> 메모 목록"""
    pos: dict[int, list[str]] = {}
    for n in notes or []:
        anchor = (n.get("after") or n.get("quote") or "").strip()
        i = corrected.find(anchor) if anchor else -1
        at = i + len(anchor) if i >= 0 else len(corrected)
        pos.setdefault(at, []).append(n["text"])
    return pos


def _moved_period(a, b, i: int, j: int) -> bool:
    """원문은 줄을 바꾸고 맨 앞에 찍은 마침표, 첨삭은 앞 말에 붙인 마침표 (같은 토큰 a[i] == b[j])"""
    return a[i][0] == "." and i > 0 and j > 0 and "\n" in a[i - 1][1] and "\n" not in b[j - 1][1]


def render_body(original: str, corrected: str, notes: list[dict] | None = None) -> str:
    a = _tokenize(original.strip())
    b = _tokenize(corrected.strip())
    corrected = corrected.strip()
    note_at = _note_positions(corrected, notes or [])
    pending = sorted(note_at)

    out: list[str] = []

    def emit_notes(upto: int):
        while pending and pending[0] <= upto:
            for text in note_at.pop(pending.pop(0)):
                out.append(f' <span style="{STYLE_NOTE}">({_esc(text)})</span>')

    ops = []
    moved_at = set()  # 줄 맨 앞에서 앞 줄 끝으로 옮긴 마침표 (고친 글 토큰 번호)
    for op, i1, i2, j1, j2 in opcodes([_norm(t[0]) for t in a], [_norm(t[0]) for t in b]):
        # 줄 맨 앞 마침표를 앞 줄 끝으로 옮긴 것("talents\n.For" -> "talents.\nFor", punct._line_start_period)은
        # 같은 토큰이라 원문 줄 모양대로 찍으면 안 보인다 -> 앞 줄 끝에 넣고 줄 맨 앞 것은 지운 것으로 (2026-12-24).
        # 앞 말이 그대로이거나 고친 말일 때만 (바로 앞에서 다른 마침표를 지웠으면 "~~.~~<br>."처럼 원래대로 둔다)
        moved = [] if op != "equal" else \
            [d for d in range(i2 - i1) if _moved_period(a, b, i1 + d, j1 + d)
             and (d > 0 or bool(ops) and ops[-1][0] in ("equal", "replace"))]
        # 줄 끝 마침표 + 다음 줄 첫 글자 대문자("dogs\nthey" -> "dogs.\nThey")는 마침표를 따로 떼어
        # 넣은 것으로 본다. 그래야 마침표가 앞 줄 끝에 붙는다
        if op == "replace" and j2 - j1 > 1 and b[j1][0] in ".!?" and i1 > 0 and "\n" in a[i1 - 1][1]:
            ops += [("insert", i1, i1, j1, j1 + 1), ("replace", i1, i2, j1 + 1, j2)]
        elif moved:
            i, j = i1, j1
            for d in moved:
                moved_at.add(j1 + d)
                if i < i1 + d:
                    ops.append(("equal", i, i1 + d, j, j1 + d))
                ops += [("insert", i1 + d, i1 + d, j1 + d, j1 + d + 1),
                        ("delete", i1 + d, i1 + d + 1, j1 + d + 1, j1 + d + 1)]
                i, j = i1 + d + 1, j1 + d + 1
            if i < i2:
                ops.append(("equal", i, i2, j, j2))
        else:
            ops.append((op, i1, i2, j1, j2))
    deferred = ""  # 앞 단어에서 미룬 원문 줄바꿈
    for n, (op, i1, i2, j1, j2) in enumerate(ops):
        # 바로 뒤에 새로 넣은 것(줄 끝에 붙인 마침표 등)이 있으면 원문 줄바꿈은 그 뒤로 미룬다
        insert_next = n + 1 < len(ops) and ops[n + 1][0] == "insert"
        if op in ("delete", "replace"):
            deleted = re.sub(r"\s+", " ", "".join(t + s for t, s, _ in a[i1:i2])).strip()
            is_word = deleted[:1].isalnum()
            last = next((piece for piece in reversed(out) if piece), "")
            if not is_word and last == " ":
                # 지운 게 쉼표 같은 기호면 앞 단어에 붙여서 보여준다: "water,̶ and"
                out[len(out) - 1 - out[::-1].index(" ")] = ""
                lead, trail = "", " "
            else:
                # 지운 단어는 앞뒤 단어와 띄어서 보여준다: "Today ~~i~~ I", "~~Becase~~ I"
                # 하이픈 바로 뒤는 붙인다: "e-~~booksare~~ books are" ("e- books"로 보였다, 2026-12-09)
                lead = " " if is_word and last and not last.endswith((" ", "<br>", "-")) else ""
                # 뒤에 오는 게 마침표·쉼표 같은 기호면 띄우지 않는다: "delicious ~~is great taste~~."
                # 기호를 기호로 바꿀 때도: "Pets"~~/~~." (둘 다 " ."로 보였다, 2026-12-09)
                closing = j1 < len(b) and b[j1][0] in ".,!?;:)]}"
                if op == "replace":
                    trail = "" if closing and not is_word else " "
                else:
                    trail = " " if is_word and j1 < len(b) and not closing else ""
            # 줄 끝에서 지운 것이면 그 뒤 원문 줄바꿈을 지킨다: "screentime.~~.~~<br>For" (앞 단어는 원문대로
            # 줄바꿈 없이 찍히므로 여기서 안 넣으면 두 줄이 붙는다, 2026-12-09)
            if op == "delete" and j1 < len(b) and "\n" in a[i2 - 1][1]:
                trail = _ws(a[i2 - 1][1])
            out.append(f'{lead}<span style="{STYLE_DEL}">{_esc(deleted)}</span>{trail}')
        for k in range(j1, j2):
            tok, space, start = b[k]
            if op == "equal":
                out.append(_esc(tok))
                # 모델이 줄바꿈을 빼먹거나 빈 줄을 더 넣어도(지시 위반) 바뀌지 않은 단어 뒤에서는 원문 줄 모양을 지킨다
                orig_space = a[i1 + k - j1][1]
                if "\n" in orig_space or "\n" in space:
                    # 줄 끝에 마침표를 넣으면 원문 줄바꿈을 여기 붙이면 "."이 다음 줄 맨 앞에 혼자 찍힌다 (2026-12-01)
                    if k == j2 - 1 and insert_next and "\n" not in space:
                        deferred = orig_space
                    else:
                        # 모델이 줄을 바꾼 자리가 원문에는 띄어쓰기도 없던 곳("like.")인데 바로 뒤에 새 낱말을 넣으면
                        # 앞말에 붙어 보인다 ("I like**pancakes**.", 2026-12-29 점검) -> 한 칸 띄운다
                        glued = not orig_space and k == j2 - 1 and insert_next and b[j2][0][:1].isalnum()
                        space = " " if glued else orig_space
            else:
                out.append(f'<span style="{STYLE_INS}">{_esc(tok)}</span>')
                # 고친 부분이 줄 끝에 걸쳐 있으면, 고친 마지막 단어 뒤에 원문 줄바꿈을 붙인다
                if k == j2 - 1 and i2 > i1 and "\n" in a[i2 - 1][1] and "\n" not in space:
                    # 바로 뒤에 줄 끝 마침표를 넣으면 줄바꿈은 그 뒤로 미룬다 ("with ~~ai~~ AI.<br>", 2026-12-24)
                    if insert_next and b[j2][0] in ".!?":
                        deferred = a[i2 - 1][1]
                    else:
                        space = a[i2 - 1][1]
                # 줄 끝에 새로 넣은 것이면, 앞 단어에서 미룬 원문 줄바꿈을 넣은 것 뒤에 붙인다
                elif k == j2 - 1 and op == "insert" and deferred:
                    # 옮긴 마침표 뒤는 원문 줄 모양대로 (모델이 넣은 빈 줄로 "." 앞뒤가 벌어지지 않게)
                    if "\n" not in space or k in moved_at:
                        space = deferred
                    deferred = ""
            emit_notes(start + len(tok))
            out.append(_ws(space))
    emit_notes(len(corrected) + 1)
    body = "".join(out)
    # 같은 스타일 span이 연달아 있으면 합친다 (공백 포함)
    for style in (STYLE_INS, STYLE_DEL):
        prev = None
        while prev != body:
            prev = body
            body = re.sub(
                rf'(<span style="{re.escape(style)}">[^<]*)</span>(\s?)<span style="{re.escape(style)}">',
                r"\1\2", body)
    return body


def render_feedback(rubric: dict | None, grade: str | None,
                    suggestions: list[str] | None = None) -> str:
    parts = []
    if suggestions:
        parts.append(f"<p><b>Suggestions for Improvement</b>: {_esc(' '.join(suggestions))}</p>")
    if rubric:
        items = []
        for key, label, full in (("grammar", "Grammar", 5), ("structure", "Structure", 5),
                                 ("content", "Content", 10), ("total", "Total", 20)):
            if rubric.get(key) is not None:
                items.append(f"{label} {rubric[key]}/{full}")
        parts.append(f"<p>{' · '.join(items)}</p>")
    if grade:
        parts.append(f"<p><b>Grade: {_esc(grade)}</b></p>")
    if not parts:
        return ""
    return f'<div style="{STYLE_FEEDBACK}">{"".join(parts)}</div>'


def render(original: str, corrected: str, notes: list[dict] | None = None,
           rubric: dict | None = None, grade: str | None = None,
           suggestions: list[str] | None = None) -> str:
    return (f"<div>{render_body(original, corrected, notes)}</div>"
            f"{render_feedback(rubric, grade, suggestions)}")
