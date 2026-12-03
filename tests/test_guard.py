"""안전장치(programs/essay/guard.py) 회귀 테스트.

실행 (저장소 루트에서): .venv/bin/python -m unittest discover tests
예문은 실제 학생 글이 아니라 배치에서 나온 실수를 재현하도록 만든 문장이다.
- Revert: 모델 첨삭을 되돌려야 하는 경우 (뜻이 바뀌거나 내용을 지어냄)
- Pass: 맞는 교정이라 그대로 둬야 하는 경우 (예전에 규칙이 잘못 걸렸던 것들)
규칙을 고칠 때 두 쪽을 모두 돌려서, 새로 막은 문제와 전에 통과하던 교정이 함께 지켜지는지 본다.
"""
import unittest

from programs.essay.guard import guard


class Revert(unittest.TestCase):
    def check(self, original, corrected, reason):
        out, reverted = guard(original, corrected)
        reasons = {r for e in reverted for r in e.reason.split(", ")}
        self.assertIn(reason, reasons, f"안 걸림: {corrected!r} -> {out!r}")
        return out

    # ---- 입장·뜻 뒤집기 ----
    def test_agree_to_disagree(self):
        self.check("I agree that homework helps students.", "I disagree that homework helps students.", "negation")

    def test_harm_good_order_swapped(self):
        self.check("It does more harm than good to science.", "It does more good than harm to science.", "negation")

    def test_than_removed_instead_of_adding_harm(self):
        # "more than good"은 harm을 넣어야 하는데 than을 지우면 주제가 반대가 된다 (2026-12-02)
        out = self.check("Our topic is that a prize culture does more than good to science.",
                         "Our topic is that a prize culture does more good to science.", "negation")
        self.assertIn("more than good", out)

    def test_against_dropped(self):
        # 반대 입장 against를 지우면 입장이 뒤집힌다
        self.check("I am against homework for children.", "I am for homework for children.", "negation")
        self.check("I against that the prize is bad.", "I agree that the prize is bad.", "negation")

    def test_real_word_changed_to_not(self):
        # 진짜 단어를 not으로 바꾸면 부정어 오타 고치기가 아니다
        self.check("It is now fair to them.", "It is not fair to them.", "negation")

    def test_except_replaced(self):
        # "except the helpers" -> "to the helpers": 제외가 포함으로 바뀜 (2026-12-02)
        self.check("Giving a medal except the helpers ignores their effort.",
                   "Giving a medal to the helpers ignores their effort.", "negation")

    def test_except_swapped_for_not(self):
        # 제외하는 말을 부정어로 바꿔도 뜻이 달라진다 (부정어 개수만 보면 1 -> 1로 통과했다)
        self.check("Giving a medal except the helpers ignores their effort.",
                   "Giving a medal to people who did not help ignores their effort.", "negation")

    # ---- 지어낸 내용 ----
    def test_evaluative_word_added_to_fragment(self):
        # 끊긴 문장에 판단을 붙여 입장을 지어냄 (아이는 해롭다는 쪽이었다, 2026-12-02)
        out = self.check("I think that a prize-centered science culture.",
                         "I think that a prize-centered science culture is important.", "added_words")
        self.assertNotIn("important", out)

    def test_important_added_to_opinion_sentence(self):
        # 의견 문장은 디베이트 틀이 아니라서 계속 막는다
        self.check("I believe that stable leadership.", "I believe that stable leadership is important.", "added_words")

    def test_other_judgment_added_to_debate_frame(self):
        # 디베이트 틀이어도 important 말고 다른 판단(wrong, necessary)은 막는다
        self.check("Our second argument is that people in danger for money.",
                   "Our second argument is that putting people in danger for money is wrong.", "added_words")
        self.check("The government side said banning phones in class.",
                   "The government side said banning phones in class is necessary.", "added_words")

    def test_debate_term_poi(self):
        # POI(Point of Information)는 디베이트 용어라 바꾸거나 지우면 안 된다
        self.check("I have searching POI, write reasonable argument.",
                   "I have searched for points, written reasonable arguments.", "name")
        self.check("POI: The action is always against the laws.", "Point: The action is always against the law.", "name")

    def test_significant_added(self):
        self.check("It is good because its benefit such as new medicine.",
                   "It is good because its benefits, such as new medicine, are significant.", "added_words")

    def test_phrase_repeated(self):
        # 문장 앞의 구절을 끝에 다시 넣어 같은 말이 두 번 (2026-12-02)
        out = self.check("To keep science growing, we should not chase the prize.",
                         "To keep science growing, we should not chase the prize to keep science growing.",
                         "added_words")
        self.assertEqual(out.count("keep science growing"), 1)
        # 기능어를 끼워 넣어도 같은 구절 ("to remain in scientific development")
        self.check("To keep science growing, we should not chase the prize.",
                   "To keep science growing, we should not chase the prize to keep the science growing.", "added_words")

    def test_new_clause_added(self):
        self.check("Students do not understand the homework.",
                   "Students do not understand the homework if they are tired.", "added_words")


