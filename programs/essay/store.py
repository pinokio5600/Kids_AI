"""에세이 배치용 MSSQL 읽기/쓰기. SQL은 전부 여기에만 둔다 (테이블이 바뀌면 이 파일만 고친다).

접속 정보는 .env:
  MSSQL_SERVER=호스트,포트      (예: 10.0.0.5,1433)
  MSSQL_DATABASE=DB이름
  MSSQL_USER=배치 전용 계정
  MSSQL_PASSWORD=...
  MSSQL_ENCRYPT=no            (기존 Spring 설정이 encrypt=false라서 맞춤. 기본 yes)
  MSSQL_TRUST_CERT=yes        (사내 DB가 자체 서명 인증서면 yes)

테이블: HC_HomeWork_Student (Writing = 학생 원본, ReWriting = 첨삭본, CorrectMpIdx = 첨삭한 선생님)
"""
import os
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class PendingEssay:
    id: int
    essay: str
    topic: str | None
    level_name: str | None
    book: str | None = None   # 숙제에 연결된 교재 이름 (예: "2026 중등 11월 News_Nobel Prize Medicine")
    unit: str | None = None   # 교재 단원 (예: "UNIT 6 에세이", "Day 1")
    item_id: int | None = None       # 숙제 (HomeWorkItemIdx, 반마다 따로)
    unit_id: int | None = None       # 교재 단원 (BookUnitIdx, 여러 반이 같이 씀)
    wdate: str | None = None         # 숙제 날짜 YYYYMMDD
    hw_title: str | None = None      # 선생님 숙제 안내문 (HTML, 주제가 적혀 있기도 하다)
    lec_kind: int | None = None      # 수업 종류 코드 (LEC_NEWS, LEC_DEBATE, 그 밖은 RC 등)


# 수업 종류 (HC_HomeWork_Detail.LecKind, 이름은 C_CommonCode_Detail의 CommOnCodeDetailIdx -> Title). 초등·중등 코드가 따로다.
# 교재 이름보다 확실하다: 디베이트 숙제 넷 중 하나는 교재가 연결되어 있지 않다 (2026-09~12 글 4,580편 중 1,155편)
LEC_NEWS = {162, 238}
LEC_DEBATE = {661, 664}


# 첨삭 대상: 학원에서 쓰던 "첨삭할 학생 뽑기" 쿼리를 배치용으로 다듬음
#  - 등급(Eval)으로는 거르지 않는다: N/F로 먼저 채점된 글도 첨삭한다 (.NET Essay_AutoCorrect와 같음, 2026-12-03.
#    예전엔 N/F를 뺐는데 .NET 프로시저에서 그 조건은 이미 주석 처리돼 있었다)
#  - 에세이·뉴스 숙제 (HomeWorkKind 2 = 에세이, 3 = 뉴스. 뉴스는 글 없이 등급만 매기는 경우가 대부분), 글 있음, 첨삭본(ReWriting) 없음, 본사(FrCode=0), 재원생
#  - 학생 이름(M_PerSon, M_Student) 조인은 뺌 (첨삭에 필요 없음)
#  - 소속(M_SoSok)은 EXISTS로 바꿔서 소속이 여러 개인 학생의 글이 중복으로 나오지 않게 함
#  - 레벨 이름: P_Class.LevelNameIdx -> C_LevelName.LevelName
# 주제(topic)는 넘기지 않는다: 숙제 제목(HC_HomeWork_Detail.Title)이 주제가 아니라 선생님 숙제 안내문이라
# 모델이 글에서 주제를 추론하게 둔다.
_PENDING_FROM = """
FROM HC_HomeWork_Student a
JOIN HC_HomeWork_Detail d ON d.HomeWorkItemIdx = a.HomeWorkItemIdx
JOIN P_Class b ON b.ClassIdx = a.ClassIdx
LEFT JOIN C_LevelName L ON L.LevelNameIdx = b.LevelNameIdx
LEFT JOIN P_Book_Unit u ON u.BookUnitIdx = d.BookUnitIdx
OUTER APPLY (SELECT TOP 1 BookName FROM P_Book bk WHERE bk.BookJaeGoListIdx = u.BookJaeGoListIdx) bk
WHERE d.HomeWorkKind IN ('2', '3')  -- 2 = 에세이, 3 = 뉴스
  AND a.Writing <> ''
  AND (a.ReWriting IS NULL OR a.ReWriting = '')
  AND EXISTS (SELECT 1 FROM M_SoSok h JOIN O_Group g ON g.GroupIdx = h.GroupIdx
              WHERE h.MPIdx = a.MPIdx AND g.FrCode = 0)
  AND EXISTS (SELECT 1 FROM P_Class_BaeJung bj WHERE bj.MPIdx = a.MPIdx AND bj.Status = '1')
"""
# 교재 (2026-11-30): 숙제 -> 교재 단원(HC_HomeWork_Detail.BookUnitIdx -> P_Book_Unit) -> 교재 이름(P_Book).
# 반마다 숙제는 따로지만 같은 교재 단원이면 같은 주제다 (11/28 배치 220편: 숙제 61개 -> 단원 10개, 217편 연결).
# 단원의 본문·질문 칸은 비어 있어서 교재 이름·단원명만 쓴다. P_Book은 같은 교재가 여러 줄이라 TOP 1.
_COLUMNS = ("a.HomeWorkStudentIdx, a.Writing, NULL AS topic, L.LevelName, bk.BookName, u.UnitNm, "
            "a.HomeWorkItemIdx, d.BookUnitIdx, a.Wdate, d.Title, d.LecKind")

