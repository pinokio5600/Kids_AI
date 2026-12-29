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

    def test_important_added_to_reason_sentence(self):
        # 에세이 "reason is that X." 틀은 디베이트 틀이 아니라 막는다 (2026-12-07): 반대하는 대상이 "중요하다"가 됐다
        self.check("The next important reason is that smartphone.",
                   "The next important reason is that smartphones are important.", "added_words")
        # 문장에 이미 있는 평가 단어로 서술어를 새로 만들어도 막는다
        self.check("It was a very important bag, so it was ruined.", "It was a very important bag, so it was important.",
                   "added_words")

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


    def test_danger_flips(self):
        self.check("It brings more danger than good to children.", "It brings more good than danger to children.", "negation")
        self.check("Phones protect kids from danger.", "Phones are dangerous for kids.", "negation")  # 지키는 말이 사라짐
        self.check("Phones are dangerous for kids.", "Phones protect kids from danger.", "negation")
        self.check("AI is dangerous.", "AI is not a danger.", "negation")
        self.check("Phones bring danger to kids.", "Phones are harmful and bring danger to kids.", "added_words")
        self.check("This saved my friend from danger, but I got a worse score.",
                   "This saved my friend from danger, but I got a low score.", "negation")  # worse 삭제를 danger가 가리지 않게

    def test_negation_moved_to_other_word(self):
        # 부정어 개수는 같은데 다른 말로 옮김 (2026-12-09 배치: 재첨삭이 개수만 맞춰 엉뚱한 자리에 not을 넣었다)
        self.check("It matters because no one who birth no have ability.",
                   "It matters because no one who is not born has the ability.", "negation")
        # 다른 절·다른 서술어로 옮김 (예전에는 개수가 같아서 통과했다)
        self.check("Kids are not dangerous but phones are.", "Kids are dangerous but phones are not.", "negation")
        self.check("Phones are not good for kids but books are good.",
                   "Phones are good for kids but books are not good.", "negation")
        self.check("AI is not smart and people are smart.", "AI is smart and people are not smart.", "negation")
        self.check("Dogs do not need charging like robots do.", "Dogs need charging like robots do not.", "negation")
        self.check("Real pets need no food but AI pets need food.", "Real pets need food but AI pets need no food.",
                   "negation")
        self.check("Homework is not helpful for students who play games.",
                   "Homework is helpful for students who do not play games.", "negation")


    def test_compared_words_swapped(self):
        # 비교하는 두 말을 맞바꿈 (2026-12-09 배치: "born rather than made" -> "made rather than born")
        self.check("Therefore, heroes are born rather than made.", "Therefore, heroes are made rather than born.",
                   "negation")
        self.check("A world with robots would be a utopia rather than a dystopia.",
                   "A world with robots would be a dystopia rather than a utopia.", "negation")
        self.check("I like cats more than dogs.", "I like dogs more than cats.", "negation")
        self.check("We should choose art instead of money.", "We should choose money instead of art.", "negation")
        self.check("We should prioritize elite sports over community sports.",
                   "We should prioritize community sports over elite sports.", "negation")
        self.check("Paper books are better than e-books for our eyes.",
                   "E-books are better than paper books for our eyes.", "negation")

    def test_glued_i_still_guarded(self):
        # I를 붙여 쓴 부정어도 부정어로 센다: 떼면서 뒤집거나 지우면 막는다 (2026-12-09)
        self.check("In conclusion Idisagree.", "In conclusion, I agree.", "negation")
        self.check("In conclusion Iagree.", "In conclusion, I disagree.", "negation")
        self.check("Idont agree with it.", "I agree with it.", "negation")
        # Ii만 I로 본다: Il·II(로마 숫자)는 이름 보호 그대로
        self.check("My friend Il went home.", "My friend I went home.", "name")
        self.check("This happened in World War II and it was sad.", "This happened in World War I and it was sad.",
                   "name")

    # ---- 아이 철자의 disagree, 부정 축약형 (2026-12-10 배치) ----
    def test_misspelled_disagree_flipped(self):
        # 철자 틀린 disagree도 입장 단어로 센다: agree로 바꾸면 뒤집기 (예전에는 통과)
        self.check("I adisgree with the motion.", "I agree with the motion.", "negation")
        self.check("In conclusion, l dis agree with the motion.", "In conclusion, I agree with the motion.", "negation")
        self.check("I desagree with this idea.", "I agree with this idea.", "negation")

    def test_typed_contraction_dropped(self):
        # don;t, can"t도 부정어: 지우면 뒤집기
        self.check("He don;t like the rules.", "He likes the rules.", "negation")
        self.check('Robots can"t feel love.', "Robots can feel love.", "negation")
        self.check("He does't like the rules.", "He likes the rules.", "negation")  # 잘못 쓴 축약형도 지우면 뒤집기

    def test_ii_flip_still_caught(self):
        # II -> I는 통과해도 agree -> disagree는 걸린다
        self.check("In conclusion, II agree with the motion.", "In conclusion, I disagree with the motion.", "negation")

    def test_roman_numeral_ii_kept(self):
        for o, c in [("World War II has changed many things.", "World War I has changed many things."),
                     ("Queen Elizabeth II said hello.", "Queen Elizabeth I said hello."),
                     ("After world war II has ended, people were sad.", "After world war I has ended, people were sad.")]:
            self.check(o, c, "name")

    # ---- 지어낸 고유명사 (2026-12-11 배치) ----
    def test_lowercase_name_line_changed(self):
        # 소문자로 쓴 이름 줄: km이 흔한 단어(킬로미터)라 대문자 이름 규칙이 못 잡았다
        out = self.check("leo AT km hoon\nI think the prize is good.", "Leo at K-Hoon\nI think the prize is good.", "name")
        self.assertIn("km", out)

    def test_invented_proper_noun(self):
        self.check("Try to visit korea and England.", "Try to visit Mexico and England.", "name")
        self.check("A group called Sea chefs stopped the ships.", "A group called Sea Sheeks stopped the ships.", "name")
        self.check("I went with my friend to the park.", "I went with my friend Minsu to the park.", "name")

    def test_invented_name_next_to_glued_class(self):
        # 숫자와 붙은 말의 글자 부분 비교(2026-12-14)가 다른 이름을 통과시키면 안 된다
        self.check("I live in seoul2 and like Busan.", "I live in Seoul 2 and like Tokyo.", "name")

    def test_reverted_sentence_keeps_case_fixes(self):
        # 되돌린 문장에서도 대소문자 교정은 남는다 (Ai -> AI, Dangerous -> dangerous). 원문 글자로 돌리는 규칙은
        # 맞는 교정을 많이 잃어서 넣지 않았다
        out = self.check("Ai pets are better than real pets.", "AI pets are not better than real pets.", "negation")
        self.assertEqual(out, "AI pets are better than real pets.")
        out = self.check("Second, Dangerous jobs are good.", "Second, dangerous jobs are not good.", "negation")
        self.assertEqual(out, "Second, dangerous jobs are good.")

    # ---- 결론의 주장 바꾸기, 줄을 꺾어 쓴 문장 (2026-12-10 배치) ----
    def test_conclusion_motion_word_replaced(self):
        # 반대한다면서 결론에 주제를 그대로 쓴 글: 모델이 결론 낱말을 바꿔 맞추면 안 된다 (입장 검사가 알려 준다)
        o = "I disagree with the motion, heroes are born.\nThe reason is that heroes learn.\ntherefor, heroes are born."
        out = self.check(o, "I disagree with the motion that heroes are born.\nThe reason is that heroes learn.\n"
                            "Therefore, heroes are made.", "negation")
        self.assertIn("heroes are born.", out.split("\n")[-1])

    def test_glued_aux_not_dropped(self):
        self.check("We shouldnot ban robots.", "We should ban robots.", "negation")
        self.check("People willnot stop.", "People will stop.", "negation")

    def test_glued_not_typo_dropped(self):
        self.check("It is notvaluabl.", "It is valuable.", "negation")

    def test_glued_contraction_dropped(self):
        # 뒷말에 붙여 쓴 부정 축약형도 지우면 걸린다 (2026-12-29)
        for o, c in [("Robots doesn'thave feelings.", "Robots have feelings."),
                     ("Toy cats aren'alive.", "Toy cats are alive."),
                     ("They don’tlike robots.", "They like robots."),
                     ("They don'have robots.", "They have robots."),
                     ("We shouldntallow robots.", "We should allow robots.")]:
            self.check(o, c, "negation")

    def test_glued_contraction_lookalike(self):
        # 부정어가 아닌 말을 부정어로 바꾸면 그대로 걸린다
        self.check("Kids canbuy candy.", "Kids can't buy candy.", "negation")
        self.check("Robots can help kids.", "Robots can'thelp kids.", "negation")

    def test_split_or_glued_negation_dropped(self):
        # 띄어 쓰거나 붙여 쓰거나 잘못 친 부정어도 지우면 걸린다 (2026-12-22)
        self.check("They will do nothing with out robots.", "They will do nothing with robots.", "negation")
        self.check("Wihtout money, the club stops.", "With money, the club stops.", "negation")
        self.check("They feel that the medal is notvaluabl.", "They feel that the medal is valuable.", "negation")
        self.check("Players in the not competive league will be sad.",
                   "Players in a competitive league will be sad.", "negation")
        self.check("Players in a competive league will be sad.",
                   "Players in a non-competitive league will be sad.", "negation")
        # 띄어 쓴 게 맞는 not을 붙여 다른 낱말로 만들면 뜻이 바뀐다 (2026-12-23)
        self.check("It is not worthy of praise.", "It is noteworthy praise.", "negation")
        self.check("They are not in line with the rule.", "They are notion line with the rule.", "negation")
        self.check("I disagre with the motion, pets are good.", "I agree with the motion, pets are good.", "negation")

    def test_name_still_kept(self):
        # 하이픈·나라 이름 예외가 다른 이름 바꾸기까지 통과시키지 않는다
        self.check("We met Minji at the park.", "We met Min-Su at the park.", "name")
        self.check("We met Tom at the park yesterday.", "We met Tomorrow at the park yesterday.", "name")
        self.check("She came when French was in danger.", "She came when Germany was in danger.", "name")

    def test_number_changed(self):
        # 수가 사라지거나 바뀌면 문장째 되돌린다 (2026-12-22 배치 "three Nobel Prizes" -> "a Nobel Prize")
        self.check("The singer won three big awards in her life.", "The singer won a big award in her life.", "number")
        self.check("It costs less tan 50,000 won at home.", "It costs less than 5,000 won at home.", "number")
        self.check("The tower was built in 1912 by workers.", "The tower was built in 1921 by workers.", "number")
        self.check("With that, I have given three arguments.", "With that, I have given my arguments.", "number")
        self.check("We went there on May 5.", "We went there on May 6.", "number")

    def test_sentence_labels_dropped(self):
        # 문장마다 매긴 번호는 떼도 된다 (2026-12-29 점검). 줄마다, 한 줄에 이어서, 괄호 번호 모두
        for o in ("1These days,AI is common\n2 However,some kids us AI to cheat\n3 I think it is bad\n4 First students cannot learn",
                  "1 These days,AI is common 2 However,some kids us AI to cheat 3 I think it is bad 4 First students cannot learn",
                  "1) These days,AI is common\n2) However,some kids us AI to cheat\n3) I think it is bad\n4) First students cannot learn"):
            c = "These days, AI is common.\nHowever, some kids use AI to cheat.\nI think it is bad.\nFirst, students cannot learn."
            self.assertEqual(guard(o, c)[1], [], o)

    def test_sentence_labels_keep_content_numbers(self):
        o = "1 These days, AI is common\n2 However, I have 2 dogs and 7 cats\n3 I think it is bad\n4 First, kids play"
        # 번호를 떼도 내용의 수를 잃으면 막는다
        c = "These days, AI is common.\nHowever, I have 2 dogs and cats.\nI think it is bad.\nFirst, kids play."
        self.assertEqual([e.reason for e in guard(o, c)[1]], ["number"])
        # 번호는 남기고 내용의 같은 수를 지워도 막는다
        c = o.replace("have 2 dogs", "have dogs")
        self.assertEqual([e.reason for e in guard(o, c)[1]], ["number"])
        # 이어지는 번호가 아니면 지금처럼 막는다
        self.check("I saw 2 Koreans and 5 Americans there.", "I saw Koreans and Americans there.", "number")
        self.check("I ate 2 Apples 3 Bananas 4 Oranges today.", "I ate Apples, Bananas and Oranges today.", "number")

    def test_swap_with_then(self):
        # than을 then으로 쓴 비교도 맞바꾸면 걸린다
        self.check("So AI pets are better then real pets.", "So real pets are better than AI pets.", "negation")

    def test_swap_across_wrapped_line(self):
        # 줄 끝에 마침표 없이 다음 줄이 소문자로 이어진 한 문장: 두 줄 모두 되돌리고 한 문장으로 넘긴다
        o = 'I disagree with the motion,"AI pets are better than real pets."\nIt is fun. therefore,AI pets are\n an better then real pets.'
        c = 'I disagree with the motion, "AI pets are better than real pets."\nIt is fun. Therefore, real pets are\nbetter than AI pets.'
        out, reverted = guard(o, c)
        self.assertIn("AI pets are\n", out)
        self.assertIn("then real pets.", out)
        self.assertEqual([e.original for e in reverted], ["therefore,AI pets are\n an better then real pets."])


