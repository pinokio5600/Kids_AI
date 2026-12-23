"""에세이 배치가 처리한 글을 DB에서 꺼내 HTML로 보기 (읽기만 한다).

사용법 (저장소 루트에서):
  .venv/bin/python scripts/essay_export.py                 # 오늘 배치
  .venv/bin/python scripts/essay_export.py --date 2026-11-25
  .venv/bin/python scripts/essay_export.py --log run.log --name 2026-12-03_수동   # 손으로 돌린 배치 (출력을 파일로 저장해 둔 것)
  .venv/bin/python scripts/essay_export.py --date 2026-12-05 --until 2026-12-07 --name 2026-12-07   # 여러 날을 한 파일로

대상 글 id와 점수는 그날 배치 로그(journalctl -u essay-batch)에서 읽는다.
결과: data/essay/exports/<날짜>.html (브라우저로 열기. eval_essay.py compare와 같은 카드 모양:
원문 / AI 첨삭 = DB에 저장된 HTML 그대로, 아이 화면과 같음)
안전장치가 막은 수정과 재첨삭 내용은 data/essay/batch_details 기록이 있는 글만 카드 아래에 보인다
(2026-12-04부터 배치·essay_redo가 남긴다. 그 전 배치는 essay_redo.py --dry-run으로 재현하면 dry-run 기록으로 보인다)
"""
import argparse
import datetime as dt
import html
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

from programs.essay import details, store  # noqa: E402

# 안전장치 이유 (programs/essay/guard.py)
REASONS = {"negation": "주장 뒤집힘", "added_words": "내용 덧붙임", "deleted_words": "내용 삭제", "quote": "따옴표",
           "name": "이름", "korean": "한글 문장", "korean_word": "한글 단어", "number": "숫자 바뀜"}


def _reasons(s: str) -> str:
    return ", ".join(REASONS.get(x, x) for x in s.split(", "))


def details_html(d: dict | None) -> str:
    """안전장치가 막은 수정과 재첨삭 (data/essay/batch_details, programs/essay/details.py). 아무 일 없으면 빈 칸"""
    if not d or not (d["first_reverted"] or d["retried"] or d["reverted"] or d.get("salvaged")):
        return ""
    e = html.escape
    parts = []
    if d["first_reverted"]:
        rows = "".join(f"<tr><td>{e(_reasons(x['reason']))}</td><td>{e(x['original'])}</td>"
                       f"<td class='bad'>{e(x['corrected'])}</td></tr>" for x in d["first_reverted"])
        parts.append("<h4>1차 첨삭에서 안전장치가 막은 수정</h4><table><tr><th>이유</th><th>원문</th>"
                     f"<th>모델이 고치려던 문장 (적용 안 됨)</th></tr>{rows}</table>")
    if d["retried"]:
        rej = {"reordered": " - 내용어 순서 바뀜", "new_person": " - 새 주어", "new_meaning": " - 1차 첨삭에도 없던 새 낱말"}
        rows = "".join(f"<tr><td>{'살림' if x['kept'] else '버림 (원문 유지)'}{rej.get(x.get('rejected'), '')}</td>"
                       f"<td>{e(x['original'])}</td>"
                       f"<td>{e(x['retry'])}</td></tr>" for x in d["retried"])
        parts.append("<h4>재첨삭</h4><table><tr><th>결과</th><th>보낸 문장</th><th>재첨삭 결과</th></tr>"
                     f"{rows}</table>")
    if d["reverted"] and d["reverted"] != d["first_reverted"]:
        rows = "".join(f"<tr><td>{e(_reasons(x['reason']))}</td><td>{e(x['original'])}</td>"
                       f"<td class='bad'>{e(x['corrected'])}</td></tr>" for x in d["reverted"])
        parts.append("<h4>최종으로 되돌린 수정</h4><table><tr><th>이유</th><th>원문</th>"
                     f"<th>모델이 고치려던 문장 (적용 안 됨)</th></tr>{rows}</table>")
    if d.get("salvaged"):
        rows = "".join(f"<tr><td>{e(x['original'])}</td><td>{e(x['attempt'])}</td><td>{e(x['salvaged'])}</td></tr>"
                       for x in d["salvaged"])
        parts.append("<h4>되돌린 문장에서 살린 작은 교정</h4><table><tr><th>원문</th><th>모델이 고치려던 문장</th>"
                     f"<th>아이 화면 (철자·꼴·띄어쓰기·대소문자·관사·쉼표만)</th></tr>{rows}</table>")
    src = {"batch": "배치", "redo": "다시 첨삭(essay_redo)"}.get(d["source"], d["source"])
    note = " · <b>dry-run으로 재현한 기록 (DB 저장본과 다를 수 있음)</b>" if d["dry_run"] or not d["saved"] else ""
    return f"""
  <div class="guard"><p class="meta">안전장치 기록: {e(src)} {e(d['ts'])}{note}</p>{''.join(parts)}</div>"""


LINE =re.compile(r"\[(\d+)/\d+\] id=(\d+) ([\d.]+)s (\S+) (\d+)/20(?: 되돌림 (\d+))?")


