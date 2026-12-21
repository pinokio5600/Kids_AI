"""양식 문장 reason 자리 교정(fix_reason_slot)과 비어 있는 이름 칸(fix_name_slot), 붙여 쓴 반 이름(fix_class_spacing),
지어낸 반 번호(fix_class_number), 소리말 자리(fix_sound_slot) 회귀 테스트 (programs/essay/terms.py).

실행 (저장소 루트에서): .venv/bin/python -m unittest discover tests
예문은 실제 학생 글이 아니라 양식 모양을 재현하도록 만든 문장이다.
"""
import unittest

from programs.essay.terms import (fix_heading, fix_class_number, fix_class_spacing, fix_name_slot, fix_reason_slot,
                                  fix_sound_slot, keep_un_negation)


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


class ClassSpacing(unittest.TestCase):
    """붙여 쓴 반 이름은 띄우지 않는다 (2026-12-14 사용자 결정). 대소문자·철자 교정은 남긴다"""

    def test_rejoined(self):
        for o, c, want in [("and Iam in nevy3M Today i", "And I am in Navy 3M. Today I", "And I am in Navy3M. Today I"),
                           ("l am in Nay2m.", "I am in Navy 2M.", "I am in Navy2M."),
                           ("I am in Navy3m.", "I am in Navy 3M.", "I am in Navy3M."),
                           ("I'm in PurpleG2M.", "I'm in Purple G2M.", "I'm in PurpleG2M."),
                           ("I'm in Yeoul1T.", "I'm in Yeoul 1T.", "I'm in Yeoul1T."),
                           ("I'm navyT.", "I'm Navy T.", "I'm NavyT."),          # 번호 없는 반 (12-16 배치)
                           ("I'm in purpleT.", "I'm in Purple T.", "I'm in PurpleT.")]:
            self.assertEqual(fix_class_spacing(o, c), want)

    def test_kept(self):
        for o, c in [("I'm in Navy 3m.", "I'm in Navy 3M."),  # 아이가 띄어 씀
                     ("I'm in Navy3m and my friend is in Navy 2M.", "I'm in Navy3M and my friend is in Navy 2M."),
                     ("I am in Navy.", "I am in Navy 3M."),  # 원문에 붙여 쓴 반 이름이 없다
                     ("I came fro9m Busan in 2 months.", "I came from Busan in 2 months."),
                     ("I'm in Navy T.", "I'm in Navy T."),
                     ("Then that ride is fun.", "The T-express is fun.")]:  # 흔한 단어 + 글자는 붙이지 않는다
            self.assertEqual(fix_class_spacing(o, c), c)


class ClassNumber(unittest.TestCase):
    def test_removed(self):
        # 아이가 번호를 안 쓴 반 이름에 모델이 번호를 지어 넣었다 (2026-12-15 배치, Gemma 시험)
        for o, c, want in [("Hi my name is Tom and lm navym", "Hi, my name is Tom and I am Navy 1M.",
                            "Hi, my name is Tom and I am Navy M."),
                           ("I'm in Navy. Today I will talk.", "I'm in Navy 1M. Today I will talk.",
                            "I'm in Navy. Today I will talk."),
                           ("I am in Navy m. Today", "I am in Navy 1M. Today", "I am in Navy M. Today"),
                           ("i am in sammul t l am happy", "I am in Sammul 3M. I am happy", "I am in Sammul T. I am happy"),
                           # name 오타 "nave is"를 반 이름+번호로 보지 않는다 (12-16 배치)
                           ("Hello, my nave is Tom and i'm Navy m .", "Hello, my name is Tom and I'm Navy 1M.",
                            "Hello, my name is Tom and I'm Navy M.")]:
            self.assertEqual(fix_class_number(o, c), want)

    def test_kept(self):
        for o, c in [("I am in navy1m", "I am in Navy1M."),
                     ("I am in Nave 4m.", "I am in Navy 4M."),        # 철자 교정
                     ("I am in navy 2n", "I am in Navy 2M"),          # 원문에 숫자
                     ("I am navylm. Today", "I am Navy 1M. Today"),   # l = 1 오타
                     ("I am in Navy IM.", "I am in Navy 1M."),        # I = 1 오타
                     ("I am in Navy I M ", "I am in Navy 1M."),
                     ("I'm in navy one", "I'm in Navy 1M"),           # 번호를 글자로
                     ("I'm in sammul threeM.", "I'm in Sammul 3M.")]:
            self.assertEqual(fix_class_number(o, c), c)

    def test_own_number_restored(self):
        # 아이가 쓴 번호를 모델이 다른 번호로 바꿨다 (2026-12-15 Gemma 확인 실행: "Nany2m" -> "Navy 1M")
        self.assertEqual(fix_class_number("i'm Nany2m.", "I'm Navy 1M."), "I'm Navy 2M.")
        self.assertEqual(fix_class_number("I am in navy 3m", "I am in Navy 1M"), "I am in Navy 3M")
        self.assertEqual(fix_class_spacing("i'm Nany2m.", fix_class_number("i'm Nany2m.", "I'm Navy 1M.")),
                         "I'm Navy2M.")
        # 아이가 쓴 반 글자(T/M)를 바꾼 것 (12-16 배치 "Navy1T" -> "Navy 1M")
        o = "Hello, my name is Tom and l`m Navy1T."
        self.assertEqual(fix_class_spacing(o, fix_class_number(o, "Hello, my name is Tom and I'm Navy 1M.")),
                         "Hello, my name is Tom and I'm Navy1T.")


