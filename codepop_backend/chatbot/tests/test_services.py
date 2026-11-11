from django.test import SimpleTestCase

from chatbot.services import open_rating_complaint


class RatingComplaintContractTests(SimpleTestCase):
    def test_stub_accepts_a_rating_and_comment(self):
        self.assertIsNone(open_rating_complaint(object(), "Too sweet"))
