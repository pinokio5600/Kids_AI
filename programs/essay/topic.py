"""배치 글의 과제 주제를 DB에서 찾는다 (2026-11-30). 찾으면 첨삭·채점 호출과 개선 제안 호출에 넘긴다.

DB에는 주제 칸이 없다. 숙제 안내문(HC_HomeWork_Detail.Title)은 대부분 "에세이 제출하기" 같은 안내라서
그동안 주제 없이 모델이 글 한 편만 보고 추측했다 (#6처럼 아이 주장을 거꾸로 읽는 실수가 나왔다).
아이들은 거의 다 주제 문장을 글에 옮겨 쓴다 ("I agree with the motion that ...", "THBT ...").
그래서 같은 숙제·같은 교재 단원 글들에서 가장 많이 나온 주제 문장을 주제로 쓴다.

찾는 순서:
  1. 선생님 숙제 안내문에 적힌 주제 문장 ("THBT a Nobel Prize-centered ...")
  2. 같은 숙제(같은 반) 글들에서 2편 이상 같은 주제 문장
  3. 같은 교재 단원, 그 글 날짜 기준 7일 안의 글들에서 가장 많은 주제 문장 (3편 이상, 절반 이상)
     디베이트 "Day 1" 단원은 달마다 다른 주제에 다시 쓰여서 날짜로 좁힌다
  4. 주제 문장이 없으면 안내문의 "Topic : ..." 이나 뉴스 교재 이름("News_Nobel Prize Medicine")을 Subject로
  주제 문장이 있으면 뉴스 교재 이름은 보조 정보로 붙인다
못 찾으면 None (지금까지처럼 모델이 추측한다).
"""
import datetime as dt
import html
import os
import re
from collections import Counter
from difflib import SequenceMatcher

from programs.essay import store
from programs.essay.guard import _polarity
from programs.essay.terms import fix_terms

# "THBT ...", "the motion (that) ...", "motion: ..." 뒤의 주제 문장
_MOTION = re.compile(r"(?:\bTHBT\b|\bmotion\b)[\s,:\"'“‘]*(?:(?:is|was)\s+)?(?:that\s+)?[\"'“‘]?"
                     r"(?:THBT\s+|this house believes that\s+)?([A-Za-z][^.\"”’?!\n<]{12,160})", re.I)
_TOPIC_LINE = re.compile(r"\bTopic\s*[:：]\s*([A-Za-z][^<\n♥★]{5,120})", re.I)
_NEWS_BOOK = re.compile(r"News_(.+)$")


def _clean(s: str) -> str:
    s = re.split(r"[가-힣]|\s-\s|\s\d+\.\s", s)[0]  # 선생님 안내문 뒤에 붙은 한글 안내·번호 목록
    s = re.split(r",\s*(?:and|because|so|but)\b", s)[0]  # 아이 글에서 주제 뒤에 이어 쓴 말 ("..., and I don't")
    s = re.sub(r"^(?:said|says)\s+", "", s, flags=re.I)
    s = re.sub(r"^.*?\bTHBT\s+", "", s, flags=re.I)  # "before the house today is: THBT ..."
    s = re.sub(r"\s+", " ", s).strip(" .,:;'\"“”‘’-")
    s = re.sub(r"^(?:this house believes that)\s+", "", s, flags=re.I)
    return s


def _plain(title: str | None) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", title or ""))).strip()


def motions_in(text: str) -> list[str]:
    """글 하나에서 주제 문장 후보 (보통 첫 번째가 서론의 주제)"""
    out = []
    for m in _MOTION.finditer(text or ""):
        c = _clean(m.group(1))
        # "motion because ..." "motion and give reasons" 같은 건 주제 문장이 아니다
        if len(c.split()) >= 4 and not re.match(r"(?:because|and|with|ex\)|is that|i |we )", c, re.I):
            out.append(c)
    return out


_NEG = re.compile(r"\b(?:not|no|never|cannot|without)\b|n't\b", re.I)


def _neg(s: str) -> int:
    return len(_NEG.findall(s))


