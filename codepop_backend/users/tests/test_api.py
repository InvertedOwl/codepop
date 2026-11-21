import uuid

import jwt
from django.conf import settings
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from common.errors import NotPermitted
from common.testing import TEST_PASSWORD, make_store, make_user, make_world
from users import roles, services
from users.models import Node, Preference, Rating, Region, RevokedToken, StaffAssignment, User
from users.tests.factories import make_hub, make_key_pair, make_public_key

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


RATINGS = "/api/v1/me/ratings/"


class RateDrinkApiTests(TestCase):
    """LLD RateDrink over HTTP: POST /api/v1/me/ratings/."""

    def setUp(self):
        from orders import services as orders_services

        self.world = make_world()
        self.alice = make_user(self.world.store, "alice")
        self.coke = self.world.drinks["dirty_coke"]
        self.order = orders_services.create_order(
            self.alice, store_id=self.world.store.id, items=[(self.coke.id, 1)], start_method="start_button"
        )
        self.client = APIClient()
        self.client.force_authenticate(self.alice)

    def body(self, **overrides):
        body = {"drinkId": str(self.coke.id), "orderId": str(self.order.id), "rating": 4, "comment": "Nice"}
        body.update(overrides)
        return body

    def test_first_rating_is_created_and_returned_in_camel_case(self):
        res = self.client.post(RATINGS, self.body(), format="json")
        self.assertEqual(res.status_code, 201, res.data)
        rating = res.data["rating"]
        self.assertEqual(
            (rating["drinkId"], rating["orderId"], rating["rating"], rating["comment"]),
            (self.coke.id, self.order.id, 4, "Nice"),
        )
        self.assertIn("id", rating)
        self.assertIn("createdAt", rating)
        self.assertIsNone(res.data["ticketId"])

    def test_rating_again_updates_and_returns_200(self):
        self.client.post(RATINGS, self.body(), format="json")
        res = self.client.post(RATINGS, self.body(rating=5, comment=None), format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["rating"]["rating"], 5)
        self.assertEqual(Rating.objects.count(), 1)

    def test_comment_is_optional(self):
        body = self.body()
        del body["comment"]
        self.assertEqual(self.client.post(RATINGS, body, format="json").status_code, 201)

    def test_out_of_range_rating_is_a_400_with_a_stable_code(self):
        for stars in (0, 6):
            with self.subTest(stars=stars):
                res = self.client.post(RATINGS, self.body(rating=stars), format="json")
                self.assertEqual((res.status_code, res.data["error"]["code"]), (400, "rating_out_of_range"))

    def test_someone_elses_order_is_a_404(self):
        bob = make_user(self.world.store, "bob")
        self.client.force_authenticate(bob)
        res = self.client.post(RATINGS, self.body(), format="json")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (404, "order_not_found"))

    def test_signed_out_users_cannot_rate(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(RATINGS, self.body(), format="json").status_code, 401)


