"""과제 양식 걷어내기(programs/essay/clean.py) 회귀 테스트.

실행 (저장소 루트에서): .venv/bin/python -m unittest discover tests
예문은 실제 학생 글이 아니라 과제 양식 모양을 재현하도록 만든 문장이다.
"""
import unittest

from programs.essay.clean import is_korean_essay, strip_scaffolding, unescape_angles


class KoreanEssay(unittest.TestCase):
    """한글로 쓴 글은 최저 점수 (2026-12-28)"""
    KO = "나는 학교에 로봇이 필요하다고 생각한다. 첫째, AI 로봇은 청소를 빨리 한다. 둘째, 친구들이 좋아한다."
    EN = ("I think our school needs robots. First, robots clean the rooms fast. Second, my friends like robots, "
          "so they will be happy at school every day.")

    def test_korean(self):
        self.assertTrue(is_korean_essay(self.KO))
        self.assertTrue(is_korean_essay("Hello, my name is Mina in 바다 AT. " + self.KO))

    def test_english_with_korean_is_not(self):
        for t in (self.EN, "Hello, I am in 바다 AT. " + self.EN, self.EN + "\n" + self.KO, self.KO + " " + self.EN,
                  self.KO * 3 + " " + self.EN, "", "123"):
            self.assertFalse(is_korean_essay(t), t[:40])

    def test_response_without_model(self):
        import asyncio
        from programs.essay.grade import grade_essay
        res = asyncio.run(grade_essay("나는 로봇이 좋다. 로봇은 빠르다.", None, None))  # 양식 정리에서 통째로 지워지던 모양
        self.assertEqual((res.scores.total, res.grade), (3, "C"))
        self.assertIn("로봇은 빠르다", res.html)
        self.assertNotIn("line-through", res.html)

    def test_angles(self):
        self.assertEqual(unescape_angles("&lt;Robots&gt; a &amp; b"), "<Robots> a &amp; b")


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


class TopicLine(unittest.TestCase):
    """Topic 줄: 주제만 지우고 같은 줄에 이어 쓴 본문은 남긴다 (2026-12-14 배치)"""

    def test_body_after_topic_kept(self):
        self.assertEqual(strip_scaffolding("Topic:The food I like Hello,my name is mina and l am in Navy 2m.\n"
                                           "Today I will talk about the food I like."),
                         "Hello,my name is mina and l am in Navy 2m.\nToday I will talk about the food I like.")
        self.assertEqual(strip_scaffolding("Topic: Which one is better, A or B? Today, A is getting popular. I think A is better."),
                         "Today, A is getting popular. I think A is better.")

    def test_topic_only_dropped(self):
        for line in ["Topic : The food I like",
                     "[Topic: What are the pros and cons of A?]",
                     "Topic: What is your favorite color? Why?",
                     "Topic: What is your favorite color? Why",
                     "Topic : Will people live on Mars? If possible, would you move to Mars?"]:
            self.assertEqual(strip_scaffolding(line + "\nI like blue."), "I like blue.")

    def test_other_separators(self):
        """콜론 대신 ; - 를 쓴 주제 줄 (2026-12-16 배치)"""
        for line in ["Topic-The food I like", "Topic - The food I like", "Topic; What are tariffs?"]:
            self.assertEqual(strip_scaffolding(line + "\nI like blue."), "I like blue.")
        # Topics 같은 낱말로 시작하는 본문은 건드리지 않는다
        self.assertEqual(strip_scaffolding("Topics-wise, I like blue."), "Topics-wise, I like blue.")

    def test_topic_without_separator(self):
        # 첫 줄의 "topic the food i like" (12-17 배치), "Topic. The world - famous ..." (58k)
        for line in ("topic the food i like", "Topic. The world - famous natural place I want to visit",
                     "Topic If you were elected class president,what would your campaign promises be?"):
            self.assertEqual(strip_scaffolding(line + "\nhello, my name is Tom."), "hello, my name is Tom.")
        # 아이가 쓴 문장, 단락 이름, 앞 줄에서 이어지는 "topic ."은 그대로
        for text in ("Topic is what can we do with quantum technology.\nWe can use it.",
                     "Hello, my name is Tom.\nTopic sentence: My argument is danger of misuse.",
                     "We need to know about this\ntopic . A civic group is an organization."):
            self.assertEqual(strip_scaffolding(text), text)
        # 셋째 줄 이후의 "Topic ..."은 본문
        self.assertEqual(strip_scaffolding("Hi.\nI am Tom.\nTopic AI is fun.\n"), "Hi.\nI am Tom.\nTopic AI is fun.")

    def test_other_template_line_still_dropped(self):
        self.assertEqual(strip_scaffolding("Topic: A pet I want ?Introduce yourself to everyone ex) Hi. I'm Tim.\n"
                                           "Hello, I'm mina."), "Hello, I'm mina.")


if __name__ == "__main__":
    unittest.main()
