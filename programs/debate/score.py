"""디베이트 발언 기록(transcript.json) -> 아이별 채점 (Logic 50 / Delivery 25 / Role 25).

채점 기준: 학원 교재 제19조 채점 기준표 (data/debate/rubric.txt, 심판 안내문 번역).
등급(Excellent / Good / Fair / Weak / Very weak)을 정하고 그 범위 안에서 점수를 준다.

- Delivery: 모델 없이 음성·받아쓰기에서 잰다 (일관성). 발음 명확성 = whisper 단어 확신도,
  "서두르거나 작거나 단조로운 순간" = 말 속도, 목소리 크기(영상 안 다른 아이들과 비교), 음높이 변화, 긴 멈춤.
- Logic, Role: 로컬 모델(Ollama)이 판단하되 아이 발언에서 그대로 인용하게 하고, 인용이 실제 기록에 있는지
  코드가 확인한다. 확인된 근거만큼만 등급을 인정한다 (9B 모델이 근거를 지어내거나 찬반을 헷갈린 적이 있다).
- 녹음 불량(transcript의 unreliable) 발언은 점수를 내지 않고 선생님 확인으로 넘긴다 (2026-11-27 사용자 결정).
- 학생 데이터는 이 서버 밖으로 보내지 않는다 (Ollama도 이 서버).

사용법 (저장소 루트에서):
  .venv-debate/bin/python -m programs.debate.score "data/debate/outputs/<영상 이름>" [--topic 교재.txt]
결과: 같은 폴더에 scores.json, scores.md
"""
import argparse
import json
import os
import re
import urllib.request
from pathlib import Path

import numpy as np

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("DEFAULT_MODEL", "qwen3.5:9b-mtp-q4_K_M")
NUM_CTX = 16384

BANDS = ["Very weak", "Weak", "Fair", "Good", "Excellent"]
RANGES = {
    "logic": {"Excellent": (45, 50), "Good": (39, 44), "Fair": (33, 38), "Weak": (26, 32), "Very weak": (0, 25)},
    "delivery": {"Excellent": (23, 25), "Good": (20, 22), "Fair": (17, 19), "Weak": (13, 16), "Very weak": (0, 12)},
    "role": {"Excellent": (23, 25), "Good": (20, 22), "Fair": (17, 19), "Weak": (13, 16), "Very weak": (0, 12)},
}

# 포지션: 자기소개에서 찾고, 없으면 발언 순서 (교재 순서 PM, LO, DPM, DLO, GW, OW)
ORDER = ["PM", "LO", "DPM", "DLO", "GW", "OW"]
_POS = [("DPM", r"deputy prime minister"), ("DLO", r"deputy leader of (?:the )?opposition"),
        ("PM", r"prime minister"), ("LO", r"leader of (?:the )?opposition"),
        ("GW", r"government whip"), ("OW", r"opposition whip")]
DUTIES = {
    "PM": "introduce the motion, state the Proposition's stance clearly, present the team's main arguments with AREL, conclude.",
    "LO": "state the Opposition's stance clearly (may answer the PM briefly), present the Opposition's main arguments with AREL, conclude.",
    "DPM": "rebut the Leader of Opposition's arguments, then add a new argument for the Proposition with AREL, conclude.",
    "DLO": "rebut the Prime Minister's (and Deputy PM's) arguments, then add a new argument for the Opposition with AREL, conclude.",
    "GW": "summarize the debate by the main clash points, show why the Proposition won each clash, ask judges for the win. "
          "(A whip should not bring new arguments; this is a rule, not a duty to list.)",
    "OW": "summarize the debate by the main clash points, show why the Opposition won each clash, ask judges for the win. "
          "(A whip should not bring new arguments; this is a rule, not a duty to list.)",
}
SIDE = {"PM": "Proposition", "DPM": "Proposition", "GW": "Proposition", "LO": "Opposition", "DLO": "Opposition", "OW": "Opposition"}


