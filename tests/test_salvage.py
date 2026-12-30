"""되돌린 문장 다루기(programs/essay/salvage.py) 회귀 테스트.

실행 (저장소 루트에서): .venv/bin/python -m unittest discover tests
예문은 실제 학생 글이 아니라 배치 검사에서 나온 경우를 재현하도록 만든 문장이다.
"""
import asyncio
import json
import unittest
from unittest import mock

from programs.essay.guard import RevertedEdit
from programs.essay.salvage import find_sentence, keep_start_case, retry_problem, salvage, salvage_reverted


class RetryProblem(unittest.TestCase):
    def test_content_words_reordered(self):
        # 어순을 바꿔 뜻이 거꾸로 됨 (더 열심히 연구하게 함 -> 연구를 어렵게 함)
        self.assertEqual(retry_problem("This culture makes teachers do the work harder.",
                                       "This culture makes doing work harder for teachers."), "reordered")

    def test_new_person_subject(self):
        # 한글을 지운 재첨삭은 버린다 (2026-12-15 배치: 옆 줄 재첨삭까지 같이 되돌려졌다)
        self.assertEqual(retry_problem("l like to eat 김밥", "I like to eat gimbap."), "korean")
        self.assertEqual(retry_problem("Robots are good because do not need sleep.",
                                       "Robots are good because we do not need sleep."), "new_person")

    def test_subject_already_in_sentence_is_fine(self):
        # 아이가 their를 썼으면 빠진 주어 they를 채운 것은 지어낸 것이 아니다
        self.assertIsNone(retry_problem("For example, may walk their dog every day.",
                                        "For example, they may walk their dog every day."))

    def test_fixing_i_is_fine(self):
        self.assertIsNone(retry_problem("Ii like dogs becaus they are cute.", "I like dogs because they are cute."))

    def test_plain_fix_is_fine(self):
        self.assertIsNone(retry_problem("She have two cat and it are cute.", "She has two cats and they are cute."))

    def test_word_in_neither_original_nor_first_pass(self):
        # 1차 첨삭은 뜻을 잡았는데 막혔고, 재첨삭이 문맥 없이 다른 내용어를 넣어 뜻이 바뀜 (2026-12-22)
        o = "Robots makes workers in fire."
        first = "Robots make workers lose their jobs."
        self.assertEqual(retry_problem(o, "Robots set workers on fire.", first), "new_meaning")
        # 1차 첨삭에 있던 말이나 원문 낱말의 꼴 변화는 괜찮다
        self.assertIsNone(retry_problem(o, "Robots make workers lose jobs.", first))
        self.assertIsNone(retry_problem("Her baby is cute and I'm not wan to leave.",
                                        "Her babies are cute and I don't want to leave.",
                                        "Her baby is cute and I don't want to leave."))
        # first를 안 주면 예전처럼 이 검사를 하지 않는다
        self.assertIsNone(retry_problem(o, "Robots set workers on fire."))


