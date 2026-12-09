"""입장 검사 1단계 글자 규칙(programs/essay/stance.py) 회귀 테스트 (2026-12-09 추가분: restated_motion).

실행 (저장소 루트에서): .venv/bin/python -m unittest discover tests
예문은 실제 학생 글이 아니라 같은 실수를 재현한 글이다.
"""
import unittest

from programs.essay.stance import restated_motion

TOPIC = 'Motion: "students should not have homework"'


def essay(first: str, last: str) -> str:
    return (f"{first}\n"
            "The most important reason is that homework helps us review.\n"
            "The next important reason is that we can study at home.\n"
            f"{last}")


class Flagged(unittest.TestCase):
    """반대한다고 해 놓고 결론에 모의 주제를 그대로 쓴 글은 2단계 판정으로 넘긴다"""

    def test_motion_on_next_line(self):
        text = essay('I disagree with the motion,\n"Pets are better than robots."',
                     "Therefore, pets are better than robots.")
        self.assertEqual(restated_motion(text)[1], "Therefore, pets are better than robots.")

    def test_motion_after_that(self):
        text = essay("I disagree with the motion that kids should have a bedtime.",
                     "In conclusion, kids should have a bedtime.")
        self.assertIsNotNone(restated_motion(text))

    def test_motion_from_topic(self):
        # 따옴표를 ``로 써서 글에서 못 찾으면 숙제 주제에서 가져온다
        text = essay("I disagree with the motion,\n`` students should not have homework.``",
                     "Therefore, students should not have homework.")
        self.assertEqual(restated_motion(text, TOPIC)[2], "students should not have homework")


class NotFlagged(unittest.TestCase):
    def test_conclusion_keeps_side(self):
        text = essay("I disagree with the motion that students should not have homework.",
                     "Therefore, students should have homework.")
        self.assertIsNone(restated_motion(text, TOPIC))

    def test_agree_first(self):
        text = essay("I agree with the motion that students should not have homework.",
                     "Therefore, students should not have homework.")
        self.assertIsNone(restated_motion(text, TOPIC))

    def test_conclusion_states_against_again(self):
        text = essay("I disagree with the motion that students should not have homework.",
                     "In conclusion, I disagree with the motion that students should not have homework.")
        self.assertIsNone(restated_motion(text, TOPIC))

    def test_compared_words_swapped_back(self):
        text = essay('I disagree with the motion,\n"Pets are better than robots."',
                     "Therefore, robots are better than pets.")
        self.assertIsNone(restated_motion(text))

    def test_no_motion(self):
        text = essay("I disagree with this idea.", "Therefore, homework is good for us.")
        self.assertIsNone(restated_motion(text))


if __name__ == "__main__":
    unittest.main()
