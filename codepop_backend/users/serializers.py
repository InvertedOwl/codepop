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


class OpeningHoursSerializer(serializers.Serializer):
    """One day of a store's week. Times are the store's local time, "HH:MM"."""

    dayOfWeek = serializers.IntegerField()  # 0-6 and duplicates are checked by the service
    openTime = serializers.TimeField(input_formats=["%H:%M", "%H:%M:%S"])
    closeTime = serializers.TimeField(input_formats=["%H:%M", "%H:%M:%S"])


def opening_hours_in(hours):
    """OpeningHoursSerializer data -> the service's [{day_of_week, open_time, close_time}]."""
    return [{"day_of_week": h["dayOfWeek"], "open_time": h["openTime"], "close_time": h["closeTime"]} for h in hours]


class RegisterStoreSerializer(serializers.Serializer):
    """LLD RegisterStore. Names, addresses and time zones are checked by the service (stable error codes)."""

    name = serializers.CharField(allow_blank=True)
    regionId = serializers.UUIDField()
    address = serializers.CharField(allow_blank=True)
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()
    timeZone = serializers.CharField(allow_blank=True)
    openingHours = OpeningHoursSerializer(many=True)
    publicKey = serializers.CharField(allow_blank=True, trim_whitespace=False)


class RegisterSupplyHubSerializer(serializers.Serializer):
    """LLD RegisterSupplyHub. The same checks as RegisterStore are made by the service."""

    name = serializers.CharField(allow_blank=True)
    regionId = serializers.UUIDField()
    address = serializers.CharField(allow_blank=True)
    latitude = serializers.FloatField()
    longitude = serializers.FloatField()
    timeZone = serializers.CharField(allow_blank=True)
    publicKey = serializers.CharField(allow_blank=True, trim_whitespace=False)


class UpdateStoreSerializer(serializers.Serializer):
    """LLD UpdateStore: every field is optional. A store's region can't be changed, so any field not listed
    here (regionId included) is refused rather than ignored."""

    name = serializers.CharField(required=False, allow_blank=True)
    address = serializers.CharField(required=False, allow_blank=True)
    latitude = serializers.FloatField(required=False)
    longitude = serializers.FloatField(required=False)
    timeZone = serializers.CharField(required=False, allow_blank=True)
    openingHours = OpeningHoursSerializer(many=True, required=False)
    isActive = serializers.BooleanField(required=False)

    def validate(self, attrs):
        unknown = sorted(set(self.initial_data) - set(self.fields))
        if unknown:
            raise serializers.ValidationError({name: "This field can't be changed." for name in unknown})
        return attrs


def store_to_dict(store):
    node = getattr(store, "node", None)
    return {
        "id": str(store.id),
        "name": store.name,
        "regionId": str(store.region_id),
        "address": store.address,
        "latitude": float(store.latitude),
        "longitude": float(store.longitude),
        "timeZone": store.time_zone,
        "isActive": store.is_active,
        "nodeId": str(node.id) if node else None,
        "openingHours": [
            {"dayOfWeek": h.day_of_week, "openTime": f"{h.open_time:%H:%M}", "closeTime": f"{h.close_time:%H:%M}"}
            for h in store.hours.order_by("day_of_week")
        ],
    }


def hub_to_dict(hub):
    node = getattr(hub, "node", None)
    return {
        "id": str(hub.id),
        "name": hub.name,
        "regionId": str(hub.region_id),
        "address": hub.address,
        "latitude": float(hub.latitude),
        "longitude": float(hub.longitude),
        "timeZone": hub.time_zone,
        "isActive": hub.is_active,
        "nodeId": str(node.id) if node else None,
    }


def hub_distance_to_dict(hub, miles):
    if hub is None:
        return None
    return {"id": str(hub.id), "name": hub.name, "distanceMiles": miles}


class RevokeNodeKeySerializer(serializers.Serializer):
    """LLD RevokeNodeKey. The reason's length and the key are checked by the service (stable error codes)."""

    reason = serializers.CharField(allow_blank=True)
    newPublicKey = serializers.CharField(required=False, allow_null=True, trim_whitespace=False)


def node_to_dict(node):
    place = node.store or node.supply_hub
    return {
        "id": str(node.id),
        "storeId": str(node.store_id) if node.store_id else None,
        "supplyHubId": str(node.supply_hub_id) if node.supply_hub_id else None,
        "keyRevokedAt": node.key_revoked_at,
        "isActive": place.is_active,
    }


class SearchUsersSerializer(serializers.Serializer):
    """SearchUsers query string: ?q=<part of a username, or a whole email>&storeId=<uuid>."""

    q = serializers.CharField(required=False, allow_blank=True, default="", max_length=254)
    storeId = serializers.UUIDField(required=False, allow_null=True, default=None)


class CreateStaffAccountSerializer(serializers.Serializer):
    """LLD CreateUserAccount for a staff account, made by a signed-in admin or super_admin."""

    name = serializers.CharField(max_length=150)
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    role = serializers.CharField()  # checked by the service (stable error code)
    storeIds = serializers.ListField(child=serializers.UUIDField(), required=False, default=list)
    regionId = serializers.UUIDField(required=False, allow_null=True, default=None)


class StoreDirectorySerializer(serializers.Serializer):
    """GetStoreDirectory query string: ?q=<part of a name or address>&regionId=<uuid>."""

    q = serializers.CharField(required=False, allow_blank=True, default="", max_length=200)
    regionId = serializers.UUIDField(required=False, allow_null=True, default=None)


def user_info_to_dict(user):
    """LLD RequestUserInfo's answer. Never includes the password hash or emailHash."""
    return {
        "id": str(user.id),
        "name": user.name,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "homeStoreId": str(user.home_store_id),
        "homeStoreName": user.home_store.name,
        "isFrozen": user.is_frozen,
        "dateJoined": user.date_joined,
        "lastLogin": user.last_login,
        "preferences": [
            {"ingredientId": str(p.ingredient_id), "preferenceType": p.preference_type}
            for p in user.preferences.order_by("ingredient__name")
        ],
    }


def account_to_dict(user):
    """One SearchUsers result: the profile plus what an admin needs to manage the account."""
    return {
        "id": str(user.id),
        "username": user.username,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "homeStoreId": str(user.home_store_id),
        "homeStoreName": user.home_store.name,
        "regionId": str(user.region_id) if user.region_id else None,
        "isFrozen": user.is_frozen,
        "storeIds": sorted(str(a.store_id) for a in user.staff_assignments.all()),  # prefetched by search_users
    }


def directory_entry_to_dict(place):
    """One store or hub in GetStoreDirectory."""
    node = getattr(place, "node", None)
    entry = {
        "id": str(place.id),
        "name": place.name,
        "address": place.address,
        "latitude": float(place.latitude),
        "longitude": float(place.longitude),
        "timeZone": place.time_zone,
        "isActive": place.is_active,
        "region": {"id": str(place.region_id), "name": place.region.name},
        "nodeId": str(node.id) if node else None,
        "keyRevoked": bool(node and node.key_revoked_at),
    }
    return entry


def interface_to_dict(interface):
    """One GetAccessibleInterfaces entry, with ids as text."""
    covers = interface["covers"]
    region = covers["region"]
    return {
        "key": interface["key"],
        "covers": {
            "stores": [{"id": str(store["id"]), "name": store["name"]} for store in covers["stores"]],
            "region": {"id": str(region["id"]), "name": region["name"]} if region else None,
            "allStores": covers["allStores"],
        },
    }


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
