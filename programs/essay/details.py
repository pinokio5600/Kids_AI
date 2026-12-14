"""배치 검토용 기록: 글마다 안전장치가 되돌린 수정과 재첨삭 내용을 남긴다 (scripts/essay_export.py가 HTML에 보여준다).

journalctl에는 개수만 남기고 아이 글은 넣지 않는다 -> data/essay/batch_details/<실행 날짜>.jsonl (chmod 600).
essay_batch.py와 essay_redo.py가 첨삭한 글마다 한 줄씩 쓴다 (되돌림이 없어도 쓴다: 나중 기록이 앞 기록을 대신한다).
"""
import datetime as dt
import json
import os
import sys
from pathlib import Path

DETAILS_DIR = Path(__file__).resolve().parents[2] / "data" / "essay" / "batch_details"


def record(essay_id: int, res, source: str, saved: bool, dry_run: bool) -> None:
    """res: grade.EssayResponse. source: batch / redo. saved: DB에 실제로 저장됐는지.
    기록을 못 남겨도 배치는 계속한다 (이미 DB에 저장한 뒤라서)"""
    try:
        _write(essay_id, res, source, saved, dry_run)
    except OSError as e:
        print(f"검토 기록 실패 id={essay_id}: {e}", file=sys.stderr, flush=True)


def _write(essay_id: int, res, source: str, saved: bool, dry_run: bool) -> None:
    DETAILS_DIR.mkdir(parents=True, exist_ok=True)
    now = dt.datetime.now()
    row = {
        "ts": now.isoformat(timespec="seconds"), "id": essay_id, "source": source,
        "dry_run": dry_run, "saved": saved,
        "first_reverted": [e.model_dump() for e in res.first_reverted],
        "retried": res.retried,
        "reverted": [e.model_dump() for e in res.reverted_edits],
        "salvaged": getattr(res, "salvaged", []),
    }
    path = DETAILS_DIR / f"{now:%Y-%m-%d}.jsonl"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _rank(r: dict) -> tuple[bool, str]:
    return (r["saved"] and not r["dry_run"], r["ts"])


def load(ids: set[int]) -> dict[int, dict]:
    """글마다 지금 DB에 있는 첨삭본을 만든 기록 = 저장된 기록 중 가장 나중 것.
    저장된 기록이 없으면 (dry-run으로 재현만 한 글) 가장 나중 dry-run 기록"""
    best: dict[int, dict] = {}
    for path in sorted(DETAILS_DIR.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["id"] not in ids:
                continue
            cur = best.get(r["id"])
            if cur is None or _rank(r) >= _rank(cur):
                best[r["id"]] = r
    return best