# ? 자리: 최대 건수. 오래된 글부터.
SQL_PENDING = f"SELECT TOP (?) {_COLUMNS} {_PENDING_FROM} ORDER BY a.HomeWorkStudentIdx"

# 특정 글만 (수동 실행 --id). 대상 조건은 같게 둬서 이미 첨삭된 글은 다시 안 건드린다.
SQL_BY_ID = f"SELECT {_COLUMNS} {_PENDING_FROM} AND a.HomeWorkStudentIdx = ?"

# 첨삭본 저장: .NET GPT 첨삭이 쓰던 프로시저 두 개를 쿼리 하나로 옮김 (프로시저는 걷어낼 예정)
#   HomeWork_Eassy_Rewrite_Save    -> ReWriting, GPTCorrectYn, GptCorrectDt(오늘. 프로시저는 비어 있을 때만 넣었지만
#                                     첨삭 대상 에세이 중 날짜가 이미 있는 글은 0건이라 단순화)
#   HomeWork_Student_One_Tms_Save2 -> Eval, CorrectMpIdx(= 첨삭자), GPTCorrectYn
#     Eval: 선생님이 먼저 매긴 A/B/C는 그대로 두고, 비어 있거나 N/F(늦게 낸 숙제)면 AI 등급으로 바꾼다
#     (.NET essay_autoCorrect_A.aspx.cs와 같음, 2026-12-03)
#     (EvlComment는 선생님 코멘트라 건드리지 않는다. 프로시저는 받은 값으로 덮어썼음)
# 문장 하나라 원자적이고, WHERE에서 첨삭본이 아직 비어 있는지 확인하므로
# 배치가 도는 사이에 선생님이 먼저 첨삭한 글은 덮어쓰지 않는다.
# 선생님이 나중에 수정하면 CorrectMpIdx가 그 선생님 id로 바뀌므로, 시스템 id면 "AI 첨삭 그대로"다.
# TODO: AI 첨삭본 컬럼(AiReWriting 등)이 추가되면 같이 저장
SYSTEM_MPIDX = 6951  # 시스템 계정 (GPT 첨삭도 이 id로 들어가 있음)
# GPTCorrectYn = '1': GPT 첨삭과 똑같이 표시 (Royalty_Proc 로열티 정산 건수에 포함됨)
# ? 자리: html, grade, 시스템 id, id
SQL_SAVE = """
UPDATE HC_HomeWork_Student
SET ReWriting = ?,
    Eval = CASE WHEN ISNULL(Eval, '') IN ('A', 'B', 'C') THEN Eval ELSE ? END,
    CorrectMpIdx = ?,
    GPTCorrectYn = '1',
    GptCorrectDt = CONVERT(char(8), GETDATE(), 112)
WHERE HomeWorkStudentIdx = ?
  AND (ReWriting IS NULL OR ReWriting = '')
"""


def connect():
    # Ssm DB(SQL Server 2008 R2)가 TLS 1.0/1.1만 지원 -> 이 프로세스에서만 옛 TLS 허용 (mssql_openssl.cnf)
    os.environ.setdefault("OPENSSL_CONF", str(Path(__file__).resolve().parents[2] / "mssql_openssl.cnf"))
    import pyodbc  # 드라이버가 없는 개발 환경에서도 다른 모듈은 import 되게 여기서 불러온다

    missing = [k for k in ("MSSQL_SERVER", "MSSQL_DATABASE", "MSSQL_USER", "MSSQL_PASSWORD") if not os.getenv(k)]
    if missing:
        raise RuntimeError(f".env에 {', '.join(missing)} 가 없습니다.")
    def braced(v: str) -> str:  # 비밀번호에 ; { } 가 있어도 안전하게
        return "{" + v.replace("}", "}}") + "}"

    conn_str = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={os.environ['MSSQL_SERVER']};"
        f"DATABASE={os.environ['MSSQL_DATABASE']};"
        f"UID={braced(os.environ['MSSQL_USER'])};"
        f"PWD={braced(os.environ['MSSQL_PASSWORD'])};"
        f"Encrypt={os.getenv('MSSQL_ENCRYPT', 'yes')};"
        f"TrustServerCertificate={os.getenv('MSSQL_TRUST_CERT', 'no')};"
    )
    return pyodbc.connect(conn_str, timeout=15, autocommit=True)