class EditUserApiTests(TestCase):
    """LLD EditUser over HTTP: PATCH /api/v1/users/<id>/."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.store = self.world.store
        self.alice = make_user(self.store, "alice")
        self.client = APIClient()

    def url(self, user=None):
        return f"/api/v1/users/{(user or self.alice).id}/"

    def as_user(self, user):
        self.client.force_authenticate(user)

    def test_an_admin_edits_a_user_and_gets_the_user_back_in_camel_case(self):
        admin = make_user(self.store, "adam", role=roles.ADMIN)
        StaffAssignment(user=admin, store=self.store).save()
        self.as_user(admin)
        res = self.client.patch(self.url(), {"username": "alice_b"}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["id"], res.data["username"]), (self.alice.id, "alice_b"))
        self.assertIn("homeStoreId", res.data)

    def test_a_super_admin_changes_a_role_with_store_ids(self):
        self.as_user(make_user(self.store, "sue", role=roles.SUPER_ADMIN))
        res = self.client.patch(self.url(), {"role": "manager", "storeIds": [str(self.store.id)]}, format="json")
        self.assertEqual((res.status_code, res.data["role"]), (200, "manager"))

    def test_a_user_updates_their_own_preferences_and_opt_ins(self):
        self.as_user(self.alice)
        vanilla = self.world.ingredients["vanilla"]
        body = {
            "preferences": [{"ingredientId": str(vanilla.id), "preferenceType": "like"}],
            "notificationsOptIn": True,
        }
        res = self.client.patch(self.url(), body, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["notificationsOptIn"])
        self.assertTrue(Preference.objects.filter(user=self.alice, ingredient=vanilla).exists())

    def test_changing_your_own_role_is_a_403(self):
        self.as_user(self.alice)
        res = self.client.patch(self.url(), {"role": "super_admin"}, format="json")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (403, "role_change_not_permitted"))

    def test_an_unknown_user_is_a_404(self):
        self.as_user(make_user(self.store, "sue", role=roles.SUPER_ADMIN))
        res = self.client.patch("/api/v1/users/00000000-0000-4000-8000-0000000000ff/", {"username": "x"}, format="json")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (404, "user_not_found"))

    def test_signed_out_users_cannot_edit(self):
        self.assertEqual(self.client.patch(self.url(), {"username": "x"}, format="json").status_code, 401)

    def test_name_can_be_changed(self):
        self.as_user(self.alice)
        res = self.client.patch(self.url(), {"name": "Alice Anders"}, format="json")
        self.assertEqual((res.status_code, res.data["name"]), (200, "Alice Anders"))


class SetUserFrozenApiTests(TestCase):
    """LLD SetUserFrozen over HTTP: PUT /api/v1/users/<id>/frozen/."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.store = self.world.store
        self.alice = make_user(self.store, "alice")
        self.url = f"/api/v1/users/{self.alice.id}/frozen/"
        self.client = APIClient()
        self.client.force_authenticate(make_user(self.store, "sue", role=roles.SUPER_ADMIN))

    def test_freezing_signs_the_user_out_and_blocks_their_existing_token(self):
        alice_client = APIClient()
        token = self.client.post(LOGIN, {"usernameOrEmail": "alice", "password": TEST_PASSWORD}).data["token"]
        alice_client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(alice_client.get("/api/v1/me/").status_code, 200)

        res = self.client.put(self.url, {"frozen": True}, format="json")
        self.assertEqual(res.status_code, 204)
        res = alice_client.get("/api/v1/me/")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (401, "account_frozen"))

    def test_unfreezing_lets_the_user_sign_in_again(self):
        self.client.put(self.url, {"frozen": True}, format="json")
        self.client.put(self.url, {"frozen": False}, format="json")
        res = APIClient().post(LOGIN, {"usernameOrEmail": "alice", "password": TEST_PASSWORD})
        self.assertEqual(res.status_code, 200, res.data)

    def test_frozen_is_required(self):
        self.assertEqual(self.client.put(self.url, {}, format="json").status_code, 400)

    def test_an_unknown_user_is_a_404(self):
        res = self.client.put("/api/v1/users/00000000-0000-4000-8000-0000000000ff/frozen/", {"frozen": True})
        self.assertEqual((res.status_code, res.data["error"]["code"]), (404, "user_not_found"))

    def test_a_customer_gets_a_403(self):
        self.client.force_authenticate(make_user(self.store, "bob"))
        self.assertEqual(self.client.put(self.url, {"frozen": True}, format="json").status_code, 403)

    def test_signed_out_users_get_a_401(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.put(self.url, {"frozen": True}, format="json").status_code, 401)


