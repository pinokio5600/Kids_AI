"""양식 문장 reason 자리 교정(fix_reason_slot)과 비어 있는 이름 칸(fix_name_slot) 회귀 테스트 (programs/essay/terms.py).

실행 (저장소 루트에서): .venv/bin/python -m unittest discover tests
예문은 실제 학생 글이 아니라 양식 모양을 재현하도록 만든 문장이다.
"""
import unittest

from programs.essay.terms import fix_name_slot, fix_reason_slot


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


class NameSlot(unittest.TestCase):
    ORIG = "hello, my name is  and i am in navy3M today i will talk about the food i like."

    def test_filled(self):
        # 2026-12-14 배치: 이름을 빼먹은 칸에 모델이 "And"를 이름처럼 넣었다
        want = "Hello, my name is [your name] and I am in Navy 3M. Today I will talk about the food I like."
        for c in ("Hello, my name is And and I am in Navy 3M. Today I will talk about the food I like.",
                  "Hello, my name is  and I am in Navy 3M. Today I will talk about the food I like.",
                  "Hello, my name is, and I am in Navy 3M. Today I will talk about the food I like.",
                  want):
            self.assertEqual(fix_name_slot(self.ORIG, c), want)

    def test_kept(self):
        # 원문에 이름이 있으면 (한 번만 써도) 건드리지 않는다
        self.assertEqual(fix_name_slot("my name is tom and i am in Navy 1M.", "My name is Tom and I am in Navy 1M."),
                         "My name is Tom and I am in Navy 1M.")
        self.assertEqual(fix_name_slot("Hello, my name is ___Tom___ and I'm in Navy 1M.",
                                       "Hello, my name is Tom and I'm in Navy 1M."),
                         "Hello, my name is Tom and I'm in Navy 1M.")
        # 모델이 이름 문장을 다시 써서 어느 칸인지 모르면 그대로
        self.assertEqual(fix_name_slot(self.ORIG, "Hello. I am in Navy 3M."), "Hello. I am in Navy 3M.")


if __name__ == "__main__":
    unittest.main()