def _side_key(s: str) -> tuple:
    """주제의 방향: 부정어 개수 + 좋다/나쁘다 낱말 순서.
    "more good than harm"과 "more harm than good"은 철자가 비슷해도 반대 주제다 (12/1 한 반 글 2편이 이렇게 묶여
    반대 주제가 뽑혔다)"""
    return _neg(s), tuple(_polarity(re.findall(r"[A-Za-z]+", s)))


def consensus(texts: list[str], min_count: int, min_share: float) -> str | None:
    """글마다 첫 주제 문장을 모아, 철자가 비슷한 것끼리 묶어 가장 큰 묶음의 대표 문장"""
    firsts = [m[0] for m in (motions_in(t) for t in texts) if m]
    if not firsts:
        return None
    groups: list[list[str]] = []
    for f in firsts:
        for g in groups:
            # 부정어 개수나 좋다/나쁘다 순서가 다르면 다른 주제
            # ("should not have homework" / "should have homework", "more harm than good" / "more good than harm")
            if _side_key(f) == _side_key(g[0]) and SequenceMatcher(None, f.lower(), g[0].lower()).ratio() >= 0.8:
                g.append(f)
                break
        else:
            groups.append([f])
    best = max(groups, key=len)
    if len(best) < min_count or len(best) / len(firsts) < min_share:
        return None
    # 대표: 묶음 절반 이상이 쓴 단어는 +1, 소수만 쓴 단어(오타 "prograss", 군더더기 "said")는 -1.
    # 평균으로 고르면 단어가 빠진 짧은 문장("students should have homework")이 뽑혀 주제가 뒤집혔다
    freq = Counter(w for f in best for w in set(f.lower().split()))
    half = len(best) / 2
    return max(best, key=lambda f: (sum(1 if freq[w] >= half else -1 for w in f.lower().split()), best.count(f)))


def _title_motion(title: str | None) -> str | None:
    m = motions_in(_plain(title))
    return m[0] if m else None


def _title_topic_line(title: str | None) -> str | None:
    """선생님 안내문의 "Topic : ..." (뉴스 이름인 경우가 많아 주제 문장을 못 찾았을 때만 쓴다)"""
    m = _TOPIC_LINE.search(_plain(title))
    c = _clean(m.group(1)) if m else ""
    return c if len(c.split()) >= 3 else None


def _news(book: str | None) -> str | None:
    m = _NEWS_BOOK.search(book or "")
    return m.group(1).strip() if m else None


_cache: dict = {}


def find_topic(conn, item_id: int | None, unit_id: int | None, wdate: str | None,
               hw_title: str | None, book: str | None) -> str | None:
    """모델에 넘길 주제 한 줄. 같은 숙제·단원은 한 번만 찾는다 (배치 한 번 안에서 캐시).
    .env ESSAY_TOPIC=1일 때만 찾는다 (평가에서 나을 때 켠다. 꺼져 있으면 None = 지금까지처럼 모델이 추측)"""
    if os.getenv("ESSAY_TOPIC") != "1":
        return None
    key = (item_id, unit_id, wdate)
    if key in _cache:
        return _cache[key]
    motion = _title_motion(hw_title)
    if not motion and item_id:
        # 교재 용어 철자를 먼저 맞춘다 (Novel/Noble Prize가 섞이면 "Nobel"이 소수 단어가 돼 빠졌다)
        motion = consensus([fix_terms(t, book) for t in store.fetch_item_writings(conn, item_id)],
                           min_count=2, min_share=0.5)
    if not motion and unit_id and wdate:
        d = dt.datetime.strptime(wdate[:8], "%Y%m%d").date()
        lo, hi = (d - dt.timedelta(days=7)).strftime("%Y%m%d"), (d + dt.timedelta(days=1)).strftime("%Y%m%d")
        motion = consensus([fix_terms(t, book) for t in store.fetch_unit_writings(conn, unit_id, lo, hi)],
                           min_count=3, min_share=0.5)
    news = _news(book)
    subject = None if motion else (_title_topic_line(hw_title) or news)
    if motion:
        topic = f'Motion: "{motion}"' + (f" (class news article: {news})" if news else "")
    elif subject:
        topic = f"Subject: {subject}"
    else:
        topic = None
    _cache[key] = topic
    return topic