class DeleteUserApiTests(TestCase):
    """LLD DeleteUser over HTTP: DELETE /api/v1/users/<id>/."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.store = self.world.store
        self.alice = make_user(self.store, "alice")
        self.client = APIClient()

    def url(self, user=None):
        return f"/api/v1/users/{(user or self.alice).id}/"

    def test_a_user_deletes_their_own_account_and_can_no_longer_sign_in(self):
        self.client.force_authenticate(self.alice)
        res = self.client.delete(self.url())
        self.assertEqual(res.status_code, 204)
        self.assertIsNotNone(User.objects.get(id=self.alice.id).deleted_at)
        self.client.force_authenticate(None)
        res = self.client.post(LOGIN, {"usernameOrEmail": "alice", "password": TEST_PASSWORD}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_deleting_twice_is_a_409_with_a_stable_code(self):
        self.client.force_authenticate(make_user(self.store, "sue", role=roles.SUPER_ADMIN))
        self.client.delete(self.url())
        res = self.client.delete(self.url())
        self.assertEqual((res.status_code, res.data["error"]["code"]), (409, "user_already_deleted"))

    def test_an_unknown_user_is_a_404(self):
        self.client.force_authenticate(make_user(self.store, "sue", role=roles.SUPER_ADMIN))
        res = self.client.delete("/api/v1/users/00000000-0000-4000-8000-0000000000ff/")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (404, "user_not_found"))

    def test_another_customer_gets_a_403(self):
        self.client.force_authenticate(make_user(self.store, "bob"))
        self.assertEqual(self.client.delete(self.url()).status_code, 403)
        self.assertIsNone(User.objects.get(id=self.alice.id).deleted_at)

    def test_signed_out_users_get_a_401(self):
        self.assertEqual(self.client.delete(self.url()).status_code, 401)


class UpdateStaffAssignmentsApiTests(TestCase):
    """LLD UpdateStaffAssignments over HTTP: PUT /api/v1/users/<id>/assignments/."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.store = self.world.store
        self.ogden = make_store("Ogden")
        self.manny = make_user(self.store, "manny", role=roles.MANAGER)
        StaffAssignment(user=self.manny, store=self.store).save()
        self.url = f"/api/v1/users/{self.manny.id}/assignments/"
        self.client = APIClient()
        self.client.force_authenticate(make_user(self.store, "sue", role=roles.SUPER_ADMIN))

    def test_a_super_admin_replaces_the_stores(self):
        res = self.client.put(self.url, {"storeIds": [str(self.ogden.id)]}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data, {"storeIds": [self.ogden.id], "regionId": None})

    def test_a_scope_error_is_a_400_with_a_stable_code(self):
        res = self.client.put(self.url, {"storeIds": [str(self.store.id), str(self.ogden.id)]}, format="json")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (400, "one_store_required"))

    def test_anyone_else_gets_a_403(self):
        self.client.force_authenticate(self.manny)
        res = self.client.put(self.url, {"storeIds": [str(self.ogden.id)]}, format="json")
        self.assertEqual(res.status_code, 403)

    def test_signed_out_users_get_a_401(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.put(self.url, {"storeIds": []}, format="json").status_code, 401)


