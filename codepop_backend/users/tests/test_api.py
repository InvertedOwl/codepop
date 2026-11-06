from django.conf import settings
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from common.errors import NotPermitted
from common.testing import TEST_PASSWORD, make_store, make_user, make_world
from users import roles, services
from users.models import Preference, RevokedToken, User

REGISTER = "/api/v1/auth/register/"
LOGIN = "/api/v1/auth/login/"


def register_body(**overrides):
    body = {
        "name": "Casey Customer",
        "username": "casey",
        "email": "casey@example.com",
        "password": TEST_PASSWORD,
        "agreementVersion": settings.ACCOUNT_AGREEMENT_VERSION,
    }
    body.update(overrides)
    return body


class AuthApiTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.client = APIClient()

    def login(self, username="alice", password=TEST_PASSWORD):
        return self.client.post(LOGIN, {"usernameOrEmail": username, "password": password})

    def test_register_returns_a_token_and_saves_preferences(self):
        vanilla = self.world.ingredients["vanilla"]
        res = self.client.post(
            REGISTER, register_body(preferences=[{"ingredientId": str(vanilla.id), "preferenceType": "like"}])
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data["token"])
        self.assertEqual(res.data["user"]["role"], "account_user")
        self.assertTrue(Preference.objects.filter(user__username="casey", ingredient=vanilla).exists())

    def test_register_rejects_weak_password_duplicate_email_and_missing_agreement(self):
        self.assertEqual(
            self.client.post(REGISTER, register_body(password="123")).data["error"]["code"], "weak_password"
        )
        self.client.post(REGISTER, register_body())
        res = self.client.post(REGISTER, register_body(username="other", email="CASEY@example.com"))
        self.assertEqual((res.status_code, res.data["error"]["code"]), (409, "email_taken"))
        res = self.client.post(REGISTER, register_body(username="x", email="x@example.com", agreementVersion="old"))
        self.assertEqual(res.data["error"]["code"], "agreement_not_accepted")

    def test_login_by_username_or_email_with_one_error_message(self):
        make_user(self.world.store, "alice")
        self.assertEqual(self.login("alice").status_code, 200)
        self.assertEqual(self.login("ALICE@example.com").status_code, 200)
        wrong_pw, unknown = self.login("alice", "nope"), self.login("nobody")
        self.assertEqual(wrong_pw.data["error"]["message"], unknown.data["error"]["message"])

    def test_frozen_accounts_cannot_sign_in_or_use_tokens(self):
        user = make_user(self.world.store, "alice")
        token = self.login().data["token"]
        user.is_frozen = True
        user.save(update_fields=["is_frozen"])
        self.assertEqual(self.login().data["error"]["code"], "account_frozen")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(self.client.get("/api/v1/me/").status_code, 401)

    def test_logout_revokes_only_that_token(self):
        make_user(self.world.store, "alice")
        first, second = self.login().data["token"], self.login().data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {first}")
        self.assertEqual(self.client.post("/api/v1/auth/logout/").status_code, 200)
        self.assertEqual(RevokedToken.objects.count(), 1)
        self.assertEqual(self.client.get("/api/v1/me/").data["error"]["code"], "token_revoked")
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {second}")
        self.assertEqual(self.client.get("/api/v1/me/").status_code, 200)

    def test_tokens_valid_after_revokes_every_token(self):
        user = make_user(self.world.store, "alice")
        token = self.login().data["token"]
        User.objects.filter(id=user.id).update(tokens_valid_after=timezone.now() + timezone.timedelta(seconds=2))
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(self.client.get("/api/v1/me/").status_code, 401)

    def test_outdated_agreement_blocks_everything_but_accepting_it(self):
        make_user(self.world.store, "alice", agreement_version="2020-01")
        res = self.login()
        self.assertTrue(res.data["agreementRequired"])
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['token']}")
        self.assertEqual(self.client.get("/api/v1/me/").data["error"]["code"], "agreement_required")
        ok = self.client.post("/api/v1/auth/agreement/", {"version": settings.ACCOUNT_AGREEMENT_VERSION})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(self.client.get("/api/v1/me/").status_code, 200)


class MeApiTests(TestCase):
    def setUp(self):
        self.world = make_world()
        self.user = make_user(self.world.store, "alice")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_profile_update(self):
        res = self.client.patch("/api/v1/me/", {"locationOptIn": True, "name": "Alice B"})
        self.assertEqual((res.data["locationOptIn"], res.data["name"]), (True, "Alice B"))

    def test_preferences_replace(self):
        i = self.world.ingredients
        body = {
            "preferences": [
                {"ingredientId": str(i["vanilla"].id), "preferenceType": "like"},
                {"ingredientId": str(i["lime"].id), "preferenceType": "dislike"},
            ]
        }
        self.assertEqual(len(self.client.put("/api/v1/me/preferences/", body, format="json").data["preferences"]), 2)
        body["preferences"] = body["preferences"][:1]
        self.assertEqual(len(self.client.put("/api/v1/me/preferences/", body, format="json").data["preferences"]), 1)

    def test_favorites_add_is_idempotent_and_remove_works(self):
        drink = self.world.drinks["dirty_coke"]
        for _ in range(2):
            res = self.client.post("/api/v1/me/favorites/", {"drinkId": str(drink.id)})
        self.assertEqual([d["name"] for d in res.data["drinks"]], ["Dirty Coke"])
        self.assertEqual(self.client.delete(f"/api/v1/me/favorites/{drink.id}/").status_code, 204)
        self.assertEqual(self.client.get("/api/v1/me/favorites/").data["drinks"], [])

    def test_guests_cannot_use_me_endpoints(self):
        self.assertEqual(APIClient().get("/api/v1/me/favorites/").status_code, 401)


class StaffAccountTests(TestCase):
    def setUp(self):
        self.store = make_store()
        self.other = make_store("Other Store")

    def test_admin_can_add_manager_only_to_own_store(self):
        admin = make_user(self.store, "admin", role=roles.ADMIN)
        admin.staff_assignments.create(store=self.store, origin_node_id=settings.NODE_ID, version=1)
        manager = services.create_user_account(
            admin,
            name="M",
            username="m1",
            password=TEST_PASSWORD,
            email="m1@example.com",
            role=roles.MANAGER,
            store_ids=[self.store.id],
        )
        self.assertEqual(manager.home_store, self.store)
        with self.assertRaises(NotPermitted):
            services.create_user_account(
                admin,
                name="M",
                username="m2",
                password=TEST_PASSWORD,
                email="m2@example.com",
                role=roles.MANAGER,
                store_ids=[self.other.id],
            )
        with self.assertRaises(NotPermitted):
            services.create_user_account(
                admin, name="S", username="s", password=TEST_PASSWORD, email="s@example.com", role=roles.SUPER_ADMIN
            )

    def test_guests_cannot_create_staff(self):
        with self.assertRaises(NotPermitted):
            services.create_user_account(
                None,
                name="M",
                username="m",
                password=TEST_PASSWORD,
                email="m@example.com",
                role=roles.MANAGER,
                store_ids=[self.store.id],
            )
