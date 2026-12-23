"""입장 검사 1단계 글자 규칙(programs/essay/stance.py) 회귀 테스트 (2026-12-09 추가분: restated_motion).

실행 (저장소 루트에서): .venv/bin/python -m unittest discover tests
예문은 실제 학생 글이 아니라 같은 실수를 재현한 글이다.
"""
import unittest

from programs.essay.stance import lexical_conflict, restated_motion, stated_side, written_motion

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


    def test_conclusion_typo(self):
        # 결론 첫머리 철자가 틀려도 결론으로 본다 (2026-12-10 배치)
        text = essay("I disagree with the motion, heroes are born.", "therefor, heroes are born.")
        self.assertIsNotNone(restated_motion(text))
        text = essay("I disagree with the motion, heroes are born.", "There fore heroes are born.")
        self.assertIsNotNone(restated_motion(text))

    def test_wrapped_conclusion_with_then(self):
        # 줄을 꺾어 쓴 결론, than을 then으로 쓴 결론 (2026-12-10 배치)
        text = essay('I disagree with the motion,"AI pets are better than real pets."',
                     "It is fun. therefore,AI pets are\n an better then real pets.")
        self.assertEqual(restated_motion(text)[1], "therefore,AI pets are an better then real pets.")

    def test_agree_then_opposite_claim(self):
        # 찬성한다면서 결론에 비교를 뒤집어 쓴 글 (2026-12-21 배치)
        text = essay('I agree with the motion,\n"Robots are better than pets."',
                     "Therefore, pets are better than robots.")
        self.assertEqual(restated_motion(text)[1], "Therefore, pets are better than robots.")
        text = essay("I agree with the motion that students should not have homework.",
                     "Therefore, students should have homework.")
        self.assertIsNotNone(restated_motion(text, TOPIC))

    def test_last_sentence_is_conclusion(self):
        # therefore가 없어도 글의 마지막 문장이면 결론으로 본다. 끝인사는 건너뛴다
        first = "I disagree with the motion, kids should have a bedtime."
        self.assertIsNotNone(restated_motion(essay(first, "There kids should have a bedtime.")))
        self.assertIsNotNone(restated_motion(essay(first, "Kids should have a bedtime.\nThank you for listening.")))

    def test_child_motion_differs_from_topic(self):
        # 아이가 주제를 다른 말로 바꿔 썼으면 숙제 주제와 비교한다
        text = essay("I disagree with the motion that teachers give us too much work.",
                     "Therefore, students should not have homework.")
        self.assertEqual(restated_motion(text, TOPIC)[2], "students should not have homework")

    def test_conclusion_restates_child_motion(self):
        # 아이가 옮겨 쓴 주제가 숙제 주제와 달라도, 그 말에 반대하고 결론에 그대로 쓰면 건다 (2026-12-23 배치)
        topic = 'Motion: "heroes are born rather than made"'
        text = essay('I disagree with the motion, "great heroes are made with hard work."',
                     'Therefore, great heroes are made with hard work.')
        self.assertEqual(restated_motion(text, topic)[2], 'great heroes are made with hard work.')

    def test_conclusion_negates_first_claim(self):
        # 찬성한다면서 결론에 주제의 앞 주장만 뒤집어 씀 (2026-12-23 배치)
        text = essay('I agree with the motion that heroes are born rather than made.',
                     'That is why I believe heroes are not born with special powers.')
        self.assertIsNotNone(restated_motion(text))
        text = essay('I disagree with the motion that heroes are born rather than made.',
                     'Therefore, heroes are born with special powers.')
        self.assertIsNotNone(restated_motion(text))


class WrittenMotion(unittest.TestCase):
    def test_child_motion(self):
        first = "I disagree with the motion that real pets are better than AI pets."
        self.assertEqual(written_motion(essay(first, "Bye."), first), "real pets are better than AI pets.")

    def test_none_when_not_written(self):
        self.assertIsNone(written_motion(essay("I agree with the motion.", "Bye."), "I agree with the motion."))


class Side(unittest.TestCase):
    def test_misspelled_disagree(self):
        for s in ("I adisgree with the motion.", "In conclusion, l dis agree with the motion.", "I diagree with it.",
                  "I don;t agree with it.", "I desagree with the motion."):
            self.assertEqual(stated_side(s), "against", s)
        self.assertEqual(stated_side("I agree with the motion."), "for")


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

    def test_wrapped_conclusion_keeps_side(self):
        text = essay('I disagree with the motion,"AI pets are better than real pets."',
                     "It is fun. therefore,real pets are\n better then AI pets.")
        self.assertIsNone(restated_motion(text))

    def test_there_is_not_conclusion(self):
        # 글 중간의 "There ~"는 결론이 아니다 (마지막 문장이면 결론으로 본다)
        text = essay("I disagree with the motion, kids should have a bedtime.\nThere kids should have a bedtime.",
                     "Therefore, kids can choose when to sleep.")
        self.assertIsNone(restated_motion(text))

    def test_agree_then_other_comparison(self):
        text = essay('I agree with the motion,\n"Robots are better than pets."',
                     "Therefore, robots are better than pets.")
        self.assertIsNone(restated_motion(text))

    def test_last_sentence_is_thanks(self):
        text = essay("I agree with the motion that kids should have a bedtime.",
                     "Therefore, kids should have a bedtime.\nThank you for listening.")
        self.assertIsNone(restated_motion(text))

    def test_disagree_with_other_people(self):
        # 남의 의견에 반대한 것은 아이 입장이 아니다 (2026-12-21 배치)
        text = essay('I agree with the motion "Zoos do more harm than good." Some people say they do more good, '
                     "but I disagree for two reasons.", "I believe that zoos do more harm than good.")
        self.assertIsNone(lexical_conflict(text))
        self.assertIsNone(restated_motion(text))

    def test_first_claim_keeps_side(self):
        text = essay('I agree with the motion that heroes are born rather than made.',
                     'That is why I believe heroes are born with special powers.')
        self.assertIsNone(restated_motion(text))
        text = essay('I disagree with the motion that heroes are born rather than made.',
                     "Therefore, heroes aren't born with special powers.")
        self.assertIsNone(restated_motion(text))

    def test_no_motion(self):
        text = essay("I disagree with this idea.", "Therefore, homework is good for us.")
        self.assertIsNone(restated_motion(text))


if __name__ == "__main__":
    unittest.main()