def position(text: str, no: int) -> str:
    """자기소개("I am the Prime Minister")에서 찾는다. 반박하며 상대 포지션을 부르는 말("the Prime Minister said")은
    소개가 아니다. 찾은 포지션의 찬반이 발언 순서(홀수 찬성, 짝수 반대)와 다르면 순서를 따른다."""
    by_order = ORDER[(no - 1) % len(ORDER)]
    head = text[:300].lower()
    for pos, pat in _POS:
        if re.search(rf"\b(?:i am|i'm|im|as)\s+(?:the\s+|a\s+)?{pat}", head):
            return pos if SIDE[pos] == SIDE[by_order] else by_order
    return by_order


# ---------- Delivery (코드) ----------

def _rms_db(x: np.ndarray) -> float:
    return float(20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9))


def voice_stats(audio: np.ndarray, sr: int, words: list[dict]) -> dict:
    """단어가 있는 구간만 모아서 목소리 크기(dB)와 음높이 변화(반음 표준편차)"""
    segs = [audio[int(w["start"] * sr):int(w["end"] * sr)] for w in words if w["end"] - w["start"] >= 0.12]
    segs = [s for s in segs if len(s)]
    if not segs:
        return {"loud_db": None, "pitch_st": None}
    voiced = np.concatenate(segs)
    import torch
    import torchaudio.functional as AF
    pitches = []
    for s in segs[::2][:300]:  # 단어 하나 걸러 최대 300개 (속도)
        if len(s) < sr * 0.15:
            continue
        f = AF.detect_pitch_frequency(torch.from_numpy(s.astype(np.float32)), sr).numpy()
        f = f[(f > 80) & (f < 500)]
        if len(f):
            pitches.append(float(np.median(f)))
    st = float(np.std(12 * np.log2(np.array(pitches) / np.median(pitches)))) if len(pitches) >= 10 else None
    return {"loud_db": round(_rms_db(voiced), 1), "pitch_st": round(st, 2) if st is not None else None}


def delivery(sp: dict, words: list[dict], voice: dict, video_loud: float | None) -> dict:
    """채점표: 23-25 모든 단어 명확·설득력 / 20-22 명확·주의를 끔 / 17-19 대체로 명확하나 서두르거나 작거나
    단조로운 순간 / 13-16 따라가기 어려울 때 / 0-12 자주 불명확. 감점 방식으로 정한다."""
    n = len(words) or 1
    clarity = sum(w["p"] for w in words) / n               # whisper 단어 확신도 평균
    unsure = sum(w["p"] < 0.5 for w in words) / n
    gaps = [b["start"] - a["end"] for a, b in zip(words, words[1:])]
    long_pauses = sum(g >= 2.0 for g in gaps)
    minutes = max(sp["seconds"] / 60, 0.1)
    notes, score = [], 25.0
    # 기준값은 영상 4개 36명 분포로 맞췄다 (2026-11-27): 불명확 단어 중앙 9% (2~23%), 분당 단어 중앙 110 (70~170),
    # 영상 대비 크기 -4~+8dB, 음높이 변화 2.6~5.7반음. 중간 아이가 Good 아래쪽(21점 안팎), 아래 25%가 Fair가 되게.
    # 2초 넘는 멈춤은 whisper가 단어 사이를 붙여 버려서 거의 0으로 나와 약하게만 본다.
    # 받아쓰기 확신도는 녹음 상태(마이크 거리)의 영향도 받는다: 아이 탓만은 아니다.
    if unsure > 0.03:
        score -= (unsure - 0.03) * 50
        if unsure > 0.08:
            notes.append(f"불명확한 단어 {unsure:.0%}")
    if sp["wpm"] > 160:
        score -= min(4.0, (sp["wpm"] - 160) / 5)
        notes.append(f"빠름 (분당 {sp['wpm']}단어)")
    elif sp["wpm"] < 95:
        score -= min(4.0, (95 - sp["wpm"]) / 6)
        notes.append(f"느리거나 머뭇거림 (분당 {sp['wpm']}단어)")
    if long_pauses / minutes > 1:
        score -= min(3.0, long_pauses / minutes - 1)
        notes.append(f"2초 넘는 멈춤 {long_pauses}번")
    if voice["loud_db"] is not None and video_loud is not None and voice["loud_db"] < video_loud - 3:
        score -= min(4.0, video_loud - 3 - voice["loud_db"])
        notes.append(f"목소리 작음 (영상 중간보다 {voice['loud_db'] - video_loud:.0f}dB)")
    if voice["pitch_st"] is not None and voice["pitch_st"] < 3.5:
        score -= min(3.0, (3.5 - voice["pitch_st"]) * 2)
        notes.append("억양 변화 적음")
    score = max(0, round(score))
    band = next(b for b in reversed(BANDS) if score >= RANGES["delivery"][b][0])
    return {"score": score, "band": band, "notes": notes,
            "measures": {"clarity": round(clarity, 2), "unsure": round(unsure, 3), "wpm": sp["wpm"],
                         "long_pauses": long_pauses, **voice}}


