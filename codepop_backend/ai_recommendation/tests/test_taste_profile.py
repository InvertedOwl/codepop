"""GetTasteProfile: ratings (LLD: +2 for 5 stars, +1 for 4, 0 for 3, -1 for 2, -2 for 1)."""

from django.test import TestCase

from ai_recommendation import services
from ai_recommendation.tests.factories import like
from common.errors import NotPermitted
from common.testing import make_user, make_world
from users.models import Preference
from users.tests.factories import make_rating


class TasteProfileRatingTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.i = self.world.ingredients
        self.alice = make_user(self.world.store)

    def profile(self, user=None):
        user = user or self.alice
        return services.get_taste_profile(user, user)

    def test_each_rated_drink_scores_its_ingredients(self):
        make_rating(self.alice, self.world.drinks["dirty_coke"], 5)  # coke, vanilla, cream: +2
        make_rating(self.alice, self.world.drinks["cherry_sprite"], 1)  # sprite, cherry: -2
        scores = dict(self.profile()["ingredientScores"])
        self.assertEqual(scores[self.i["vanilla"].id], 2)
        self.assertEqual(scores[self.i["coke"].id], 2)
        self.assertEqual(scores[self.i["cherry"].id], -2)
        self.assertEqual(scores[self.i["sprite"].id], -2)

    def test_four_two_and_three_stars(self):
        make_rating(self.alice, self.world.drinks["dirty_coke"], 4)
        make_rating(self.alice, self.world.drinks["cherry_sprite"], 2)
        scores = dict(self.profile()["ingredientScores"])
        self.assertEqual(scores[self.i["vanilla"].id], 1)
        self.assertEqual(scores[self.i["cherry"].id], -1)

        bob = make_user(self.world.store, "bob")
        make_rating(bob, self.world.drinks["cherry_sprite"], 3)
        self.assertEqual(dict(self.profile(bob)["ingredientScores"])[self.i["cherry"].id], 0)

    def test_ratings_add_to_likes(self):
        like(self.alice, self.i["vanilla"])
        make_rating(self.alice, self.world.drinks["dirty_coke"], 5)
        self.assertEqual(dict(self.profile()["ingredientScores"])[self.i["vanilla"].id], 5)

    def test_other_users_ratings_do_not_count(self):
        bob = make_user(self.world.store, "bob")
        make_rating(bob, self.world.drinks["dirty_coke"], 5)
        profile = self.profile()
        self.assertEqual(profile["ingredientScores"], [])
        self.assertTrue(profile["isColdStart"])

    def test_ratings_count_toward_leaving_cold_start(self):
        make_rating(self.alice, self.world.drinks["dirty_coke"], 5)
        make_rating(self.alice, self.world.drinks["cherry_sprite"], 4)
        self.assertTrue(self.profile()["isColdStart"])  # 2 signals
        like(self.alice, self.i["lime"])
        self.assertFalse(self.profile()["isColdStart"])  # 3 signals

    def test_a_disliked_ingredient_stays_excluded_even_in_a_five_star_drink(self):
        like(self.alice, self.i["vanilla"], kind=Preference.DISLIKE)
        make_rating(self.alice, self.world.drinks["dirty_coke"], 5)
        profile = self.profile()
        self.assertNotIn(self.i["vanilla"].id, dict(profile["ingredientScores"]))
        self.assertIn(self.i["vanilla"].id, profile["excluded"])

    def test_only_the_user_can_see_their_profile(self):
        bob = make_user(self.world.store, "bob")
        with self.assertRaises(NotPermitted):
            services.get_taste_profile(bob, self.alice)
        with self.assertRaises(NotPermitted):
            services.get_taste_profile(None, self.alice)