class Salvage(unittest.TestCase):
    def same(self, original, attempt):
        self.assertEqual(salvage(original, attempt), original)

    # ---- 살리는 것 ----
    def test_spelling_kept_meaning_change_dropped(self):
        self.assertEqual(salvage("This centerd culture makes teachers do the work harder.",
                                 "This centered culture makes doing work harder for teachers."),
                         "This centered culture makes teachers do the work harder.")

    def test_verb_form_kept_invented_words_dropped(self):
        self.assertEqual(salvage("Because we give for drink milk so it have electric.",
                                 "Because we use milk for drinking, so it has electricity."),
                         "Because we give for drink milk so it has electricity.")

    def test_case_spacing_articles(self):
        self.assertEqual(salvage("hello, i like dog and theprevious cat.", "Hello, I like the dog and the previous cat."),
                         "Hello, I like the dog and the previous cat.")

    # ---- 살리지 않는 것 ----
    def test_negation_not_salvaged(self):
        self.assertEqual(salvage("Ai pets are better than real pets.", "AI pets are not better than real pets."),
                         "AI pets are better than real pets.")

    def test_typo_next_to_risky_word_salvaged(self):
        # 옆 낱말이 위험해도 없는 낱말의 철자 교정은 살린다 (2026-12-29)
        self.assertEqual(salvage("Robots do mt neede battenies.", "Robots do not need batteries."),
                         "Robots do mt need batteries.")

    def test_real_word_next_to_risky_word_not_salvaged(self):
        self.same("They are not heroes.", "They are a hero.")
        self.same("It have dangers people.", "It has no person.")

    def test_form_change_next_to_risky_word_not_salvaged(self):
        # 꼴까지 바뀌거나 붙은 말이 사라지는 것은 따로 살리지 않는다
        self.same("I see there're not robots.", "I see there no robots.")
        self.same("One lettter not is here.", "One letters is here.")

    def test_not_word_typo_salvaged(self):
        self.assertEqual(salvage("My phone shows notfications.", "My phone shows notifications."),
                         "My phone shows notifications.")
        self.same("The book is notvaluabl.", "The book is valuable.")

    def test_agree_disagree_not_salvaged(self):
        self.same("I agree with the motion.", "I disagree with the motion.")

    def test_person_swap_not_salvaged(self):
        self.same("He is my best friend.", "She is my best friend.")

    def test_letter_name_a_is_not_article(self):
        # "A country and B country"의 A는 관사가 아니다
        out = salvage("There is A country and B country.", "There are country A and country B.")
        self.assertIn("A country and B country", out)

    def test_glued_prefix_is_not_spelling(self):
        self.same("This alone, watching movies is fun.", "This alone makeswatching movies is fun.")

    # ---- 띄어쓰기 ----
    def test_removed_comma_keeps_space(self):
        self.assertEqual(salvage("We should stop violence, and help people.", "We should stop violence and help people."),
                         "We should stop violence and help people.")
        self.assertEqual(salvage("I think that,we can win.", "I think that we can win."), "I think that we can win.")

    def test_removed_comma_before_verb_fix(self):
        self.assertEqual(salvage("I think this house, believe it.", "I think this house believes it."),
                         "I think this house believes it.")

    def test_inserted_comma_after_quote(self):
        self.assertEqual(salvage("We saw the 'Mona Lisa' which was old.", "We saw the 'Mona Lisa', which was old."),
                         "We saw the 'Mona Lisa', which was old.")

    def test_no_double_comma(self):
        self.assertNotIn(",,", salvage("Second, korea is safe.", "Next,, Korea is safe."))

    def test_no_trailing_space(self):
        self.assertEqual(salvage("I like Features of my country. .", "I like features of my country."),
                         "I like features of my country.")

    # ---- 대소문자 ----
    def test_title_and_name_capitals_kept(self):
        # 모델 문장 한가운데의 대문자는 제목·이름이다 (2026-12-21)
        for o, c in [("The song is steal the night by Tom.", "The song is Steal the Night by Tom."),
                     ("It was written by western writers.", "It was written by Western writers."),
                     ("The opera house is big.", "The Opera House is big."),
                     ("My favorite song is see you again.", 'My favorite song is "See You Again."')]:
            self.assertEqual(salvage(o, c).replace('"', ""), c.replace('"', ""), o)

    def test_capital_at_new_sentence_boundary_not_kept(self):
        # 모델이 문장을 나눈 자리의 대문자는 경계가 되돌려지면 살리지 않는다
        for o, c in [("They got voting rights my opponent said no.", "They got voting rights. My opponent said no."),
                     ("I am tired for example I slept.", "I am tired\nFor example I slept."),
                     ("Today we talk about what can you do.", 'Today we talk about "What can you do."')]:
            for w in ("My", "For", "What"):
                self.assertNotIn(f" {w} ", salvage(o, c))

    def test_mid_sentence_common_word_not_uppercased(self):
        self.same("I disagree with the motion.", "I disagree with The motion.")
        self.same("And when you go home, you sleep.", "And When you go home, you sleep.")

    def test_names_uppercased(self):
        self.assertEqual(salvage("I live in korea and use ai.", "I live in Korea and use AI."),
                         "I live in Korea and use AI.")
        self.assertEqual(salvage("He won the nobel prize.", "He won the Nobel Prize."), "He won the Nobel Prize.")



