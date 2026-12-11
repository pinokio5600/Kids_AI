"""과제 양식 걷어내기(programs/essay/clean.py) 회귀 테스트.

실행 (저장소 루트에서): .venv/bin/python -m unittest discover tests
예문은 실제 학생 글이 아니라 과제 양식 모양을 재현하도록 만든 문장이다.
"""
import unittest

from programs.essay.clean import strip_scaffolding


class EnglishTemplateLabel(unittest.TestCase):
    """괄호 안 영어 양식 표시 (2026-12-11 배치)"""

    def test_speech_template_labels_dropped(self):
        text = ("Hello, my name is mina (name) and I am in Navy 4M (class).\n"
                "I like to eat tomato soup. (name of food)\n"
                "It taste sweet. (taste)\n"
                "I like to eat it because it is warm. (reason)")
        self.assertEqual(strip_scaffolding(text),
                         "Hello, my name is mina and I am in Navy 4M.\n"
                         "I like to eat tomato soup.\n"
                         "It taste sweet.\n"
                         "I like to eat it because it is warm.")

    def test_question_and_choice_hints_dropped(self):
        self.assertEqual(strip_scaffolding("such as eyes (what part?), and skin (what part?)."),
                         "such as eyes, and skin.")
        self.assertEqual(strip_scaffolding("I enjoy it because its taste. (taste/texture/smell/any other reason)."),
                         "I enjoy it because its taste.")
        self.assertEqual(strip_scaffolding("I don't like it because of its smell (taste/texture/smell/any other reason)."),
                         "I don't like it because of its smell.")

    def test_child_parentheses_kept(self):
        for text in ["It is an artificial intelligence (AI) assistant.",
                     "Computers use a GPU (graphics processing unit).",
                     "The rationale (reason) was that they are friends.",
                     "My favorite character in a movie(cartoon) is Wade.",
                     "It can hurt the victim(s) a lot.",
                     "i introduce (what is the true friendship?).",
                     "(Rebuttal)",
                     "especially between may (month) and june."]:
            self.assertEqual(strip_scaffolding(text), text)

    def test_unfilled_choice_kept(self):
        # 아이가 고르지 않은 칸: 지우면 문장이 깨진다
        for text in ["It tasted (good / bad)!", "I am here to (affirm/dissent) the motion.",
                     "On the other hand, I (dislike/don't prefer) pizza."]:
            self.assertEqual(strip_scaffolding(text), text)


if __name__ == "__main__":
    unittest.main()