# ---------- Logic, Role (모델 + 인용 확인) ----------

SYSTEM = """You are an experienced judge of academy debates for Korean elementary and middle school students
who are learning English as a foreign language. You score one speaker using the official rubric below.
The speech is a machine transcript of a child's speech: ignore grammar, pronunciation spelling and small
transcription errors; judge the ideas and the role.

Rubric (Instructions to Judges):
Logic (50) = argument on the clash points, judged by AREL: Assertion, Reasoning, Evidence, Link (to the clash/motion).
  Excellent 45-50: wins the key clash with insightful arguments; every argument has complete AREL.
  Good 39-44: deals with the key clash; AREL mostly complete with minor gaps.
  Fair 33-38: deals with some clash; gaps in AREL (thin evidence or missing link).
  Weak 26-32: barely deals with the clash; mostly simple claims with basic reasons.
  Very weak 0-25: low relevance; simple claims without support.
Role (25) = doing the position's job, POI asking/answering, rebuttal, consistency with the team.
  Excellent 23-25: does the role very well, skilled POI, rebuttal and teamwork.
  Good 20-22: does the role well, effective POI and rebuttal, consistent with the team.
  Fair 17-19: does the basic role, some POI and rebuttal, mostly consistent with the team.
  Weak 13-16: does the role only partly, few POIs, limited rebuttal, uneven teamwork.
  Very weak 0-12: almost no role awareness, ignores POI, little connection to the team.
POIs are usually not audible in these recordings: do not lower Role just because no POI is heard.

Rules:
- The speech of the speaker to score is split into numbered sentences [1], [2], ... For every part of
  AREL, every rebuttal and every duty, give the NUMBER of the sentence where the child says it (use 0 if
  the child never says it). Point only to this speaker's sentences; never count the motion text, other
  speakers or the textbook as something the child said. If a part of AREL is missing, use 0.
- The child's side is given. Judge whether the child supports THEIR side; motions with "not" are easy to
  confuse, so read carefully.
- Score generously for young English learners, like an encouraging judge, but only for what was said."""


class _Schema:
    @staticmethod
    def json():
        q, n = {"type": "string"}, {"type": "integer"}
        return {
            "type": "object",
            "properties": {
                "motion": q,
                "supports_own_side": {"type": "boolean"},
                "arguments": {"type": "array", "items": {"type": "object", "properties": {
                    "assertion": n, "reasoning": n, "evidence": n, "link": n}, "required": ["assertion", "reasoning", "evidence", "link"]}},
                "rebuttals": {"type": "array", "items": {"type": "object", "properties": {"target": q, "sentence": n}, "required": ["target", "sentence"]}},
                "role_done": {"type": "array", "items": {"type": "object", "properties": {"task": q, "done": {"type": "boolean"}, "sentence": n},
                                                         "required": ["task", "done", "sentence"]}},
                "logic_band": {"type": "string", "enum": BANDS[::-1]},
                "logic_score": n,
                "role_band": {"type": "string", "enum": BANDS[::-1]},
                "role_score": n,
                "reason": q,
            },
            "required": ["motion", "supports_own_side", "arguments", "rebuttals", "role_done",
                         "logic_band", "logic_score", "role_band", "role_score", "reason"],
        }