class StartCase(unittest.TestCase):
    """되돌린 문장 자리에 넣는 문장의 첫 대문자 (2026-12-22 배치)"""
    def test_after_comma_or_wrapped_line(self):
        self.assertEqual(keep_start_case("Also, for example, ", "dogs run fast.", "Dogs run fast."), "dogs run fast.")
        self.assertEqual(keep_start_case("because school and friends help people become\n",
                                         "and hard times can make us strong.", "And hard times can make us strong."),
                         "and hard times can make us strong.")

    def test_sentence_start_kept(self):
        for before in ("", "It is fun. ", "It is fun.\n", "My Favorite Food\n", "I went to the zoo,\n\n", 'He said "go." ',
                       "He said: "):
            self.assertEqual(keep_start_case(before, "we saw lions.", "We saw lions."), "We saw lions.", before)

    def test_names_and_i_kept(self):
        self.assertEqual(keep_start_case("We went there, ", "korea is big.", "Korea is big."), "Korea is big.")
        self.assertEqual(keep_start_case("We went there, ", "i like it.", "I like it."), "I like it.")
        self.assertEqual(keep_start_case("We went there, ", "ai is smart.", "AI is smart."), "AI is smart.")

    def test_retry_after_comma(self):
        # 앞 문장의 "For example." -> "For example,"는 통과했고, 되돌린 다음 문장을 재첨삭이 대문자로 시작함
        from programs.essay import grade
        text = "It is fun.\nFor example. scientist work hard and they love sciense.\n"
        first = "It is fun.\nFor example, scientist work hard and they love sciense.\n"
        rev = [RevertedEdit(original="scientist work hard and they love sciense.",
                            corrected="Scientists work very hard every day.", reason="added_words")]
        reply = json.dumps({"sentences": ["Scientists work hard and they love science."]})
        with mock.patch.object(grade, "ollama_chat", mock.AsyncMock(return_value=reply)):
            out, _, log = asyncio.run(grade.retry_reverted(text, first, rev, "m"))
        self.assertIn("For example, scientists work hard and they love science.", out)


class FindSentence(unittest.TestCase):
    """쉼표를 붙여 쓴 문장도 첨삭본에서 찾는다 (2026-12-30 배치: 못 찾아서 재첨삭·되살리기를 못 받음)"""
    TEXT = "Cats nap.\nIn conclution,I like dogs because they allways play ,run.\n"
    SPACED = "Cats nap.\nIn conclution, I like dogs because they allways play, run.\n"
    REV = [RevertedEdit(original="In conclution,I like dogs because they allways play ,run.",
                        corrected="In conclusion, I do not like dogs because they always play, run.", reason="negation")]

    def test_comma_spacing(self):
        for o in ("In fact,I like it.", "In fact , I like it.", "In fact, I\n like it."):
            for t in ("Yes. In fact, I like it. No.", "Yes. In fact,I like it. No."):
                self.assertTrue(find_sentence(o, t), (o, t))
        self.assertIsNone(find_sentence("In fact,I like it.", "In fact I like it."))
        self.assertIsNone(find_sentence("I like it.", "Ilike it."))
        self.assertIsNone(find_sentence("  ", "I like it."))

    def _retry(self, answer):
        from programs.essay import grade
        reply = json.dumps({"sentences": [answer]})
        with mock.patch.object(grade, "ollama_chat", mock.AsyncMock(return_value=reply)):
            return asyncio.run(grade.retry_reverted(self.TEXT, self.SPACED, self.REV, "m"))

    def test_retry_kept(self):
        out, rev, log = self._retry("In conclusion, I like dogs because they always play, run.")
        self.assertIn("In conclusion, I like dogs because they always play, run.", out)
        self.assertEqual((rev, log[0]["kept"]), ([], True))

    def test_retry_reverted_again(self):
        # 재첨삭도 뜻을 뒤집으면 다시 막히고, 기록도 "버림"이어야 한다. 그 뒤 되살리기가 오타만 고친다
        out, rev, log = self._retry("In conclusion, I do not like dogs because they always play, run.")
        self.assertNotIn("not", out)
        self.assertFalse(log[0]["kept"])
        fixed, _ = salvage_reverted(out, self.REV, rev, log)
        self.assertIn("In conclusion, I like dogs because they always play, run.", fixed)


if __name__ == "__main__":
    unittest.main()