class QuoteAndSpacing(unittest.TestCase):
    """되돌린 뒤 글 모양 (2026-12-07 배치)"""

    def test_quote_pair_kept(self):
        # 여는 따옴표는 "that"과 함께 바뀌어 통과하고 닫는 따옴표 삭제만 되돌려 짝 없는 따옴표가 남았다
        out, reverted = guard('I agree with the motion,"kids should not have phone."\n\nThe first reason is time.',
                              'I agree with the motion that kids should not have phones.\n\nThe first reason is time.')
        self.assertEqual(out, 'I agree with the motion,"kids should not have phones."\n\nThe first reason is time.')
        self.assertTrue(all(e.reason == "quote" for e in reverted))

    def test_closing_quote_stays_on_its_line(self):
        # 줄 끝에서 지운 닫는 따옴표를 되돌리면 빈 줄 뒤가 아니라 원래 자리로
        out, _ = guard('She said "yes."\n\nThen we left.', 'She said "yes.\n\nThen we left.')
        self.assertEqual(out, 'She said "yes."\n\nThen we left.')

    def test_quote_pair_reorder_not_duplicated(self):
        # 어순 바꾸기가 두 덩어리로 나뉜 문장은 문장째 되돌린다: 하나만 되돌리면 아이 단어(met)가 빠졌다
        o = 'My topic is "AI". You can think ‘It was same then we met first the computer’. It is fun.'
        out, _ = guard(o, "My topic is AI. You can think, 'It was the same then we first met computers. It is fun.")
        self.assertIn("then we met first the computer’", out)
        self.assertEqual(out.count("‘") + out.count("’"), 2)

    def test_apostrophe_in_word_not_quote(self):
        # 2025‘s -> 2025's는 아포스트로피 교정이라 따옴표 짝 때문에 되돌리지 않는다
        out, _ = guard('2025‘s Person of the Year is "AI". It is new.', "2025's Person of the Year is AI. It is new.")
        self.assertTrue(out.startswith("2025's"), out)
        self.assertEqual(out.count('"'), 2, out)
        # 아이가 아포스트로피를 큰따옴표로 친 것 (2026-12-05 배치)
        out, _ = guard('That is the person"s will to find something new.', "That is the person's will to find something new.")
        self.assertEqual(out, "That is the person's will to find something new.")

    def test_backtick_inside_word_not_quote(self):
        # 단어 안에 잘못 친 ` (12-17 배치): 지워도 따옴표로 되돌리지 않는다. 따로 쓴 `hello`는 따옴표
        out, _ = guard("a Nobel prize-`centered culture.", "a Nobel Prize-centered culture.")
        self.assertEqual(out, "a Nobel Prize-centered culture.")
        out, _ = guard("He said `hello` to me.", "He said hello to me.")
        self.assertEqual(out, "He said `hello` to me.")
        # 마침표에 붙인 여는 따옴표 `` 는 따옴표 (아이 원문)
        out, _ = guard('I affirm the motion.``South Korea should not."', 'I affirm the motion. "South Korea should not."')
        self.assertIn("``", out)

    def test_know_typo_not_negation(self):
        # "i dont no" -> "I don't know" (12-17 배치)는 부정어가 줄어든 게 아니다
        out, _ = guard("it sounds is i dont no.", "It sounds like I don't know.")
        self.assertEqual(out, "It sounds like I don't know.")
        # 주어·부정어 뒤가 아닌 no는 그대로 부정어 ("have no friends" -> "know friends")
        for o, c in (("I have no friends.", "I know friends."), ("There is no way.", "There is know way."),
                     ("i dont no the answer.", "I know the answer.")):
            out, _ = guard(o, c)
            self.assertNotEqual(out, c)

    def test_glued_quote_still_counted(self):
        # 붙여 쓴 따옴표(is"There)는 아포스트로피가 아니라 따옴표다
        o = 'I give one argument which is"There are many cases". To elaborate, it is hard.'
        out, _ = guard(o, "I give one argument, which is that there are many cases. To elaborate, it is hard.")
        self.assertEqual(out.count('"'), 2, out)

    def test_closing_quote_moved_before_newline(self):
        # 닫는 따옴표를 줄바꿈 앞에 넣은 것("Hunters.”\nFirst")은 앞줄 따옴표로 센다: 짝이 맞으면 살린다
        o = "I will talk about Demon Hunters.\nFirrst, I like Demon Hunters a lot."
        out, _ = guard(o, "I will talk about “Demon Hunters.”\nFirst, I like “Demon Hunters” a lot.")
        self.assertEqual(out.count("\n"), 1, out)  # 되돌릴 때 줄바꿈이 공백으로 바뀌지 않게
        for line in out.split("\n"):
            self.assertEqual((line.count("“") + line.count("”")) % 2, 0, out)

    def test_glued_closing_quote_stays_glued(self):
        o = "I like 'Entanglement' logic and'Superposition' logic. It is fun."
        out, _ = guard(o, "I like 'Entanglement' logic and 'Superposition' logic. It is fun.")
        self.assertNotIn("Superposition '", out)

    def test_glued_opening_quote_stays_glued(self):
        out, _ = guard('I give one argument which is"There are many cases". To elaborate, it is hard.',
                       "I give one argument, which is that there are many cases. To elaborate, it is hard.")
        self.assertNotIn('" there', out.lower())

    def test_apostrophe_fixes_kept(self):
        # 아이가 친 아포스트로피·따옴표 실수를 고친 것은 살린다 (따옴표만 되돌린 줄이 아니면 짝을 보지 않는다)
        for o, c in [("I believe P.E. affects children 's growth.", "I believe P.E. affects children's growth."),
                     ("It means we cant' achieve equality.", "It means we can't achieve equality.")]:
            out, _ = guard(o, c)
            self.assertEqual(out, c)

    def test_quote_pair_both_removed_reverted(self):
        out, _ = guard('I like the word "hope" a lot.', 'I like the word hope a lot.')
        self.assertEqual(out, 'I like the word "hope" a lot.')


