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


class PreferencesSerializer(serializers.Serializer):
    preferences = PreferenceInSerializer(many=True)


class FavoriteSerializer(serializers.Serializer):
    drinkId = serializers.UUIDField()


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