def _chat(messages: list[dict]) -> dict:
    body = json.dumps({"model": MODEL, "messages": messages, "stream": False, "think": False, "format": _Schema.json(),
                       "options": {"num_ctx": NUM_CTX, "temperature": 0, "seed": 0}}).encode()
    req = urllib.request.Request(f"{OLLAMA_URL}/api/chat", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(json.loads(r.read())["message"]["content"])


def split_sentences(text: str) -> list[str]:
    parts = [x.strip() for x in re.split(r"(?<=[.!?])\s+", text) if x.strip()]
    out = []
    for x in parts:  # 문장부호 없이 아주 길게 이어진 받아쓰기는 40단어씩 끊는다
        w = x.split()
        out += [" ".join(w[i:i + 40]) for i in range(0, len(w), 40)] or [x]
    return out


def _band_at_most(band: str, cap: str) -> str:
    return band if BANDS.index(band) <= BANDS.index(cap) else cap


def _clamp(score: int, kind: str, band: str) -> int:
    lo, hi = RANGES[kind][band]
    return max(lo, min(hi, score))


def judge(sp: dict, pos: str, team_speeches: list[dict], topic: str = "") -> dict:
    side = SIDE[pos]
    before = [f"[{p['pos']} ({SIDE[p['pos']]})]: {p['text']}" for p in team_speeches if p["no"] < sp["no"]]
    user = ""
    if topic:
        user += f"Textbook material for this debate (reference only; the child should use it in their own words):\n{topic[:6000]}\n\n"
    if before:
        user += "Earlier speeches in this debate (for rebuttal and team consistency):\n" + "\n\n".join(before) + "\n\n"
    sents = split_sentences(sp["text"])
    numbered = "\n".join(f"[{k}] {t}" for k, t in enumerate(sents, 1))
    user += (f"Speaker to score: {pos} ({side}). Duties of the {pos}: {DUTIES[pos]}\n\n"
             f"Speech of this speaker, in numbered sentences:\n{numbered}\n\n"
             "Return JSON. List each argument with the sentence numbers of its AREL parts, each rebuttal with what it "
             "answers and its sentence number, each duty of the role with done true/false and a sentence number. Then "
             "choose bands and scores inside the band ranges, and give a short reason (1-2 sentences, English).")
    out = _chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}])

    # 문장 번호 확인: 없는 번호(0, 범위 밖)는 빈 것으로 본다. 모델이 문장을 지어낼 수 없게 번호로만 가리키게 했다
    # (처음엔 인용을 받았는데 지저분한 받아쓰기를 다듬어 인용해서 한 명당 3~9개가 기록과 안 맞았다)
    def sent(k):
        return sents[k - 1] if isinstance(k, int) and 1 <= k <= len(sents) else ""
    bad = 0
    args = []
    for a in out.get("arguments", []):
        v, used = {}, set()
        for part in ("assertion", "reasoning", "evidence", "link"):
            k = a.get(part)
            bad += bool(k) and not sent(k)
            # 한 문장을 A·R·L에 겹쳐 가리키면 완성도가 부풀려진다: 한 논거 안에서 같은 문장은 한 번만 인정
            v[part] = sent(k) if k not in used else ""
            if sent(k):
                used.add(k)
        if v["assertion"] or v["reasoning"] or v["evidence"]:
            args.append(v)
    rebuttals = [{"target": r.get("target", ""), "quote": sent(r.get("sentence"))} for r in out.get("rebuttals", []) if sent(r.get("sentence"))]
    duties = [{"task": d.get("task", ""), "done": bool(d.get("done") and sent(d.get("sentence"))),
               "quote": sent(d.get("sentence")) if d.get("done") else ""} for d in out.get("role_done", [])]
    unverified = [None] * bad

    # Logic 상한: 확인된 AREL 완성도
    if not args:
        logic_cap = "Very weak"
    else:
        complete = [sum(bool(a[p]) for p in ("assertion", "reasoning", "evidence", "link")) for a in args]
        full = sum(c >= 4 for c in complete)
        avg = sum(complete) / len(complete)
        if full == len(args) and len(args) >= 2:
            logic_cap = "Excellent"
        elif avg >= 3:
            logic_cap = "Good"
        elif avg >= 2:
            logic_cap = "Fair"
        else:
            logic_cap = "Weak"
    logic_band = _band_at_most(out.get("logic_band", "Fair"), logic_cap)
    logic_score = _clamp(int(out.get("logic_score", 0)), "logic", logic_band)

    # Role 상한: 확인된 임무 수행 비율, 반박 역할(DPM, DLO)은 확인된 반박이 있어야 Fair 위로
    done = sum(d["done"] for d in duties)
    ratio = done / len(duties) if duties else 0
    role_cap = "Excellent" if ratio >= 0.9 else "Good" if ratio >= 0.7 else "Fair" if ratio >= 0.4 else "Weak" if ratio > 0 else "Very weak"
    if pos in ("DPM", "DLO") and not rebuttals:
        role_cap = _band_at_most(role_cap, "Fair")
    # 모델은 확인된 임무 수행보다 박하게 주는 경우가 많았다 (임무 4개 중 3개를 했는데 Weak). 넉넉하게:
    # 확인된 임무 수행으로 정한 등급보다 한 단계 아래까지만 내려간다
    floor = BANDS[max(0, BANDS.index(role_cap) - 1)]
    if done and BANDS.index(floor) < BANDS.index("Weak"):
        floor = "Weak"  # 임무를 하나라도 했으면 '부분적으로 수행'(Weak), Very weak는 '역할 인식이 거의 없음'일 때만
    model_band = out.get("role_band", "Fair")
    role_band = _band_at_most(model_band if BANDS.index(model_band) >= BANDS.index(floor) else floor, role_cap)
    role_score = _clamp(int(out.get("role_score", 0)), "role", role_band)

    checks = []
    if sp["seconds"] < 60:
        checks.append(f"발언이 {sp['seconds']:.0f}초로 짧음: 발언 경계가 맞는지 확인 (짧으면 점수가 낮게 나온다)")
    if not out.get("supports_own_side", True):
        checks.append(f"모델이 '{side} 편을 지지하지 않는다'고 봄: 찬반 확인 필요 (부정형 주제는 모델이 헷갈릴 수 있음)")
    if unverified:
        checks.append(f"모델이 없는 문장 번호를 {len(unverified)}번 가리켜 근거로 치지 않음")
    return {"logic": {"score": logic_score, "band": logic_band, "model_band": out.get("logic_band"), "cap": logic_cap},
            "role": {"score": role_score, "band": role_band, "model_band": out.get("role_band"), "cap": role_cap},
            "arguments": args, "rebuttals": rebuttals, "duties": duties, "motion": out.get("motion", ""),
            "reason": out.get("reason", ""), "checks": checks}


