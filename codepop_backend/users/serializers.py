"""Request/response shapes for User Management. JSON field names follow the LLD (camelCase)."""

from rest_framework import serializers


class PreferenceInSerializer(serializers.Serializer):
    ingredientId = serializers.UUIDField()
    preferenceType = serializers.ChoiceField(choices=["like", "dislike"])


class RegisterSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    agreementVersion = serializers.CharField(max_length=16)
    preferences = PreferenceInSerializer(many=True, required=False, default=list)


class LoginSerializer(serializers.Serializer):
    usernameOrEmail = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False)


class AgreementSerializer(serializers.Serializer):
    version = serializers.CharField(max_length=16)


class ProfileUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    homeStoreId = serializers.UUIDField(required=False)
    locationOptIn = serializers.BooleanField(required=False)
    notificationsOptIn = serializers.BooleanField(required=False)


class EditUserSerializer(serializers.Serializer):
    """LLD EditUser: every field is optional; only the ones sent are changed."""

    name = serializers.CharField(required=False, allow_blank=True)  # 1-150 is checked by the service
    username = serializers.CharField(max_length=150, required=False)
    password = serializers.CharField(required=False, write_only=True, trim_whitespace=False)
    email = serializers.EmailField(required=False)
    role = serializers.CharField(required=False)  # checked by the service (stable error code)
    preferences = PreferenceInSerializer(many=True, required=False)
    storeIds = serializers.ListField(child=serializers.UUIDField(), required=False)
    regionId = serializers.UUIDField(required=False)
    notificationsOptIn = serializers.BooleanField(required=False)
    locationOptIn = serializers.BooleanField(required=False)


class StaffAssignmentsSerializer(serializers.Serializer):
    """LLD UpdateStaffAssignments: the complete new list of stores, or the new region."""

    storeIds = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    regionId = serializers.UUIDField(required=False, allow_null=True, default=None)


class SetUserFrozenSerializer(serializers.Serializer):
    """LLD SetUserFrozen: true to freeze, false to unfreeze."""

    frozen = serializers.BooleanField()


class PreferencesSerializer(serializers.Serializer):
    preferences = PreferenceInSerializer(many=True)


class FavoriteSerializer(serializers.Serializer):
    drinkId = serializers.UUIDField()


class RateDrinkSerializer(serializers.Serializer):
    drinkId = serializers.UUIDField()
    orderId = serializers.UUIDField()
    rating = serializers.IntegerField()  # 1-5 is checked by the service (stable error code)
    comment = serializers.CharField(required=False, allow_null=True, allow_blank=True, trim_whitespace=False)


def user_to_dict(user):
    return {
        "id": user.id,
        "username": user.username,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "homeStoreId": user.home_store_id,
        "homeStoreName": user.home_store.name,
        "regionId": user.region_id,
        "locationOptIn": user.location_opt_in,
        "notificationsOptIn": user.notifications_opt_in,
        "agreementVersion": user.agreement_version,
        "dateJoined": user.date_joined,
    }


def preference_to_dict(pref):
    return {
        "ingredientId": pref.ingredient_id,
        "name": pref.ingredient.name,
        "category": pref.ingredient.category,
        "preferenceType": pref.preference_type,
    }


def rating_to_dict(rating):
    return {
        "id": rating.id,
        "drinkId": rating.drink_id,
        "orderId": rating.order_id,
        "rating": rating.rating,
        "comment": rating.comment,
        "createdAt": rating.created_at,
    }
