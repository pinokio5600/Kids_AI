"""이미 배치로 첨삭한 글을 지금 코드로 다시 첨삭해서 DB에 덮어쓴다 (코드가 나아졌을 때 그날 결과를 갱신).

사용법 (저장소 루트에서):
  .venv/bin/python scripts/essay_redo.py --date 2026-11-30 --dry-run   # 다시 첨삭만 해 보고 저장 안 함
  .venv/bin/python scripts/essay_redo.py --date 2026-11-30             # 덮어쓰기
  .venv/bin/python scripts/essay_redo.py --id 123 --id 456 [--dry-run]

- 대상: 그날 배치 로그(journalctl -u essay-batch)에 있는 글, 또는 --id로 정한 글
- 선생님이 그 사이 고친 글(첨삭자가 시스템 계정이 아님)은 건너뛴다. 저장 직전에도 DB에서 다시 확인한다 (store.resave)
- 덮어쓰기 전 기존 첨삭본·등급을 data/essay/backups/redo_<시각>.json 에 남긴다 (되돌릴 때 쓴다)
- 새벽 배치와 같은 잠금 파일을 써서 동시에 돌지 않는다
"""
import os
from pathlib import Path

os.environ.setdefault("OPENSSL_CONF", str(Path(__file__).resolve().parents[1] / "mssql_openssl.cnf"))

import argparse  # noqa: E402
import asyncio  # noqa: E402
import datetime as dt  # noqa: E402
import fcntl  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from essay_batch import LOCK_FILE, log  # noqa: E402
from essay_export import batch_log  # noqa: E402

from programs.essay import details, store  # noqa: E402
from programs.essay.grade import grade_essay  # noqa: E402
from programs.essay.topic import find_topic  # noqa: E402


async def run(ids: list[int], dry_run: bool) -> int:
    conn = store.connect()
    rows = store.fetch_results(conn, ids)
    targets = [r for r in rows if r["rewriting"] and not r["edited_by_teacher"]]
    log(f"대상 {len(targets)}편 (선생님이 고쳐서 건너뜀 {len(rows) - len(targets)}){' (dry-run: 저장 안 함)' if dry_run else ''}")

    backup_dir = ROOT / "data" / "essay" / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup = backup_dir / f"redo_{dt.datetime.now():%Y%m%d_%H%M%S}{'_dryrun' if dry_run else ''}.json"
    saved, ok = [], 0
    started = time.time()
    for n, r in enumerate(targets, 1):
        t = time.time()
        try:
            topic = find_topic(conn, r["item_id"], r["unit_id"], r["wdate"], r["hw_title"], r["book"],
                               r["lec_kind"])
            res = await grade_essay(r["writing"], topic, r["level"], book=r["book"])
        except Exception as e:
            log(f"[{n}/{len(targets)}] id={r['id']} 실패: {type(e).__name__}: {str(e)[:200]}")
            continue
        note = f" 되돌림 {len(res.reverted_edits)}" if res.reverted_edits else ""
        if res.retried:
            note += f" 재첨삭 {sum(x['kept'] for x in res.retried)}/{len(res.retried)}"
        resaved = False
        if not dry_run:
            if store.resave(conn, r["id"], res.html, res.grade, r["rewriting"]):
                ok += 1
                resaved = True
            else:
                note += " (그 사이 바뀌어서 저장 안 함)"
        details.record(r["id"], res, "redo", resaved, dry_run)
        saved.append({"id": r["id"], "old_html": r["rewriting"], "old_eval": r["eval"],
                      "new_html": res.html, "new_grade": res.grade, "new_total": res.scores.total})
        backup.write_text(json.dumps(saved, ensure_ascii=False))  # 한 편마다 남긴다 (중간에 끊겨도 되돌릴 수 있게)
        backup.chmod(0o600)
        log(f"[{n}/{len(targets)}] id={r['id']} {time.time() - t:.1f}s {r['eval']} -> {res.grade} "
            f"{res.scores.total}/20{note}")
    log(f"끝: 저장 {ok}, {time.time() - started:.0f}초, 백업 {backup}")
    conn.close()
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="배치로 첨삭한 글을 지금 코드로 다시 첨삭해 덮어쓰기")
    p.add_argument("--date", help="이 날짜 배치 로그의 글 (YYYY-MM-DD)")
    p.add_argument("--id", type=int, action="append", default=[], help="이 글만 (여러 번 쓸 수 있음)")
    p.add_argument("--dry-run", action="store_true", help="다시 첨삭만 해 보고 DB에 저장하지 않음")
    args = p.parse_args()
    ids = list(args.id)
    if args.date:
        ids += [r["id"] for r in batch_log(dt.date.fromisoformat(args.date)) if r["id"] not in ids]
    if not ids:
        p.error("--date 나 --id 가 필요합니다")
    with open(LOCK_FILE, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log("배치가 실행 중이라 종료합니다")
            return 1
        return asyncio.run(run(ids, args.dry_run))


if __name__ == "__main__":
    sys.exit(main())