class QuoteMove(unittest.TestCase):
    def test_quote_move_reverted_together(self):
        # 다음 문장이 되돌려져도 따옴표가 빠지거나 겹치지 않는다 (옮긴 따옴표 두 조각은 함께)
        out, _ = guard("Third prize is 'song of the year'. It is not given to a singer.",
                       "Third prize is 'song of the year.' It is given to a singer.")
        self.assertEqual(out.count("'"), 2)
        self.assertIn("'song of the year'.", out)

    def test_quote_type_change_still_reverted(self):
        out, reverted = guard('He said "go". Then he left.', "He said 'go.' Then he left.")
        self.assertEqual(out, 'He said "go". Then he left.')


class Pass(unittest.TestCase):
    def check(self, original, corrected):
        out, reverted = guard(original, corrected)
        self.assertEqual(out, corrected, f"되돌려짐: {[(e.reason, e.original) for e in reverted]}")

    # ---- 잘못 쓴 부정 축약형 고치기 (2026-12-16 Gemma 다시 돌리기에서 되돌려졌다) ----
    def test_misspelled_negation_fixed(self):
        for o, c in [("They wish the govenment does't do wrong things.", "They wish the government doesn't do wrong things."),
                     ("Robot pets do nt have many emotions.", "Robot pets do not have many emotions."),
                     ("Many students didnot participate.", "Many students did not participate."),
                     ("It is so powerful that we cant't relax.", "It is so powerful that we can't relax."),
                     ("So, we should't just talk to them.", "So, we shouldn't just talk to them.")]:
            self.check(o, c)

    def test_truncated_negation_fixed(self):
        # 't가 잘리거나 s로 친 부정 축약형 (2026-12-16 개발셋)
        self.check("But I was tired because My team didn' t want to play.", "But I was tired because my team didn't want to play.")
        self.check("so i couldn's understand them.", "so I couldn't understand them.")

    def test_punct_moved_into_quote(self):
        # 쉼표·마침표를 닫는 따옴표 안으로 (미국식). 같은 문장의 다른 교정까지 되돌려졌다 (2026-12-16 개발셋 따옴표 36건)
        self.check('I affirm that the motion, "virtual treatment should be used", should not be passed.',
                   'I affirm that the motion, "Virtual treatment should be used," should not be passed.')
        self.check('One of them is "La Tomatina". It is fun.', 'One of them is "La Tomatina." It is fun.')

    def test_it_typo_is_not_negation(self):
        # "I't"는 It 오타: 부정어로 세면 모델이 지운 것을 되돌린다
        self.check("In general, the trip was I't was hard but fun.", "In general, the trip was hard but fun.")

    # ---- 고유명사 대소문자·철자·띄어쓰기 (지어낸 이름 검사가 막으면 안 되는 것, 2026-12-11) ----
    def test_proper_noun_fixes_pass(self):
        for o, c in [("my name is minyoung and I am in Navy2T.", "My name is Minyoung and I am in Navy 2T."),
                     # 숫자와 붙여 쓴 반 이름 오타 (2026-12-14 배치)
                     ("Hello,my name is mina and l am in Nay2m.", "Hello, my name is Mina and I am in Navy 2M."),
                     ("and Iam in nevy3M Today i will talk.", "And I am in Navy 3M. Today I will talk."),
                     ("For example super man is born.", "For example, Superman is born."),
                     ("I like kpop and spiderman.", "I like K-pop and Spider-Man."),
                     ("They stop villans at chrismas.", "They stop villains at Christmas."),
                     ("We can make TV and use the ai.", "We can make TVs and use AIs."),
                     ("I found it on koreahealthpages.", "I found it on Korea Health Pages."),
                     ("I went there on 12.27 with mom.", "I went there on December 27 with mom."),
                     ("I live in korea now.", "I live in South Korea now."),
                     ("it is good. but it is bad.", "It is good. However, it is bad.")]:
            self.check(o, c)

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

    def test_comparison_fixed_not_swapped(self):
        # 비교 문장의 철자·문법만 고친 것은 맞바꾸기가 아니다
        self.check("Heroes are born rather then made.", "Heroes are born rather than made.")
        self.check("AI pets is more cheaper than real pets.", "AI pets are cheaper than real pets.")
        self.check("I prefer paper book rather than e-book.", "I prefer paper books rather than e-books.")
        self.check("Over the years scientists win prizes.", "Over the years, scientists won prizes.")
        # 한 문장에 비교가 둘: 원래 방향이 다른 비교로 남아 있다
        self.check("AI can perform better humans but a human is better than AI.",
                   "AI can perform better than humans but a human is better than AI.")

    def test_i_typo_fixed(self):
        # I를 잘못 친 Ii, I를 붙여 쓴 부정어를 떼어 쓴 교정은 통과 (2026-12-09 배치)
        self.check("In conclusion, Ii disagree with the motion.", "In conclusion, I disagree with the motion.")
        self.check("When I become an adult, Ii want to earn money.", "When I become an adult, I want to earn money.")
        self.check("Ln conclusion Idisagree", "In conclusion, I disagree.")
        self.check("So Idisapree with it.", "So I disagree with it.")
        self.check("Idont agree with it.", "I don't agree with it.")

    def test_negation_moved_to_right_place(self):
        # 아이가 엉뚱한 자리에 쓴 부정어를 제자리로 옮긴 교정은 통과 (2026-12-09 부정어 자리 규칙)
        self.check("I no have money.", "I don't have money.")
        self.check("I no can go there.", "I cannot go there.")
        self.check("There no is water.", "There is no water.")
        self.check("Students not should use phones in class.", "Students should not use phones in class.")
        self.check("Also, why president Trump doesn't stop this war?", "Also, why doesn't President Trump stop this war?")
        self.check("First, the water is not still safe.", "First, the water is still not safe.")
        self.check("Like women can't be a pope now.", "Like women cannot become pope now.")
        self.check("We prove why shouldn't the immigrants have the right to vote.",
                   "We prove why immigrants shouldn't have the right to vote.")
        self.check("We believe that should not Korea and Japan should normalize their relationship.",
                   "We believe that Korea and Japan should not normalize their relationship.")
        self.check("Many student have no time to play.", "Many students don't have time to play.")
        # 문장 끝 생략: 꾸미던 have가 빠졌다
        self.check("The G20 has countries that do not have the G7.", "The G20 has countries that the G7 does not.")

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

    def test_debate_term_poi_kept(self):
        self.check("Because they do many POI than opposition team.", "Because they make more POIs than the opposition team.")
        self.check("poi is a food from Hawaii.", "Poi is a food from Hawaii.")

    def test_existing_judgment_word_respelled_or_moved(self):
        # 문장에 이미 있는 평가 단어: 철자 고치기·자리 옮기기는 늘어난 게 아니라 통과 (2026-12-07)
        self.check("Having a dream is important, but making it happen is more imporyant.",
                   "Having a dream is important, but making it happen is more important.")
        self.check("Today I will talk about AI pets VS real pets: which one is better?",
                   "Today, I will talk about which one is better between AI pets vs. real pets.")
        self.check("They are good at sports and more good at studying.", "They are good at sports and better at studying.")

    def test_believe_in(self):
        # "believe that X." -> "believe in X."는 대부분 맞는 교정이라 막지 않는다
        self.check("I believe that freedom of choice.", "I believe in freedom of choice.")

    # ---- 아이 철자의 disagree, 부정 축약형, II (2026-12-10 배치) ----
    def test_misspelled_disagree_fixed(self):
        self.check("I adisgree with the motion,", "I disagree with the motion,")
        self.check("In conclusion, l dis agree with the motion because", "In conclusion, I disagree with the motion because")
        self.check("In conclusion, I diagree with the motion.", "In conclusion, I disagree with the motion.")
        self.check("I dis agree with it.", "I don't agree with it.")
        # I를 붙여 쓴 agree, degree로 읽힐 말은 disagree로 세지 않는다
        self.check("So iagree with it.", "So I agree with it.")
        self.check("It is 30 digree today.", "It is 30 degrees today.")

    def test_typed_contraction_fixed(self):
        self.check("but he don;t has a time", "but he doesn't have time")
        self.check('Robots can"t feel love and we couldn,t know.', "Robots can't feel love and we couldn't know.")

    def test_ii_typo_fixed(self):
        self.check("In conclusion, II disagree with the motion.", "In conclusion, I disagree with the motion.")
        self.check("Therefore, II am proud to propose this motion.", "Therefore, I am proud to propose this motion.")

    # ---- 결론 문장의 맞는 교정 (2026-12-10 결론 주장 바꾸기 규칙) ----
    def test_conclusion_fixes_kept(self):
        first = "I agree with the motion, AI pets are better than real pets.\nIt is fun.\n"
        self.check(first + "Therefore, AI pets are more good than real pets.", first + "Therefore, AI pets are better than real pets.")
        self.check(first + "Therefore, AI pet is better then real pet.", first + "Therefore, AI pets are better than real pets.")
        first = "I agree with the motion that students should decide school lunch menu by majority vote.\nIt is fun.\n"
        self.check(first + "In conclusion, students should decide lunch menu by majority vote.",
                   first + "In conclusion, students should decide lunch menus by majority voting.")
        first = "I disagree with the motion, kids should use smart phone.\nIt is bad.\n"
        self.check(first + "therefor, kids should not use smart phone.", first + "Therefore, kids should not use smartphones.")

    def test_thought_typo_is_not_without(self):
        # "thougt"를 without 오타로 세서 막았다 (2026-12-28 배치)
        for o in ("thougt", "thouht"):
            self.check(f"I {o} about the club.", "I thought about the club.")

    def test_glued_aux_not_fixed(self):
        for a in ("should", "could", "would", "will", "must", "have"):
            self.check(f"They {a}not go there.", f"They {a} not go there.")

    def test_not_word_typo_fixed(self):
        self.check("My phone shows notfications at night.", "My phone shows notifications at night.")

    def test_glued_contraction_fixed(self):
        for o, c in [("Robots doesn'thave feelings.", "Robots don't have feelings."),
                     ("Toy cats aren'alive, so they are safe.", "Toy cats aren't alive, so they are safe."),
                     ("They don’tlike robots.", "They don't like robots."),
                     ("They don'think about it.", "They don't think about it."),
                     ("Kids aren'table to go.", "Kids aren't able to go."),
                     ("We shouldntallow robots.", "We shouldn't allow robots."),
                     ("Kids canbuy candy and donuts.", "Kids can buy candy and donuts.")]:
            self.check(o, c)

    def test_split_or_glued_negation_fixed(self):
        # 띄어 쓴 without, without 오타, 붙여 쓴 not/non, not -> non- (2026-12-22 배치)
        for o, c in [("They will do nothing with out robots.", "They will do nothing without robots."),
                     ("Wihtout money, the club stops.", "Without money, the club stops."),
                     ("They feel that the medal is notvaluabl.", "They feel that the medal is not valuable."),
                     ("Players in the not competive league will be sad.", "Players in a non-competitive league will be sad."),
                     ("I don't think everything the nongovernmental does is right.",
                      "I don't think everything a non-governmental organization does is right.")]:
            self.check(o, c)

    def test_split_word_and_dis_typo_not_negation(self):
        # 낱말을 쪼개 쓴 앞 조각 not, dis로 시작하는 다른 낱말의 오타는 부정어가 아니다 (2026-12-23 배치)
        for o, c in [("People can turn off not if cations while reading.", "People can turn off notifications while reading."),
                     ("I have no ticed the change.", "I have noticed the change."),
                     ("I think the old rule need to disapeer.", "I think the old rule needs to disappear.")]:
            self.check(o, c)

    def test_hyphen_and_nation_name_fixes(self):
        # 하이픈·&만 넣은 말, 나라 이름 <-> 나라 말 (2026-12-22 배치)
        for o, c in [("Second, we can block wifi near the room.", "Second, we can block Wi-Fi near the room."),
                     ("I think the school will make a QnA page.", "I think the school will make a Q&A page."),
                     ("In the end, I Think QnA sistem is good.", "In the end, I think a Q&A system is good."),
                     ("She came when French was in danger.", "She came when France was in danger."),
                     ("He played in the Spain league for years.", "He played in the Spanish league for years.")]:
            self.check(o, c)

    def test_number_same_value_passes(self):
        # 같은 수를 다르게 쓴 것, one -> a, 수 낱말 오타, 반 이름, 양식 칸 번호, 번호만 있는 줄 (2026-12-23 모델 출력 확인)
        for o, c in [("I have 5 dogs and 3 cats.", "I have five dogs and three cats."),
                     ("He makes 3000 dollors per month.", "He makes 3,000 dollars per month."),
                     ("There were fourty seven people.", "There were forty-seven people."),
                     ("It was built in the 19 century.", "It was built in the 19th century."),
                     ("It is on December twenty fifth.", "It is on December 25th."),
                     ("More than ten millions of people.", "More than ten million people."),
                     ("I went there on 12. 27 with mom.", "I went there on December 27 with mom."),
                     ("I have one dog.", "I have a dog."),
                     ("May be everyone wants it.", "Maybe everyone wants it."),
                     ("However, they failed to five good reasons.", "However, they failed to give good reasons."),
                     ("Why don't you watch animal farm two", "Why don't you watch Animal Farm too?"),
                     ("Hello I am Jisu in Garam 2 M.", "Hello, I am Jisu in Garam 2M."),
                     ("The two teams had good ideas.", "Both teams had good ideas."),
                     ("Let me say that&lt;&lt;4.", "Let me say that."),
                     ("2025‘s Person of the Year is AI.", "2025's Person of the Year is AI."),
                     ("Alth0ugh it is hard, we try.", "Although it is hard, we try.")]:
            self.check(o, c)

    def test_wrapped_line_fixes_kept(self):
        # 줄을 꺾어 쓴 문장도 뜻이 그대로인 교정은 통과
        self.check("Therefore, AI pets are\n an better then real pets.", "Therefore, AI pets are\nbetter than real pets.")
        self.check("I like to eat\n chicken becaus it is yummy.", "I like to eat\nchicken because it is yummy.")


if __name__ == "__main__":
    unittest.main()
