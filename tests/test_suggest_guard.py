"""개선 제안 거르기(programs/essay/suggest_guard.py) 회귀 테스트 (2026-12-02 추가분).

실행 (저장소 루트에서): .venv/bin/python -m unittest discover tests
예문은 실제 학생 글이 아니라 같은 실수를 재현한 문장이다.
"""
import unittest

from programs.essay.suggest_guard import filter_suggestions

TWO_REASONS = ("I agree with the motion that students should not have homework.\n"
               "The most important reason is that students need rest.\n"
               "The next important reason is that they study a lot at school.\n"
               "Therefore, students should not have homework.")

# 1분 스피치 문장 틀 (빈칸만 채우는 숙제, 2026-12-11)
FRAME_SPEECH = ("Hello, my name is Mina and I am in Navy 4M.\n"
                "Today I will talk about the food I like.\n"
                "People around the world like to eat delicious food.\n"
                "I like to eat bread.\nIt tastes sweet.\nIt sounds soft when I eat it.\n"
                "I like to eat it because it is warm.\n"
                "What food makes you happy?\nThank you for listening to my speech!")


class Dropped(unittest.TestCase):
    def check(self, essay, suggestion, corrected=None):
        kept, dropped = filter_suggestions(essay, [suggestion], corrected if corrected is not None else essay)
        self.assertEqual(kept, [], f"안 지워짐: {suggestion}")

    def test_criticizes_ai_inserted_phrase(self):
        # 아이는 "donation"만 썼고 "making donations"는 AI 첨삭이 넣었다
        self.check("We can use money for research and donation.",
                   "Use exact words like 'donating' instead of general phrases like 'making donations'.",
                   "We can use money for research and making donations.")

    def test_change_ai_word(self):
        # 아이가 쓴 "behave"를 AI가 "build"로 바꿨는데 그 'build'를 고치라고 함
        self.check("If we behave that, it can help the town.",
                   "Check that you use correct verb forms, such as changing 'build' to 'building'.",
                   "If we build that, it can help the town.")

    def test_more_reasons_in_two_reason_frame(self):
        self.check(TWO_REASONS, "Write another reason about homework because you only have two.")

    def test_do_not_start_with_first(self):
        self.check("First, it helps. Second, it is fun.",
                   "Try starting your sentences with different words instead of 'First' or 'Second'.")


class Kept(unittest.TestCase):
    def check(self, essay, suggestion, corrected=None, expected=None):
        kept, dropped = filter_suggestions(essay, [suggestion], corrected if corrected is not None else essay)
        self.assertEqual(kept, [expected or suggestion], f"지워짐: {dropped}")

    def test_grammar_example_with_fixed_form(self):
        # "changing 'X' to 'Y'"의 Y(고친 결과)는 AI가 넣은 말이어도 지목한 말이 아니다
        self.check("It make people happy. It make me sad. It make us tired.",
                   "Check subject-verb agreement, such as changing 'it make' to 'it makes'.",
                   "It makes people happy. It makes me sad. It makes us tired.")

    def test_recommends_correct_form(self):
        self.check("The rule make people sad. It make me tired. This make us angry.",
                   "Practice using 'makes' instead of 'make' when the subject is singular.",
                   "The rule makes people sad. It makes me tired. This makes us angry.")

    def test_child_word_respelled(self):
        # 아이 단어의 철자만 고친 말은 아이가 쓴 말
        self.check("Homework is benefical. Homework is benefical for us.",
                   "Use more exact words instead of repeating 'beneficial' so often.",
                   "Homework is beneficial. Homework is beneficial for us.")

    def test_more_reasons_without_frame(self):
        self.check("I like summer. It is warm.", "Add one more reason why you like summer.")

    def test_frame_speech_detail(self):
        # 채운 빈칸을 자세히 하라는 제안은 남긴다
        for sug in ["Add one more sentence about why bread makes you happy.", "Add another reason why you like bread.",
                    "Tell us what kind of bread you like to eat."]:
            self.check(FRAME_SPEECH, sug)

    def test_other_outside_frame_speech(self):
        # 틀 스피치가 아닌 글에서는 other 제안을 건드리지 않는다
        self.check("I like summer. It is warm. Do you like summer? Thank you for reading.",
                   "Tell us what other seasons you like.")

    def test_reason_because_fixed(self):
        self.check("I like summer. It is warm.", "Add a reason because summer is fun.",
                   expected="Add a reason why summer is fun.")