# ---------- 실행 ----------

def score_video(out_dir: Path, topic: str = "", log=print) -> dict:
    data = json.loads((out_dir / "transcript.json").read_text(encoding="utf-8"))
    video = Path(data["video"])
    audio = None
    if video.exists():
        from programs.debate import media
        audio = media.load_audio(video)
    sr = 16000
    words = data["words"]
    speakers = [s for t in data["teams"] for s in t["speakers"]]
    for s in speakers:
        s["_words"] = [w for w in words if s["start"] <= w["start"] < s["end"]]
        s["pos"] = position(s["text"], s["no"])
    voices = {id(s): voice_stats(audio, sr, s["_words"]) if audio is not None else {"loud_db": None, "pitch_st": None}
              for s in speakers}
    louds = [v["loud_db"] for s, v in zip(speakers, voices.values()) if v["loud_db"] is not None and not s["unreliable"]]
    video_loud = float(np.median(louds)) if louds else None

    results = []
    for t in data["teams"]:
        team = [{"no": s["no"], "pos": s["pos"], "text": s["text"]} for s in t["speakers"]]
        for s in t["speakers"]:
            r = {"team": t["team"], "no": s["no"], "pos": s["pos"], "side": SIDE[s["pos"]], "start": s["start"],
                 "seconds": s["seconds"]}
            if s["unreliable"]:
                r.update({"held": f"녹음 불량으로 채점 보류: {s['unreliable']}", "total": None})
                log(f"{t['team']}팀 {s['no']}번 {s['pos']}: 채점 보류")
            else:
                d = delivery(s, s["_words"], voices[id(s)], video_loud)
                j = judge(s, s["pos"], team, topic)
                r.update({"delivery": d, **j, "total": j["logic"]["score"] + d["score"] + j["role"]["score"]})
                log(f"{t['team']}팀 {s['no']}번 {s['pos']}: Logic {j['logic']['score']} Delivery {d['score']} "
                    f"Role {j['role']['score']} = {r['total']}")
            results.append(r)
    res = {"video": data["video"], "rubric": "data/debate/rubric.txt", "model": MODEL, "video_loud_db": video_loud,
           "speakers": results}
    (out_dir / "scores.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "scores.md").write_text(render(res, out_dir.name), encoding="utf-8")
    os.chmod(out_dir / "scores.json", 0o600)
    os.chmod(out_dir / "scores.md", 0o600)
    return res


def _ts(t):
    return f"{int(t // 60)}:{int(t % 60):02d}"


def render(res: dict, title: str) -> str:
    lines = [f"# {title} 채점", "", "채점표: 교재 제19조 (Logic 50 / Delivery 25 / Role 25). 자동 채점이라 선생님 확인용입니다.", ""]
    for r in res["speakers"]:
        lines.append(f"## {r['team']}팀 {r['no']}번 {r['pos']} ({'찬성' if r['side'] == 'Proposition' else '반대'}) · {_ts(r['start'])} · {r['seconds']:.0f}초")
        if r.get("held"):
            lines += [f"- **{r['held']}** (선생님이 직접 채점)", ""]
            continue
        d, lg, rl = r["delivery"], r["logic"], r["role"]
        lines.append(f"- **합계 {r['total']}/100** · Logic {lg['score']} ({lg['band']}) · Delivery {d['score']} ({d['band']}) · Role {rl['score']} ({rl['band']})")
        if lg["band"] != lg["model_band"] or rl["band"] != rl["model_band"]:
            lines.append(f"- 모델 등급 Logic {lg['model_band']} / Role {rl['model_band']} → 확인된 인용 기준으로 낮춤")
        lines.append(f"- Delivery: {', '.join(d['notes']) or '감점 없음'}")
        for a in r["arguments"]:
            parts = [f"{k[0].upper()}: \"{a[k]}\"" for k in ("assertion", "reasoning", "evidence", "link") if a[k]]
            miss = [k[0].upper() for k in ("assertion", "reasoning", "evidence", "link") if not a[k]]
            lines.append(f"- 논거: {' / '.join(parts)}" + (f" (빠짐: {''.join(miss)})" if miss else ""))
        for rb in r["rebuttals"]:
            lines.append(f"- 반박 ({rb['target']}): \"{rb['quote']}\"")
        todo = [d_["task"] for d_ in r["duties"] if not d_["done"]]
        if todo:
            lines.append(f"- 역할에서 확인 안 된 것: {'; '.join(todo)}")
        if r["reason"]:
            lines.append(f"- 모델 의견: {r['reason']}")
        for c in r["checks"]:
            lines.append(f"- ⚠ {c}")
        lines.append("")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description="디베이트 발언 기록 채점")
    p.add_argument("out_dir", help="data/debate/outputs/<영상 이름>")
    p.add_argument("--topic", help="그 디베이트의 교재 파일 (있으면 참고)")
    a = p.parse_args()
    topic = Path(a.topic).read_text(encoding="utf-8") if a.topic else ""
    score_video(Path(a.out_dir), topic)


if __name__ == "__main__":
    main()
