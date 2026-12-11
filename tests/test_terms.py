"""양식 문장 reason 자리 교정(programs/essay/terms.py fix_reason_slot) 회귀 테스트.

실행 (저장소 루트에서): .venv/bin/python -m unittest discover tests
예문은 실제 학생 글이 아니라 양식 모양을 재현하도록 만든 문장이다.
"""
import unittest

from programs.essay.terms import fix_reason_slot


class ReasonSlot(unittest.TestCase):
    def test_fixed(self):
        # 2026-12-11 배치: 모델이 "seaxon"을 "season"으로 고치고 아이가 쓴 "season"도 그대로 뒀다
        self.assertEqual(fix_reason_slot("The most important season is that we need to take care of them."),
                         "The most important reason is that we need to take care of them.")
        self.assertEqual(fix_reason_slot("The next important seaxon is because pets are fun."),
                         "The next important reason is because pets are fun.")
        self.assertEqual(fix_reason_slot("The next important reson is that x. The most important resons are that y."),
                         "The next important reason is that x. The most important reasons are that y.")

    def test_kept(self):
        for s in ("The most important reason is that x.",
                  "The next important thing is that x.",
                  "The most important lesson is that x.",
                  "The most important region is that x.",  # 있는 단어는 아이가 고른 말일 수 있다
                  "The most important season is summer.",  # 양식 문장(is that / is because)이 아니다
                  "I like the season because it is warm."):
            self.assertEqual(fix_reason_slot(s), s)


if __name__ == "__main__":
    unittest.main()