class LoginTokenTests(TestCase):
    """LLD node table: login tokens are signed with the issuing node's private key, `kid` = its node id, and any
    node verifies them with that node's publicKey. A revoked or replaced key invalidates its tokens."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.alice = make_user(self.world.store, "alice")
        self.client = APIClient()
        self.other_node = Node.objects.get(store=make_store("Ogden", self.world.region, lat="41.22", lng="-111.97"))
        self.other_private, other_public = make_key_pair()
        self.other_node.public_key = other_public
        self.other_node.save()

    def login_token(self):
        res = self.client.post(LOGIN, {"usernameOrEmail": "alice", "password": TEST_PASSWORD})
        return res.data["token"]

    def claims(self, **overrides):
        now = int(timezone.now().timestamp())
        claims = {
            "token_type": "access",
            "user_id": str(self.alice.id),
            "jti": uuid.uuid4().hex,
            "iat": now,
            "exp": now + 3600,
            "role": "account_user",
        }
        claims.update(overrides)
        return claims

    def me(self, token):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        return self.client.get("/api/v1/me/")

    def assert_rejected(self, token):
        res = self.me(token)
        self.assertEqual((res.status_code, res.data["error"]["code"]), (401, "token_invalid"))

    def test_login_tokens_are_signed_by_this_node(self):
        token = self.login_token()
        header = jwt.get_unverified_header(token)
        self.assertEqual((header["alg"], header["kid"]), ("EdDSA", str(settings.NODE_ID)))
        claims = jwt.decode(token, options={"verify_signature": False})
        self.assertEqual((claims["user_id"], claims["role"]), (str(self.alice.id), "account_user"))
        self.assertTrue(claims["jti"] and claims["exp"] > claims["iat"])
        self.assertEqual(self.me(token).status_code, 200)

    def test_a_token_from_another_node_is_accepted(self):
        token = jwt.encode(
            self.claims(), self.other_private, algorithm="EdDSA", headers={"kid": str(self.other_node.id)}
        )
        self.assertEqual(self.me(token).status_code, 200)

    def test_a_token_from_a_node_whose_key_is_revoked_is_rejected(self):
        token = jwt.encode(
            self.claims(), self.other_private, algorithm="EdDSA", headers={"kid": str(self.other_node.id)}
        )
        self.other_node.key_revoked_at = timezone.now()
        self.other_node.save()
        self.assert_rejected(token)

    def test_a_token_signed_with_a_replaced_key_is_rejected(self):
        token = jwt.encode(
            self.claims(), self.other_private, algorithm="EdDSA", headers={"kid": str(self.other_node.id)}
        )
        self.other_node.public_key = make_public_key()
        self.other_node.save()
        self.assert_rejected(token)

    def test_a_token_naming_the_wrong_node_is_rejected(self):
        token = jwt.encode(self.claims(), self.other_private, algorithm="EdDSA", headers={"kid": str(settings.NODE_ID)})
        self.assert_rejected(token)
        token = jwt.encode(self.claims(), self.other_private, algorithm="EdDSA", headers={"kid": str(uuid.uuid4())})
        self.assert_rejected(token)
        token = jwt.encode(self.claims(), self.other_private, algorithm="EdDSA")  # no kid
        self.assert_rejected(token)

    def test_old_shared_secret_and_unsigned_tokens_are_rejected(self):
        self.assert_rejected(jwt.encode(self.claims(), settings.SECRET_KEY, algorithm="HS256"))
        unsigned = jwt.encode(self.claims(), None, algorithm="none", headers={"kid": str(settings.NODE_ID)})
        self.assert_rejected(unsigned)

    def test_expired_and_tampered_tokens_are_rejected(self):
        expired = self.claims(iat=1_000_000, exp=1_000_060)
        self.assert_rejected(
            jwt.encode(expired, self.other_private, algorithm="EdDSA", headers={"kid": str(self.other_node.id)})
        )
        header, payload, signature = self.login_token().split(".")
        forged = jwt.encode(self.claims(role="super_admin"), self.other_private, algorithm="EdDSA").split(".")[1]
        self.assert_rejected(f"{header}.{forged}.{signature}")

    def test_signing_out_still_revokes_the_token(self):
        token = self.login_token()
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(self.client.post("/api/v1/auth/logout/").status_code, 200)
        res = self.me(token)
        self.assertEqual((res.status_code, res.data["error"]["code"]), (401, "token_revoked"))


class RevokeNodeKeyApiTests(TestCase):
    """RevokeNodeKey: POST /nodes/<id>/revoke-key/ (super_admin)."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.node = Node.objects.get(store=self.world.store)
        self.root = make_user(self.world.store, "root", role=roles.SUPER_ADMIN)
        self.client = APIClient()
        self.client.force_authenticate(self.root)

    def url(self, node_id=None):
        return f"/api/v1/nodes/{node_id or self.node.id}/revoke-key/"

    def test_revoke_returns_the_node_in_camel_case(self):
        new_key = make_public_key()
        res = self.client.post(self.url(), {"reason": "Server stolen from the store.", "newPublicKey": new_key})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(
            res.data,
            {
                "id": str(self.node.id),
                "storeId": str(self.world.store.id),
                "supplyHubId": None,
                "keyRevokedAt": None,
                "isActive": False,
            },
        )

    def test_revoke_without_a_new_key_reports_when(self):
        res = self.client.post(self.url(), {"reason": "Server stolen from the store."})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data["keyRevokedAt"])

    def test_errors_have_stable_codes(self):
        res = self.client.post(self.url(), {"reason": "short"})
        self.assertEqual((res.status_code, res.data["error"]["code"]), (400, "reason_invalid"))
        res = self.client.post(self.url(uuid.uuid4()), {"reason": "Server stolen from the store."})
        self.assertEqual((res.status_code, res.data["error"]["code"]), (404, "node_not_found"))

    def test_only_a_super_admin_may_revoke(self):
        admin = make_user(self.world.store, "ada", role=roles.ADMIN)
        StaffAssignment(user=admin, store=self.world.store).save()
        self.client.force_authenticate(admin)
        res = self.client.post(self.url(), {"reason": "Server stolen from the store."})
        self.assertEqual(res.status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(self.url(), {"reason": "Server stolen."}).status_code, 401)