class SoundSlot(unittest.TestCase):
    def test_restored(self):
        # 2026-12-15 배치: 아이가 고른 소리말을 다른 말로 바꿨다
        for o, c, want in [("It sounds chompy when I eat .", "It sounds crunchy when I eat it.",
                            "It sounds chompy when I eat it."),
                           ("it sounds squid snack when i eat .", "It sounds squishy when I eat it.",
                            "It sounds squid snack when I eat it.")]:
            self.assertEqual(fix_sound_slot(o, c), want)

    def test_kept(self):
        for o, c in [("It sound slurp when l eat .", "It sounds slurpy when I eat it."),
                     ("It sounds squid snack when I eat .", "It sounds like a squid snack when I eat it."),
                     ("It sounds eat a meat sounds when I eat.", "It sounds like eating meat when I eat it."),
                     ("It sounds when it raw when i eat.", "It sounds raw when I eat it."),
                     # 빈칸에 소리말이 없다: 되돌리면 "It sounds when it raw when I eat it raw."
                     ("It sounds when it raw when i eat.", "It sounds crunchy when I eat it raw.")]:
            self.assertEqual(fix_sound_slot(o, c), c)


if __name__ == "__main__":
    unittest.main()


class Heading(unittest.TestCase):
    def test_restored(self):
        cases = [
            ("[Body]\nI like dogs.\n[Conclusion] Thank you for listening.",
             "I like dogs.\nThank you for listening.",
             "[Body]\nI like dogs.\n[Conclusion] Thank you for listening."),
            ("♡ Introduction Hello, my name is Tom.\n♡ Body\nI like cats.",
             "Hello, my name is Tom.\nI like cats.",
             "♡ Introduction Hello, my name is Tom.\n♡ Body\nI like cats."),
            ("Body:If ai develop, ai can work.", "If AI develops, AI can work.", "Body:If AI develops, AI can work."),
            ("(Rebuttal)\nThe gov side said X.", "The gov side said X.", "(Rebuttal)\nThe gov side said X."),
        ]
        for o, c, want in cases:
            self.assertEqual(fix_heading(o, c), want)

    def test_kept(self):
        cases = [
            ("[Body]\nI like dogs.", "Body\nI like dogs."),                    # 괄호만 바꾼 제목은 있는 것으로 본다
            ("Body language is important.", "Body language is important."),  # 제목이 아닌 아이 문장
            ("[Body]\nI like dogs.", "Totally different text."),             # 자리를 못 찾으면 넣지 않는다
            ("♡ Body\nI like dogs. I like cats.", "Hello. I like dogs. I like cats."),  # 합친 줄 중간에는 넣지 않는다
        ]
        for o, c in cases:
            self.assertEqual(fix_heading(o, c), c)


class KeepUnNegation(unittest.TestCase):
    def test_flipped(self):
        cases = [
            ("This is unimportant because he lies.", "This is important because he lies.", "This is unimportant because he lies."),
            ("their research is unvaluable.", "their research is invaluable.", "their research is not valuable."),
            ("they are unvaluable and poor", "They are invaluable and poor.", "They are not valuable and poor."),
            ("It is a unfair rule.", "It is a fair rule.", "It is a unfair rule."),
        ]
        for o, c, want in cases:
            self.assertEqual(keep_un_negation(o, c), want)

    def test_kept(self):
        cases = [
            ("It is uncorrect.", "It is incorrect."),
            ("black people are more unvaluable than", "black people are less valuable than"),
            ("It is unvaluable.", "It is not valuable."),
            ("It wouldn't be unfair if", "It wouldn't be fair if"),     # 아이 말이 앞뒤가 안 맞아 모델이 바로잡은 것 (평가셋 6876876)
            ("You must go unless he eat.", "You must go less he eats."),  # 부정이 아닌 un-
            ("He is under the tree until night.", "He is in the tree till night."),
            ("It brings bad unluck.", "It brings bad luck."),            # be동사 뒤가 아닌 없는 낱말
            ("It is invaluable.", "It is invaluable."),                 # 아이가 쓴 invaluable은 그대로
        ]
        for o, c in cases:
            self.assertEqual(keep_un_negation(o, c), c)