def batch_log(day: dt.date, log_file: str | None = None) -> list[dict]:
    if log_file:  # 손으로 돌린 배치는 journalctl에 없다
        out = Path(log_file).read_text(encoding="utf-8")
    else:
        nxt = day + dt.timedelta(days=1)
        out = subprocess.run(["journalctl", "-u", "essay-batch.service", "--since", f"{day} 00:00",
                              "--until", f"{nxt} 00:00", "--no-pager", "-o", "cat"],
                             capture_output=True, text=True, check=True).stdout
    rows = []
    for line in out.splitlines():
        m = LINE.search(line)
        if m:
            rows.append({"id": int(m[2]), "seconds": float(m[3]), "grade_log": m[4],
                         "score": int(m[5]), "reverts": int(m[6] or 0)})
    return rows


def main():
    p = argparse.ArgumentParser(description="에세이 배치 결과 HTML로 보기")
    p.add_argument("--date", default=str(dt.date.today()), help="배치 날짜 YYYY-MM-DD (기본 오늘)")
    p.add_argument("--log", help="journalctl 대신 이 파일에서 배치 출력을 읽는다 (손으로 돌린 배치)")
    p.add_argument("--until", help="이 날짜까지 여러 날 배치를 한 파일로 합친다 (YYYY-MM-DD, --date부터)")
    p.add_argument("--name", help="결과 파일 이름 (기본: 날짜)")
    args = p.parse_args()
    day = dt.date.fromisoformat(args.date)
    last = dt.date.fromisoformat(args.until) if args.until else day
    if args.until and args.log:
        sys.exit("--until과 --log는 같이 쓸 수 없습니다.")
    name = args.name or (str(day) if last == day else f"{day}_{last}")

    load_dotenv(ROOT / ".env")
    logged = []
    for i in range((last - day).days + 1):
        d = day + dt.timedelta(days=i)
        logged += [{**r, "day": d} for r in batch_log(d, args.log)]
    if not logged:
        sys.exit(f"{day}~{last} 배치 로그에 처리한 글이 없습니다.")
    conn = store.connect()
    db = {r["id"]: r for r in store.fetch_results(conn, [r["id"] for r in logged])}

    out_dir = ROOT / "data" / "essay" / "exports"
    out_dir.mkdir(parents=True, exist_ok=True)
    det = details.load({r["id"] for r in logged})
    cards, scores, grades = [], [], {}
    multi = last != day
    for n, r in enumerate(logged, 1):
        if multi and (n == 1 or logged[n - 2]["day"] != r["day"]):
            cnt = sum(1 for x in logged if x["day"] == r["day"])
            cards.append(f'\n<h2 class="day">{r["day"]} 배치 ({cnt}편)</h2>')
        d = db.get(r["id"], {})
        edited = " · <b>이후 선생님 수정</b>" if d.get("edited_by_teacher") else ""
        reverts = f" · 배치 때 되돌림 {r['reverts']}" if r["reverts"] else ""
        # 점수는 DB 첨삭본에서 읽는다 (scripts/essay_redo.py로 다시 저장했으면 배치 로그 점수와 다르다)
        m = re.search(r"Total (\d+)/20", d.get("rewriting") or "")
        score = int(m[1]) if m else r["score"]
        scores.append(score)
        g = (d.get("eval") or r["grade_log"]).strip()
        grades[g] = grades.get(g, 0) + 1
        cards.append(f"""
<section id="n{n}">
  <h3>#{n} · id {r['id']} · {html.escape(d.get('level') or '')}</h3>
  <p class="meta">등급 {html.escape(d.get('eval') or r['grade_log'])} · {score}/20{reverts}{edited} · {r['seconds']}초</p>
  <div class="cols">
    <div><h4>원문</h4><div class="box pre">{html.escape(d.get('writing') or '')}</div></div>
    <div><h4>AI 첨삭 (아이 화면)</h4><div class="box">{d.get('rewriting') or '(첨삭본 없음)'}</div></div>
  </div>{details_html(det.get(r['id']))}
</section>""")
    out = out_dir / f"{name}.html"
    out.write_text(f"""<!doctype html><meta charset="utf-8"><title>{name} 에세이 첨삭</title>
<style>body{{font-family:sans-serif;margin:20px}} .cols{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}
.box{{border:1px solid #ccc;padding:10px;font-size:14px;line-height:1.6;overflow-wrap:anywhere}} .pre{{white-space:pre-wrap}}
.meta{{color:#555;font-size:13px}} .guard{{margin-top:10px;background:#fffbea;border:1px solid #e8d98a;padding:8px}}
.guard table{{border-collapse:collapse;width:100%;font-size:13px}} .guard td,.guard th{{border:1px solid #ddd;padding:4px 6px;vertical-align:top;text-align:left}}
.guard h4{{margin:8px 0 4px}} h2.day{{background:#eef3fb;padding:6px 10px}} .bad{{color:#a00}} section{{border-bottom:3px solid #eee;padding-bottom:20px;margin-bottom:20px}}</style>
<h2>{name if not multi else f"{day} ~ {last}"} 에세이 첨삭 배치 ({len(logged)}편)</h2>
{''.join(cards)}""", encoding="utf-8")
    out.chmod(0o600)

    edited = sum(1 for d in db.values() if d["edited_by_teacher"])
    print(f"{name}: {len(logged)}편 (DB에서 찾음 {len(db)}), 등급 {dict(sorted(grades.items()))}, "
          f"평균 {sum(scores) / len(scores):.1f}/20 (DB 기준), 배치 때 되돌림 있는 글 {sum(1 for r in logged if r['reverts'])}, "
          f"이후 선생님 수정 {edited}")
    print(f"저장: {out}")


if __name__ == "__main__":
    main()