def _rows(cur) -> list[PendingEssay]:
    return [PendingEssay(id=r[0], essay=r[1], topic=r[2], level_name=r[3], book=r[4], unit=r[5],
                         item_id=r[6], unit_id=r[7] or None, wdate=r[8], hw_title=r[9], lec_kind=r[10]) for r in cur.fetchall()]


def fetch_pending(conn, limit: int) -> list[PendingEssay]:
    cur = conn.cursor()
    cur.execute(SQL_PENDING, limit)
    return _rows(cur)


def fetch_by_ids(conn, ids: list[int]) -> list[PendingEssay]:
    out = []
    cur = conn.cursor()
    for i in ids:
        cur.execute(SQL_BY_ID, i)
        out += _rows(cur)
    return out


# 결과 확인용 (읽기만): 배치가 처리한 글의 원본·첨삭본·등급, 그 뒤 선생님이 고쳤는지(CorrectMpIdx)
SQL_RESULT = """
SELECT a.HomeWorkStudentIdx, L.LevelName, a.Writing, a.ReWriting, a.Eval, a.CorrectMpIdx, a.GptCorrectDt,
       bk.BookName, u.UnitNm, a.HomeWorkItemIdx, d.BookUnitIdx, a.Wdate, d.Title, d.LecKind
FROM HC_HomeWork_Student a
JOIN P_Class b ON b.ClassIdx = a.ClassIdx
LEFT JOIN C_LevelName L ON L.LevelNameIdx = b.LevelNameIdx
LEFT JOIN HC_HomeWork_Detail d ON d.HomeWorkItemIdx = a.HomeWorkItemIdx
LEFT JOIN P_Book_Unit u ON u.BookUnitIdx = d.BookUnitIdx
OUTER APPLY (SELECT TOP 1 BookName FROM P_Book bk WHERE bk.BookJaeGoListIdx = u.BookJaeGoListIdx) bk
WHERE a.HomeWorkStudentIdx = ?
"""


def fetch_results(conn, ids: list[int]) -> list[dict]:
    cur = conn.cursor()
    out = []
    for i in ids:
        cur.execute(SQL_RESULT, i)
        r = cur.fetchone()
        if r:
            out.append({"id": r[0], "level": r[1], "writing": r[2], "rewriting": r[3], "eval": r[4],
                        "edited_by_teacher": r[5] not in (None, SYSTEM_MPIDX), "corrected_on": r[6],
                        "book": r[7], "unit": r[8], "item_id": r[9], "unit_id": r[10] or None, "wdate": r[11],
                        "hw_title": r[12], "lec_kind": r[13]})
    return out


def save(conn, essay_id: int, html: str, grade: str) -> bool:
    """저장했으면 True. 그 사이 선생님이 고쳐서 조건에 안 맞으면 False"""
    # 첨삭 컬럼이 varchar(Korean_Wansung)라서 ’ “ — 같은 문자는 저장하면 "?"로 깨진다
    # (선생님 첨삭 데이터의 "?" 흔적이 이것). HTML 엔티티(&#8217;)로 바꿔 저장하면 화면에는 그대로 보인다.
    html = html.encode("ascii", "xmlcharrefreplace").decode("ascii")
    cur = conn.cursor()
    cur.execute(SQL_SAVE, html, grade, SYSTEM_MPIDX, essay_id)
    return cur.rowcount == 1


# 다시 첨삭해서 덮어쓰기 (scripts/essay_redo.py, 2026-11-30 사용자 지시): 이미 AI가 첨삭한 글을 새 코드로 다시 저장.
# 선생님 첨삭을 덮어쓰지 않게: 첨삭자가 아직 시스템 계정이고, 첨삭본이 읽어 둔 AI 첨삭본과 글자까지 같을 때만 쓴다.
# 첨삭 날짜(GptCorrectDt)·GPTCorrectYn은 처음 배치 값 그대로 둔다.
# 등급(Eval)은 지금 값이 기존 AI 첨삭본의 등급과 같을 때만 바꾼다 (2026-12-11 사용자 지시): 배치는 선생님이 먼저 매긴
# A/B/C를 그대로 두므로(SQL_SAVE), 다르면 선생님 등급이다. AI 등급을 모르면(None) 바꾸지 않는다.
# ? 자리: 새 html, 기존 AI 등급, 새 grade, id, 시스템 id, 읽어 둔 기존 html
SQL_RESAVE = """
UPDATE HC_HomeWork_Student
SET ReWriting = ?,
    Eval = CASE WHEN Eval = ? THEN ? ELSE Eval END
WHERE HomeWorkStudentIdx = ?
  AND CorrectMpIdx = ?
  AND ReWriting = CAST(? AS varchar(max))
"""
# pyodbc가 긴 문자열을 ntext로 보내서 varchar(max)와 = 비교가 안 된다 (오류 402) -> CAST


