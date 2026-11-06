"""User Management API. Thin: validate -> call users.services -> shape the response."""

from django.conf import settings
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from common.api import bearer_token, caller_of, valid

from . import serializers as s
from . import services


def _prefs(data):
    return [(p["ingredientId"], p["preferenceType"]) for p in data]


class RegisterView(APIView):
    """CreateUserAccount (self sign-up as account_user). Returns a login token too."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(request=s.RegisterSerializer, responses={201: OpenApiTypes.OBJECT})
    def post(self, request):
        data = valid(s.RegisterSerializer, request)
        user = services.create_user_account(
            None,
            name=data["name"],
            username=data["username"],
            password=data["password"],
            email=data["email"],
            agreement_version=data["agreementVersion"],
            preferences=_prefs(data["preferences"]),
        )
        _, token, agreement_required = services.authenticate_user(data["username"], data["password"])
        body = {"token": token, "agreementRequired": agreement_required, "user": s.user_to_dict(user)}
        return Response(body, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    """AuthenticateUser."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(request=s.LoginSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        data = valid(s.LoginSerializer, request)
        user, token, agreement_required = services.authenticate_user(data["usernameOrEmail"], data["password"])
        return Response(
            {
                "token": token,
                "userId": user.id,
                "role": user.role,
                "agreementRequired": agreement_required,
                "user": s.user_to_dict(user),
            }
        )


class LogoutView(APIView):
    """EndSession."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        services.end_session(caller_of(request), bearer_token(request))
        return Response({"signedOut": True})


class AgreementView(APIView):
    """GET the current agreement version (anyone); POST to accept it (AcceptAgreement)."""

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsAuthenticated()]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response({"currentVersion": settings.ACCOUNT_AGREEMENT_VERSION})

    @extend_schema(request=s.AgreementSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        data = valid(s.AgreementSerializer, request)
        user = services.accept_agreement(caller_of(request), data["version"])
        return Response(s.user_to_dict(user))


class MeView(APIView):
    """The signed-in user's profile (RequestUserInfo / EditUser for yourself)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(s.user_to_dict(services.request_user_info(caller_of(request), request.user.id)))

    @extend_schema(request=s.ProfileUpdateSerializer, responses=OpenApiTypes.OBJECT)
    def patch(self, request):
        data = valid(s.ProfileUpdateSerializer, request)
        user = services.edit_own_profile(
            caller_of(request),
            name=data.get("name"),
            home_store_id=data.get("homeStoreId"),
            location_opt_in=data.get("locationOptIn"),
            notifications_opt_in=data.get("notificationsOptIn"),
        )
        return Response(s.user_to_dict(user))


class PreferencesView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response(
            {"preferences": [s.preference_to_dict(p) for p in services.get_preferences(caller_of(request))]}
        )

    @extend_schema(request=s.PreferencesSerializer, responses=OpenApiTypes.OBJECT)
    def put(self, request):
        data = valid(s.PreferencesSerializer, request)
        prefs = services.set_preferences(caller_of(request), _prefs(data["preferences"]))
        return Response({"preferences": [s.preference_to_dict(p) for p in prefs]})


class FavoritesView(APIView):
    """GetFavoriteDrinks / AddFavoriteDrink."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request):
        return Response({"drinks": services.get_favorite_drinks(caller_of(request))})

    @extend_schema(request=s.FavoriteSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        data = valid(s.FavoriteSerializer, request)
        services.add_favorite_drink(caller_of(request), data["drinkId"])
        return Response({"drinks": services.get_favorite_drinks(caller_of(request))}, status=status.HTTP_201_CREATED)


class FavoriteDetailView(APIView):
    """RemoveFavoriteDrink."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={204: None})
    def delete(self, request, drink_id):
        services.remove_favorite_drink(caller_of(request), drink_id)
        return Response(status=status.HTTP_204_NO_CONTENT)
