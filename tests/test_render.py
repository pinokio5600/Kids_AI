"""첨삭 HTML 만들기(programs/essay/render.py) 회귀 테스트 (2026-12-09 추가분: 띄어쓰기·줄바꿈 표시).

실행 (저장소 루트에서): .venv/bin/python -m unittest discover tests
예문은 실제 학생 글이 아니라 같은 실수를 재현한 문장이다.
"""
import unittest

from programs.essay.render import STYLE_DEL, STYLE_INS, render_body


def show(original: str, corrected: str) -> str:
    """지운 것 ~~x~~, 넣은 것 **x**, 줄바꿈 \n 으로 바꿔서 보기 쉽게"""
    h = render_body(original, corrected)
    return (h.replace(f'<span style="{STYLE_DEL}">', "~~").replace(f'<span style="{STYLE_INS}">', "**")
            .replace("</span>", "|").replace("<br>", "\n"))


class Display(unittest.TestCase):
    def test_line_break_kept_after_deleted_period(self):
        # 줄 끝 "..": 지운 "." 뒤 원문 줄바꿈을 지킨다 (두 줄이 붙었다)
        self.assertEqual(show("I have screentime..\nFor example, it is fun.", "I have screentime.\nFor example, it is fun."),
                         "I have screentime.~~.|\nFor example, it is fun.")
        self.assertEqual(show("I like dogs dogs\nThey are cute.", "I like dogs\nThey are cute."),
                         "I like dogs ~~dogs|\nThey are cute.")

    def test_no_space_before_period_after_deleted_words(self):
        self.assertEqual(show("It is delicious is great taste.", "It is delicious."), "It is delicious ~~is great taste|.")
        self.assertEqual(show('He said "AI pets"/ Then', 'He said "AI pets". Then'), 'He said "AI pets"~~/|**.| Then')

    def test_no_space_after_hyphen(self):
        self.assertEqual(show("I like E-booksare good.", "I like e-books are good."),
                         "I like ~~E| **e|-~~booksare| **books are| good.")

    def test_spacing_kept_between_words(self):
        # 예전처럼: 지운 단어는 앞뒤 단어와 띄우고, 쉼표는 앞 단어에 붙인다
        self.assertEqual(show("Today i go school.", "Today I go to school."), "Today ~~i| **I| go **to| school.")
        self.assertEqual(show("I like very dogs.", "I like dogs."), "I like ~~very| dogs.")
        self.assertEqual(show("I like apples , and pears.", "I like apples and pears."), "I like apples~~,| and pears.")

    def test_new_word_not_glued_when_model_breaks_line(self):
        # 모델이 원문에 띄어쓰기가 없던 자리("like.")에서 줄을 바꾸고 낱말을 넣어도 앞말과 띄운다 (2026-12-29 점검)
        self.assertEqual(show("We play a lot.\nIt is fun.", "We play a lot\ntogether. It is fun."),
                         "We play a lot **together|.\nIt is fun.")

    def test_line_start_period_moved_to_line_end(self):
        # 줄 맨 앞에 찍은 마침표를 앞 줄 끝으로 옮기면 넣은 것·지운 것으로 보인다 (같은 토큰이라 안 보였다, 2026-12-24)
        self.assertEqual(show("We have talents\n.For example, I draw.", "We have talents.\nFor example, I draw."),
                         "We have talents**.|\n~~.|For example, I draw.")
        self.assertEqual(show("it can cheat with ai\n.\nAnd the times", "it can cheat with AI.\nAnd the times"),
                         "it can cheat with ~~ai| **AI.|\n~~.|\nAnd the times")
        # 모델이 빈 줄을 넣어도 원문 줄 모양대로
        self.assertEqual(show("we can't see well\n.\nTry it.", "we can't see well.\n\nTry it."),
                         "we can't see well**.|\n~~.|\nTry it.")
        # 글 끝에 혼자 남은 마침표는 지운 것으로만
        self.assertEqual(show("Thank you.\n.", "Thank you."), "Thank you.\n~~.|")


if __name__ == "__main__":
    unittest.main()