class ExampleAndRealFilter(unittest.TestCase):
    """예시·실존 인물 필터 좁히기 (2026-12-17, Gemma 개발셋)"""
    ESSAY = ("I think students should have a class president.\n"
             "The most important reason is that a president builds trust in the class.\n"
             "The next important reason is that a president helps with homework.\n"
             "For example, my class president helped me with my math homework.\n"
             "Therefore, every class needs a president.")

    def kept(self, s):
        return filter_suggestions(self.ESSAY, [s], self.ESSAY)[0]

    def test_example_for_reason_without_example_kept(self):
        self.assertTrue(self.kept("Add an example for your reason about trust."))

    def test_example_for_reason_with_example_dropped(self):
        self.assertFalse(self.kept("Add an example for the homework reason."))

    def test_generic_example_dropped(self):
        self.assertFalse(self.kept("Add more examples to support your ideas."))

    def test_grammar_habit_not_taken_for_conclusion_or_transition(self):
        # 문장 일부만 보고 결론·연결어 제안으로 잘못 지웠다 (2026-12-21 배치)
        essay = ("I like dogs. First, they are fun. For example, my dog plays with me. Also, they are kind. "
                 "Therefore, I like dogs. In conclusion, dogs are good.")
        run = lambda s: filter_suggestions(essay, [s], essay)[0]
        for s in ["Practice using -s at the end of words.", "Put a period at the end of each sentence.",
                  "Practice using prepositions correctly to connect your ideas more smoothly."]:
            self.assertEqual(run(s), [s])
        for s in ["Say your opinion at the end of your essay.", "Write your opinion at the end.",
                  "Try to connect your ideas more smoothly.", "Use more connecting words to join your sentences."]:
            self.assertEqual(run(s), [], s)

    def test_more_about_existing_example_kept(self):
        # 이미 있는 예시를 더 쓰라는 제안은 남긴다 (2026-12-21 배치)
        for s in ["Add more about the math homework example.", "Add a feeling about homework to your example.",
                  "Use more words to talk about the president example."]:
            self.assertTrue(self.kept(s), s)
        self.assertFalse(self.kept("Add another example to your essay."))
        self.assertFalse(self.kept("Give your reader more examples."))

    def test_real_as_topic_word_kept(self):
        essay = "I think real pets are better than AI pets.\nReal pets love us.\nSo real pets are better."
        self.assertTrue(filter_suggestions(essay, ["Tell why real pets give more happiness."], essay)[0])

    def test_real_example_dropped(self):
        self.assertFalse(self.kept("Add a real example of a president who helped a class."))


class PraiseFilter(unittest.TestCase):
    """제안 칸의 칭찬 지우기 (2026-12-18 배치)"""
    ESSAY = "I like summer. It is warm. For example, I swim in the sea. So I like summer."

    def run_filter(self, s):
        return filter_suggestions(self.ESSAY, [s], self.ESSAY)[0]

    def test_pure_praise_dropped(self):
        for s in ["Your reasons were very clear and easy to understand. Well done!",
                  "You did a wonderful job using examples like the sea to support your ideas!",
                  "Great job using words like 'For example'!",
                  "Your arguments are very strong! You explained both sides very well."]:
            self.assertEqual(self.run_filter(s), [], s)

    def test_praise_removed_advice_kept(self):
        self.assertEqual(self.run_filter("You did a great job explaining summer! To make it even better, you could "
                                         "tell why the sea is fun."),
                         ["You could tell why the sea is fun."])

    def test_advice_with_praise_word_kept(self):
        for s in ["Your conclusion is clear, but you could say your two reasons again.",
                  "Add one more sentence about why the sea is wonderful.",
                  "Use more specific words instead of saying things are 'great'.",
                  "Pick one side so your opinion is very clear."]:
            self.assertEqual(self.run_filter(s), [s], s)


if __name__ == "__main__":
    unittest.main()