class AccountAdminApiTests(TestCase):
    """SearchUsers (GET /users/), staff CreateUserAccount (POST /users/), GetStoreDirectory (GET /stores/directory/)."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.store = self.world.store
        self.admin = make_user(self.store, "ada", role=roles.ADMIN)
        StaffAssignment(user=self.admin, store=self.store).save()
        self.root = make_user(self.store, "root", role=roles.SUPER_ADMIN)
        self.alice = make_user(self.store, "alice")
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_search_returns_accounts_in_camel_case(self):
        res = self.client.get("/api/v1/users/", {"q": "ali"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["hasMore"], False)
        [account] = res.data["users"]
        self.assertEqual(
            {k: account[k] for k in ("id", "username", "name", "email", "role", "homeStoreId", "isFrozen", "storeIds")},
            {
                "id": str(self.alice.id),
                "username": "alice",
                "name": "Alice",
                "email": "alice@example.com",
                "role": "account_user",
                "homeStoreId": str(self.store.id),
                "isFrozen": False,
                "storeIds": [],
            },
        )

    def test_request_user_info_returns_the_account_and_its_preferences(self):
        vanilla = self.world.ingredients["vanilla"]
        Preference(user=self.alice, ingredient=vanilla, preference_type="like").save()
        res = self.client.get(f"/api/v1/users/{self.alice.id}/")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(
            {k: res.data[k] for k in ("id", "username", "name", "email", "role", "homeStoreId", "isFrozen")},
            {
                "id": str(self.alice.id),
                "username": "alice",
                "name": "Alice",
                "email": "alice@example.com",
                "role": "account_user",
                "homeStoreId": str(self.store.id),
                "isFrozen": False,
            },
        )
        self.assertIn("dateJoined", res.data)
        self.assertIn("lastLogin", res.data)
        self.assertEqual(res.data["preferences"], [{"ingredientId": str(vanilla.id), "preferenceType": "like"}])
        self.assertNotIn("password", res.data)
        self.assertNotIn("emailHash", res.data)

    def test_request_user_info_errors(self):
        olga = make_user(make_store("Ogden", self.world.region, lat="41.22", lng="-111.97"), "olga")
        res = self.client.get(f"/api/v1/users/{olga.id}/")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (403, "not_permitted"))
        res = self.client.get(f"/api/v1/users/{uuid.uuid4()}/")
        self.assertEqual(res.status_code, 403)  # only a super admin learns an id is unknown
        self.client.force_authenticate(self.root)
        res = self.client.get(f"/api/v1/users/{uuid.uuid4()}/")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (404, "user_not_found"))

    def test_search_by_store_and_its_errors(self):
        res = self.client.get("/api/v1/users/", {"storeId": "not-a-uuid"})
        self.assertEqual(res.status_code, 400)
        self.client.force_authenticate(self.alice)
        self.assertEqual(self.client.get("/api/v1/users/").status_code, 403)

    def test_an_admin_creates_a_manager_for_their_store(self):
        body = {
            "name": "Max Manager",
            "username": "maxm",
            "email": "max@example.com",
            "password": TEST_PASSWORD,
            "role": "manager",
            "storeIds": [str(self.store.id)],
        }
        res = self.client.post("/api/v1/users/", body, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data["username"], res.data["role"]), ("maxm", "manager"))
        self.assertTrue(StaffAssignment.objects.filter(user__username="maxm", store=self.store).exists())
        self.assertNotIn("token", res.data)  # the new manager signs in themselves

    def test_an_admin_cannot_create_other_staff_roles(self):
        body = {
            "name": "Ann Admin",
            "username": "ann",
            "email": "ann@example.com",
            "password": TEST_PASSWORD,
            "role": "admin",
            "storeIds": [str(self.store.id)],
        }
        self.assertEqual(self.client.post("/api/v1/users/", body, format="json").status_code, 403)

    def test_store_directory_is_for_super_admins(self):
        self.assertEqual(self.client.get("/api/v1/stores/directory/").status_code, 403)
        self.client.force_authenticate(self.root)
        res = self.client.get("/api/v1/stores/directory/", {"q": "logan"})
        self.assertEqual(res.status_code, 200, res.data)
        [store] = res.data["stores"]
        node = Node.objects.get(store=self.store)
        self.assertEqual(
            store,
            {
                "id": str(self.store.id),
                "name": "Logan Main",
                "address": "1 Main St, Logan Main",
                "latitude": 41.737,
                "longitude": -111.834,
                "timeZone": "America/Denver",
                "isActive": True,
                "region": {"id": str(self.world.region.id), "name": "C"},
                "nodeId": str(node.id),
                "keyRevoked": False,
            },
        )
        self.assertEqual(res.data["hubs"], [])


class AccessibleInterfacesApiTests(TestCase):
    """GetAccessibleInterfaces: GET /me/interfaces/ for the signed-in account."""

    URL = "/api/v1/me/interfaces/"

    def setUp(self):
        self.world = make_world(stocked=False)
        self.client = APIClient()

    def test_returns_the_interfaces_in_camel_case(self):
        manager = make_user(self.world.store, "max", role=roles.MANAGER)
        StaffAssignment(user=manager, store=self.world.store).save()
        self.client.force_authenticate(manager)
        res = self.client.get(self.URL)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(
            res.data,
            {
                "interfaces": [
                    {
                        "key": "manager_dashboard",
                        "covers": {
                            "stores": [{"id": str(self.world.store.id), "name": "Logan Main"}],
                            "region": None,
                            "allStores": False,
                        },
                    }
                ]
            },
        )

    def test_a_customer_gets_an_empty_list(self):
        self.client.force_authenticate(make_user(self.world.store, "cara"))
        self.assertEqual(self.client.get(self.URL).data, {"interfaces": []})

    def test_signed_out_users_get_a_401(self):
        self.assertEqual(self.client.get(self.URL).status_code, 401)


REGISTER_STORE = "/api/v1/stores/register/"
REGISTER_HUB = "/api/v1/hubs/register/"


class StoreApiTests(TestCase):
    """RegisterStore (POST /stores/register/) and UpdateStore (PATCH /stores/<id>/)."""

    def setUp(self):
        self.world = make_world(stocked=False)
        self.store = self.world.store
        self.hub = make_hub(self.world.region)
        self.root = make_user(self.store, "root", role=roles.SUPER_ADMIN)
        self.admin = make_user(self.store, "ada", role=roles.ADMIN)
        StaffAssignment(user=self.admin, store=self.store).save()
        self.client = APIClient()
        self.client.force_authenticate(self.root)

    def register_body(self, **overrides):
        body = {
            "name": "Ogden North",
            "regionId": str(self.world.region.id),
            "address": "200 Washington Blvd, Ogden",
            "latitude": 41.223,
            "longitude": -111.973,
            "timeZone": "America/Denver",
            "openingHours": [{"dayOfWeek": 0, "openTime": "09:00", "closeTime": "17:00"}],
            "publicKey": make_public_key(),
        }
        body.update(overrides)
        return body

    # --- RegisterStore -------------------------------------------------------------
    def test_register_returns_the_new_store_in_camel_case(self):
        res = self.client.post(REGISTER_STORE, self.register_body(), format="json")
        self.assertEqual(res.status_code, 201, res.data)
        store = res.data["store"]
        self.assertEqual(
            {k: store[k] for k in ("name", "regionId", "address", "timeZone", "isActive")},
            {
                "name": "Ogden North",
                "regionId": str(self.world.region.id),
                "address": "200 Washington Blvd, Ogden",
                "timeZone": "America/Denver",
                "isActive": False,
            },
        )
        self.assertEqual((store["latitude"], store["longitude"]), (41.223, -111.973))
        self.assertEqual(store["openingHours"], [{"dayOfWeek": 0, "openTime": "09:00", "closeTime": "17:00"}])
        self.assertTrue(store["nodeId"])
        self.assertEqual(res.data["nearestHub"]["id"], str(self.hub.id))
        self.assertAlmostEqual(res.data["nearestHub"]["distanceMiles"], 32.8, delta=2)
        self.assertEqual(res.data["warnings"], [])

    def test_register_far_from_every_hub_returns_a_warning(self):
        res = self.client.post(
            REGISTER_STORE, self.register_body(latitude=25.761, longitude=-80.192, address="Miami"), format="json"
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual([w["code"] for w in res.data["warnings"]], ["no_hub_in_range"])
        self.assertTrue(res.data["warnings"][0]["message"])

    def test_register_errors_have_stable_codes(self):
        res = self.client.post(REGISTER_STORE, self.register_body(timeZone="Mountain"), format="json")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (400, "time_zone_invalid"))
        res = self.client.post(REGISTER_STORE, self.register_body(address=self.store.address), format="json")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (409, "address_in_use"))

    def test_register_rejects_a_badly_formed_body(self):
        body = self.register_body(openingHours=[{"dayOfWeek": 0, "openTime": "nine", "closeTime": "17:00"}])
        res = self.client.post(REGISTER_STORE, body, format="json")
        self.assertEqual(res.status_code, 400)
        body = self.register_body()
        del body["publicKey"]
        self.assertEqual(self.client.post(REGISTER_STORE, body, format="json").status_code, 400)

    def test_register_is_super_admin_only(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post(REGISTER_STORE, self.register_body(), format="json").status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(REGISTER_STORE, self.register_body(), format="json").status_code, 401)

    # --- RegisterSupplyHub -----------------------------------------------------------
    def test_register_hub_returns_the_hub_and_the_stores_it_cannot_reach(self):
        region_b = Region.objects.create(name="B")
        far = make_store("Miami Beach", region_b, lat="25.761", lng="-80.192")
        body = {
            "name": "Region B Hub",
            "regionId": str(region_b.id),
            "address": "9 Freight Way, Ogden",
            "latitude": 41.19,
            "longitude": -112.0,
            "timeZone": "America/Denver",
            "publicKey": make_public_key(),
        }
        res = self.client.post(REGISTER_HUB, body, format="json")
        self.assertEqual(res.status_code, 201, res.data)
        hub = res.data["hub"]
        self.assertEqual(
            {k: hub[k] for k in ("name", "regionId", "address", "latitude", "longitude", "timeZone", "isActive")},
            {
                "name": "Region B Hub",
                "regionId": str(region_b.id),
                "address": "9 Freight Way, Ogden",
                "latitude": 41.19,
                "longitude": -112.0,
                "timeZone": "America/Denver",
                "isActive": True,
            },
        )
        self.assertTrue(hub["nodeId"])
        [unreachable] = res.data["unreachableStores"]
        self.assertEqual((unreachable["id"], unreachable["name"]), (str(far.id), "Miami Beach"))
        self.assertGreater(unreachable["distanceMiles"], 1000)

    def hub_body(self):
        return {
            "name": "Second C Hub",
            "regionId": str(self.world.region.id),
            "address": "1 Other Rd",
            "latitude": 41.0,
            "longitude": -111.0,
            "timeZone": "America/Denver",
            "publicKey": make_public_key(),
        }

    def test_register_hub_errors_have_stable_codes(self):
        body = self.hub_body()
        res = self.client.post(REGISTER_HUB, body, format="json")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (409, "region_has_hub"))
        del body["publicKey"]
        self.assertEqual(self.client.post(REGISTER_HUB, body, format="json").status_code, 400)

    def test_register_hub_is_super_admin_only(self):
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post(REGISTER_HUB, self.hub_body(), format="json").status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(REGISTER_HUB, self.hub_body(), format="json").status_code, 401)

    # --- UpdateStore ---------------------------------------------------------------
    def url(self, store_id=None):
        return f"/api/v1/stores/{store_id or self.store.id}/"

    def test_update_changes_only_the_fields_given(self):
        res = self.client.patch(self.url(), {"name": "Logan Central", "isActive": False}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data["store"]["name"], res.data["store"]["isActive"]), ("Logan Central", False))
        self.assertEqual(res.data["store"]["address"], self.store.address)
        self.assertEqual(len(res.data["store"]["openingHours"]), 7)
        self.assertEqual(res.data["warnings"], [])

    def test_an_admin_for_the_store_sets_its_opening_hours(self):
        self.client.force_authenticate(self.admin)
        hours = [{"dayOfWeek": 5, "openTime": "18:00", "closeTime": "02:00"}]
        res = self.client.patch(self.url(), {"openingHours": hours}, format="json")
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["store"]["openingHours"], hours)

    def test_an_admin_changing_another_field_gets_a_403(self):
        self.client.force_authenticate(self.admin)
        res = self.client.patch(self.url(), {"name": "Mine"}, format="json")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (403, "store_fields_super_admin_only"))

    def test_update_an_unknown_store_is_a_404(self):
        res = self.client.patch(self.url(uuid.uuid4()), {"name": "X"}, format="json")
        self.assertEqual((res.status_code, res.data["error"]["code"]), (404, "store_not_found"))

    def test_the_region_cannot_be_changed(self):
        other = Region.objects.create(name="A")
        res = self.client.patch(self.url(), {"regionId": str(other.id)}, format="json")
        self.assertEqual(res.status_code, 400)
        self.store.refresh_from_db()
        self.assertEqual(self.store.region, self.world.region)
