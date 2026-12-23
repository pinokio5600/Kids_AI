"""문장부호 사후 교정(programs/essay/punct.py) 회귀 테스트.

실행 (저장소 루트에서): .venv/bin/python -m unittest discover tests
예문은 실제 학생 글이 아니라 배치에서 나온 실수를 재현하도록 만든 문장이다.
"""
import unittest

from programs.essay.punct import fix_punct


class Quotes(unittest.TestCase):
    def test_mismatched_closing_quote_restored(self):
        original = 'I disagree with the motion, "Homework does more harm than good to studnets." for two reasons.'
        corrected = 'I disagree with the motion, "Homework does more harm than good to students,\' for two reasons.'
        self.assertEqual(fix_punct(original, corrected),
                         'I disagree with the motion, "Homework does more harm than good to students," for two reasons.')

    def test_mismatched_opening_quote_restored(self):
        original = "Many people ask“Can homework help for students?”."
        corrected = "Many people ask 'Can homework help students?”."
        self.assertEqual(fix_punct(original, corrected), "Many people ask “Can homework help students?”.")

    def test_both_quotes_changed_kept(self):
        # 아이의 '...'를 둘 다 "..."로 바꾼 것은 짝이 맞으니 그대로
        original = "I agree with the motion that 'homework is useful'."
        corrected = 'I agree with the motion that "homework is useful."'
        self.assertEqual(fix_punct(original, corrected), corrected)

    def test_doubled_quote(self):
        original = 'The topic is " homework does more than good.". I think so.'
        corrected = 'The topic is " Homework does more than good."" I think so.'
        self.assertEqual(fix_punct(original, corrected), 'The topic is " Homework does more than good." I think so.')


class Capitals(unittest.TestCase):
    def check(self, corrected, expected, original="x"):
        self.assertEqual(fix_punct(original, corrected), expected)

    def test_connective_after_comma(self):
        self.check("We can live without money, But we cannot live without air.",
                   "We can live without money, but we cannot live without air.")
        self.check("They cannot see anything, So they need help.", "They cannot see anything, so they need help.")

    def test_period_made_comma(self):
        # 원문 마침표를 쉼표로 바꾸고 뒤 대문자를 남김 (2026-12-23 배치), 재첨삭이 올린 대문자 (2026-12-22 배치)
        self.check("He gets a lower score than the first one, This is very strange.",
                   "He gets a lower score than the first one, this is very strange.",
                   "He gets a lower score than the first one. This is very strange.")
        self.check("For example, Scientists work hard.", "For example, scientists work hard.",
                   "For example. scientists work hard.")
        # 이름·I·약어, 원문에 마침표가 없던 쉼표는 그대로
        for o, c in [("We went there. Korea is big.", "We went there, Korea is big."),
                     ("We went there. I like it.", "We went there, I like it."),
                     ("We went there. AI is smart.", "We went there, AI is smart."),
                     ("I like the song Steal the show.", "I like the song, Steal The Show."),
                     ("Ladies and Gentlemen. Team Opposition believes.", "Ladies and Gentlemen, Team Opposition believes.")]:
            self.check(c, c, o)

    def test_name_after_comma_kept(self):
        self.check("I visited Seoul, Paris and Rome.", "I visited Seoul, Paris and Rome.")

    def test_lowercase_after_period(self):
        self.check("We work hard every day. we might still fail.", "We work hard every day. We might still fail.")

    def test_after_period_exceptions(self):
        for text in ("Mr. kim teaches us.", "We met at 7 a.m. and left.", "Terms:\n1. novelty: something new",
                     "Bring snacks, e.g. chips.", "I waited... and waited.", "Use your iPhone. iPhones are popular."):
            self.check(text, text)

    def test_lone_i(self):
        self.check("so i think i'm right.", "so I think I'm right.")

    def test_lone_i_typo_kept(self):
        # "happen i any time"의 i는 in의 오타라 그대로, i.e.도 그대로
        self.check("It can happen i any time, i.e. always.", "It can happen i any time, i.e. always.")


class Spacing(unittest.TestCase):
    def test_article_moved_to_next_line(self):
        original = "It is helpful to people.\nX-ray was invented long ago."
        corrected = "It is helpful to people. The\nX-ray was invented long ago."
        self.assertEqual(fix_punct(original, corrected), "It is helpful to people.\nThe X-ray was invented long ago.")

    def test_article_kept_if_child_wrote_it(self):
        text = "It is helpful to people. The\nX-ray was invented long ago."
        self.assertEqual(fix_punct(text, text), text)

    def test_space_before_punctuation(self):
        self.assertEqual(fix_punct("x", "The X-ray , invented long ago , is useful ."),
                         "The X-ray, invented long ago, is useful.")


if __name__ == "__main__":
    unittest.main()