class Pass(unittest.TestCase):
    def check(self, original, corrected):
        out, reverted = guard(original, corrected)
        self.assertEqual(out, corrected, f"되돌려짐: {[(e.reason, e.original) for e in reverted]}")

    # ---- 비교·부정 ----
    def test_duplicate_than_removed(self):
        self.check("It does more than harm than good to science.", "It does more harm than good to science.")

    def test_than_with_article(self):
        self.check("I think the loss will be bigger than benefit.",
                   "I think the loss will be bigger than the benefits.")

    def test_than_typo_for_then(self):
        self.check("And than the problem is that only a few people win.",
                   "And then the problem is that only a few people win.")

    def test_except_to_excluding(self):
        self.check("It was given to three people except the other researchers.",
                   "It was given to three people, excluding the other researchers.")

    def test_except_spelling(self):
        self.check("Friends talk together exapt you.", "Friends talk together except you.")

    def test_isnt_to_is_not(self):
        self.check("The prize isn't harm to us.", "The prize is not harmful to us.")

    def test_against_to_disagree(self):
        # "I against" -> "I disagree"는 같은 입장 (2026-12-03 배치: 되돌렸더니 재첨삭이 입장을 뒤집었다)
        self.check("I against that the prize is bad.", "I disagree that the prize is bad.")
        self.check("I'm strongly against this rule.", "I strongly disagree with this rule.")
        self.check("I disagree this motion.", "I am against this motion.")

    def test_against_as_preposition(self):
        # 앞이 I/we가 아닌 against는 입장 단어가 아니다
        self.check("We must protect animals from hunters.", "We must protect animals against hunters.")
        self.check("Cheating is again the rules.", "Cheating is against the rules.")

    def test_negation_typo_fixed(self):
        # 부정어 오타 고치기 (전에는 부정어가 늘었다고 되돌렸다)
        self.check("It is mot fair to them.", "It is not fair to them.")

    def test_other_typo_not_negation(self):
        # 부정어와 상관없는 오타 고치기를 부정어 변화로 보면 안 된다
        self.check("Noe allow me to explain the key words.", "Now, allow me to explain the key words.")
        self.check("These passes are only fot the rich.", "These passes are only for the rich.")

    def test_missing_verb_kept_negative(self):
        self.check("I think this culture doesn't harm than good to science.",
                   "I think this culture does not do more harm than good to science.")

    # ---- 활용·숫자 교정은 새 단어가 아니다 ----
    def test_inflection_and_numbers(self):
        self.check("Then, we can not worried about that.", "Then, we cannot worry about that.")
        self.check("There are only 5 parts of awards.", "There are only five parts of awards.")
        self.check("Its belly is whires.", "Their bellies are white.")

    # ---- 평가하는 말의 철자·꼴 ----
    def test_evaluative_respelled(self):
        self.check("The prize is benefical for people.", "The prize is beneficial for people.")
        self.check("The culture is bd for the future.", "The culture is bad for the future.")
        self.check("A clean earth is nessessery for people.", "A clean earth is necessary for people.")
        self.check("Their health will become worth and worth.", "Their health will become worse and worse.")
        self.check("So the relation will be more bad.", "So the relation will be worse.")

    # ---- 중복 규칙에 걸리면 안 되는 교정 ----
    def test_plural_fix_repeats_phrase(self):
        self.check("Without it we cannot meet more patient, but with it we can meet more patients.",
                   "Without it we cannot meet more patients, but with it we can meet more patients.")

    def test_split_joined_word(self):
        self.check("First, the prize centered culture is good. Second, the prizecentered culture helps.",
                   "First, the prize-centered culture is good. Second, the prize-centered culture helps.")

    def test_grammar_repeats_noun(self):
        self.check("It helps them tell the person who is kind and who is bad.",
                   "It helps them tell the person who is kind and the person who is bad.")

    # ---- 대문자: 제목·고유명사를 맞게 고친 것 (2026-12-02 대문자 규칙을 넣었다가 이런 교정까지 걸려서 뺐다) ----
    def test_prize_category(self):
        self.check("I learned about the 2026 Nobel Prize physiology and medicine.",
                   "I learned about the 2026 Nobel Prize in Physiology or Medicine.")

    def test_title_capitalized(self):
        self.check("Ladies and gentlemen, team opposition strongly believes this.",
                   "Ladies and gentlemen, Team Opposition strongly believes this.")
        self.check("I learned about the nobel peace prize and the nobel comittee.",
                   "I learned about the Nobel Peace Prize and the Nobel Committee.")
        self.check("For example, AI like ChatGpt can draw pictures.", "For example, AI like ChatGPT can draw pictures.")

    def test_kid_wrote_title_in_caps(self):
        self.check("My favorite book is the BABYSITTERS CLUB.", "My favorite book is The Baby-Sitters Club.")

    def test_debate_frame_important(self):
        # 디베이트 틀 문장에 "is/are important"만 붙인 것은 허용 (2026-12-02 사용자 결정)
        self.check("Our first argument is that hands-on learning.", "Our first argument is that hands-on learning is important.")
        self.check("The proposition side said that protection form data leaks.",
                   "The proposition side said that protection from data leaks is important.")
        self.check("We have told you that human rights and equality.",
                   "We have told you that human rights and equality are important.")

    def test_debate_term_poi_kept(self):
        self.check("Because they do many POI than opposition team.", "Because they make more POIs than the opposition team.")
        self.check("poi is a food from Hawaii.", "Poi is a food from Hawaii.")

    def test_believe_in(self):
        # "believe that X." -> "believe in X."는 대부분 맞는 교정이라 막지 않는다
        self.check("I believe that freedom of choice.", "I believe in freedom of choice.")


if __name__ == "__main__":
    unittest.main()
