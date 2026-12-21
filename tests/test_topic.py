"""주제 찾기 (programs/essay/topic.py): 수업 종류 코드(LecKind)로 나눠 찾는다. DB는 가짜 글로 대신한다"""
import os
import unittest
from unittest import mock

from programs.essay import topic

NEWS, DEBATE, RC = 162, 661, 235
PETS = 'I agree with the motion, "Robots are better than real pets." They are clean.'
FOOD = "Hello, my name is Tom. Today I will talk about the food I like. I like to eat pizza."


class FindTopic(unittest.TestCase):
    def find(self, lec_kind, book=None, title=None, item=(), unit=(), whole_book=()):
        topic._cache.clear()
        with mock.patch.dict(os.environ, {"ESSAY_TOPIC": "1"}), \
                mock.patch.object(topic.store, "fetch_item_writings", return_value=list(item)), \
                mock.patch.object(topic.store, "fetch_unit_writings", return_value=list(unit)), \
                mock.patch.object(topic.store, "fetch_book_writings", return_value=list(whole_book)):
            return topic.find_topic(None, 1, 2, "20261221", title, book, lec_kind)

    def test_news_book_names(self):
        for book, want in (
                ("2026 중등 11월 News_Nobel Prize Medicine", "Nobel Prize Medicine"),
                ("2026 중등 9월 NEWS_The Odyssey", "The Odyssey"),
                ("2026 9월 초등 뉴스_The Odyssey-The important return_샘물여울", "The Odyssey-The important return"),
                ("2026 11월 초등 뉴스_2026 Nobel Prize in Medicine_가람바다", "2026 Nobel Prize in Medicine"),
                ("[2022 3월 초등] Metaverse_가람바다", "Metaverse")):
            self.assertEqual(self.find(NEWS, book), f"Subject: {want}")
        self.assertIsNone(self.find(NEWS, None))
        self.assertEqual(self.find(NEWS, None, "Topic : Space Travel News"), "Subject: Space Travel News")

    def test_news_does_not_use_motions(self):
        self.assertEqual(self.find(NEWS, "12월 News_AI Exam", item=[PETS] * 5), "Subject: AI Exam")

    def test_debate_widens(self):
        want = 'Motion: "Robots are better than real pets"'
        self.assertEqual(self.find(DEBATE, item=[PETS] * 2), want)
        self.assertEqual(self.find(DEBATE, item=[PETS], unit=[PETS] * 3), want)
        self.assertEqual(self.find(DEBATE, item=[PETS], unit=[PETS] * 2, whole_book=[PETS] * 3), want)
        self.assertIsNone(self.find(DEBATE, item=[PETS], unit=[PETS], whole_book=[PETS] * 2))

    def test_debate_book_mixed_motions(self):
        other = 'I agree with the motion, "Schools should give less homework." It is hard.'
        self.assertIsNone(self.find(DEBATE, whole_book=[PETS] * 5 + [other] * 5))

    def test_notice_motion_first(self):
        title = "<b>Motion: Cities should ban cars downtown.</b>"
        for kind in (NEWS, DEBATE, RC):
            self.assertIn("Cities should ban cars downtown", self.find(kind, title=title, item=[PETS] * 5))

    def test_speech(self):
        l_typo = FOOD.replace("food I like", "food l like")
        self.assertEqual(self.find(RC, "Reading Live 120 2", item=[FOOD, l_typo]), "Subject: the food I like")
        broken = FOOD.replace("food I like", "food I\nlike")
        self.assertEqual(self.find(RC, "Reading Live 120 2", item=[broken] * 2), "Subject: the food I like")
        cut = FOOD.replace("food I like.", "food I")
        self.assertEqual(self.find(RC, "Reading Live 120 2", item=[cut.split("I like to eat")[0], FOOD]), "Subject: the food I like")
        self.assertIsNone(self.find(RC, "Reading Live 120 2", item=[FOOD]))
        self.assertIsNone(self.find(RC, "Reading Live 120 2", item=[PETS] * 5))

    def test_topic_line_stops_at_heart(self):
        title = "Topic : The food I like ♡ Introduction Hello, my name is"
        self.assertEqual(self.find(RC, title=title), "Subject: The food I like")


if __name__ == "__main__":
    unittest.main()