_OLD_GRADE = re.compile(r"Grade:\s*(?:<[^>]*>\s*)*([ABC])\b")


def old_ai_grade(old_html: str) -> str | None:
    """기존 AI 첨삭본 끝에 적힌 등급 (Grade: B). 없으면 None"""
    found = _OLD_GRADE.findall(old_html or "")
    return found[-1] if found else None


def resave(conn, essay_id: int, html: str, grade: str, old_html: str) -> bool:
    """덮어썼으면 True. 그 사이 선생님이 고쳤거나 첨삭본이 바뀌었으면 False.
    등급은 DB 등급이 기존 AI 등급과 같을 때만 바꾼다 (선생님이 먼저 매긴 등급은 그대로)"""
    html = html.encode("ascii", "xmlcharrefreplace").decode("ascii")  # save()와 같은 이유
    cur = conn.cursor()
    cur.execute(SQL_RESAVE, html, old_ai_grade(old_html), grade, essay_id, SYSTEM_MPIDX, old_html)
    return cur.rowcount == 1


# ---- 주제 찾기용 (읽기만, programs/essay/topic.py, 2026-11-30) ----
# 같은 숙제(같은 반)의 다른 아이 글
SQL_ITEM_WRITINGS = """
SELECT TOP 40 a.Writing FROM HC_HomeWork_Student a
WHERE a.HomeWorkItemIdx = ? AND a.Writing <> ''
ORDER BY a.HomeWorkStudentIdx
"""
# 같은 교재 단원, 날짜 범위 안의 글. 디베이트 "Day 1" 단원은 달마다 다른 주제에 다시 쓰여서
# (퍼플 Day 1: 9월 beach, 10월 smartphones, 11월 homework) 그 글 날짜 근처만 본다.
# 단원에 연결된 숙제(HC_HomeWork_Detail)부터 좁혀야 빠르다
SQL_UNIT_WRITINGS = """
SELECT TOP 60 a.Writing FROM HC_HomeWork_Student a
WHERE a.HomeWorkItemIdx IN (SELECT d.HomeWorkItemIdx FROM HC_HomeWork_Detail d WHERE d.BookUnitIdx = ?)
  AND a.Wdate BETWEEN ? AND ? AND a.Writing <> ''
ORDER BY a.Wdate DESC, a.HomeWorkStudentIdx
"""

# 같은 교재의 모든 단원, 날짜 범위 안의 글 (디베이트, 2026-12-21): 같은 숙제·단원 글이 한두 편뿐일 때 쓴다
SQL_BOOK_WRITINGS = """
SELECT TOP 100 a.Writing FROM HC_HomeWork_Student a
WHERE a.HomeWorkItemIdx IN (
        SELECT d.HomeWorkItemIdx FROM HC_HomeWork_Detail d
        JOIN P_Book_Unit u ON u.BookUnitIdx = d.BookUnitIdx
        WHERE u.BookJaeGoListIdx = (SELECT BookJaeGoListIdx FROM P_Book_Unit WHERE BookUnitIdx = ?))
  AND a.Wdate BETWEEN ? AND ? AND a.Writing <> ''
ORDER BY a.Wdate DESC, a.HomeWorkStudentIdx
"""


def fetch_item_writings(conn, item_id: int) -> list[str]:
    cur = conn.cursor()
    cur.execute(SQL_ITEM_WRITINGS, item_id)
    return [r[0] for r in cur.fetchall()]


def fetch_unit_writings(conn, unit_id: int, date_from: str, date_to: str) -> list[str]:
    cur = conn.cursor()
    cur.execute(SQL_UNIT_WRITINGS, unit_id, date_from, date_to)
    return [r[0] for r in cur.fetchall()]


def fetch_book_writings(conn, unit_id: int, date_from: str, date_to: str) -> list[str]:
    cur = conn.cursor()
    cur.execute(SQL_BOOK_WRITINGS, unit_id, date_from, date_to)
    return [r[0] for r in cur.fetchall()]
