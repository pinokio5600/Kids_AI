"""문법 점수 기준 (programs/essay/rubric.py): 100단어당 실수 수 -> 점수"""
import unittest
from itertools import product

from programs.essay.rubric import grammar_score, letter_grade


def score(mistakes: int, case_only: int = 0) -> int:
    """100단어 글에서 mistakes개는 낱말을, case_only개는 대소문자만 고쳤을 때의 점수"""
    words = ["w" + a + b for a, b in product("abcdefghij", repeat=2)]  # 서로 다른 낱말 (같은 말이면 짝짓기가 애매하다)
    fixed = words[:]
    for k in range(mistakes):
        fixed[k * 2] = "cat"
    for k in range(case_only):
        fixed[99 - k * 2] = words[99 - k * 2].capitalize()
    return grammar_score(" ".join(words), " ".join(fixed))


class GrammarScore(unittest.TestCase):
    def test_cutoffs(self):
        for n, want in ((0, 5), (6, 5), (7, 4), (11, 4), (12, 3), (17, 3), (18, 2), (24, 2), (25, 1), (40, 1)):
            self.assertEqual(score(n), want, n)

    def test_case_only_counts_half(self):
        self.assertEqual(score(6, 1), 5)  # 6.5개
        self.assertEqual(score(6, 2), 4)  # 7개

    def test_letter_grade(self):
        self.assertEqual([letter_grade(n) for n in (20, 17, 16, 14, 13)], ["A", "A", "B", "B", "C"])


if __name__ == "__main__":
    unittest.main()
