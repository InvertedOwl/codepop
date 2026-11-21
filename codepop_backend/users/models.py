"""User Management Module tables (LLD > Database tables > Accounts and Locations,
plus preference and favoriteDrink from Drinks and Preferences)."""

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import Q
from django.utils import timezone

from common.encryption import EncryptedTextField, email_hash
from common.models import SyncedModel

from . import roles

LAT = {"max_digits": 9, "decimal_places": 6}


class Region(SyncedModel):
    name = models.CharField(max_length=2, unique=True)  # "A".."G"

    class Meta:
        db_table = "region"
        ordering = ["name"]

    def __str__(self):
        return f"Region {self.name}"


class Store(SyncedModel):
    name = models.CharField(max_length=100, unique=True)
    region = models.ForeignKey(Region, on_delete=models.PROTECT, related_name="stores")
    address = models.TextField()
    time_zone = models.CharField(max_length=64)  # IANA name, e.g. America/Denver
    latitude = models.DecimalField(**LAT)
    longitude = models.DecimalField(**LAT)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "store"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(condition=Q(latitude__gte=-90, latitude__lte=90), name="store_latitude_range"),
            models.CheckConstraint(condition=Q(longitude__gte=-180, longitude__lte=180), name="store_longitude_range"),
        ]

    def __str__(self):
        return self.name


class StoreHours(SyncedModel):
    """One row per store per weekday, in the store's local time. No row = closed that day."""

    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="hours")
    day_of_week = models.SmallIntegerField()  # 0 = Monday ... 6 = Sunday
    open_time = models.TimeField()
    close_time = models.TimeField()  # earlier than open_time = closes after midnight

    deterministic_id_fields = ("store_id", "day_of_week")

    class Meta:
        db_table = "storeHours"
        constraints = [
            models.UniqueConstraint(fields=["store", "day_of_week"], name="store_hours_one_row_per_day"),
            models.CheckConstraint(condition=Q(day_of_week__gte=0, day_of_week__lte=6), name="store_hours_day_range"),
            models.CheckConstraint(condition=~Q(open_time=models.F("close_time")), name="store_hours_open_ne_close"),
        ]


class SupplyHub(SyncedModel):
    name = models.CharField(max_length=100, unique=True)
    region = models.OneToOneField(Region, on_delete=models.PROTECT, related_name="supply_hub")
    address = models.TextField()
    time_zone = models.CharField(max_length=64)
    latitude = models.DecimalField(**LAT)
    longitude = models.DecimalField(**LAT)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "supplyHub"
        constraints = [
            models.CheckConstraint(condition=Q(latitude__gte=-90, latitude__lte=90), name="hub_latitude_range"),
            models.CheckConstraint(condition=Q(longitude__gte=-180, longitude__lte=180), name="hub_longitude_range"),
        ]

    def __str__(self):
        return self.name


class Node(SyncedModel):
    """One row per database node: a store or a supply hub (never both)."""

    store = models.OneToOneField(Store, on_delete=models.PROTECT, null=True, blank=True, related_name="node")
    supply_hub = models.OneToOneField(SupplyHub, on_delete=models.PROTECT, null=True, blank=True, related_name="node")
    public_key = models.TextField()  # Ed25519 PEM; checks this node's sync batches and login tokens (users.keys)
    key_revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "node"
        constraints = [
            models.CheckConstraint(
                condition=(Q(store__isnull=False) & Q(supply_hub__isnull=True))
                | (Q(store__isnull=True) & Q(supply_hub__isnull=False)),
                name="node_is_store_xor_hub",
            )
        ]

    def __str__(self):
        return f"Node {self.store or self.supply_hub}"


class UserManager(BaseUserManager):
    def create_user(self, username, password, *, name, email, home_store, role=roles.ACCOUNT_USER, **extra):
        user = self.model(username=username, name=name, role=role, home_store=home_store, **extra)
        user.set_email(email)
        user.set_password(password)
        user.save()
        return user

    def create_superuser(self, username, password, **extra):
        """`manage.py createsuperuser` support. Uses this node's store as the home store."""
        node = Node.objects.select_related("store").get(id=settings.NODE_ID)
        extra.setdefault("name", username)
        extra.setdefault("email", f"{username}@codepop.test")
        return self.create_user(username, password, home_store=node.store, role=roles.SUPER_ADMIN, **extra)


class User(SyncedModel, AbstractBaseUser):
    """LLD userTable. Personal data is encrypted; users are anonymized, never deleted."""

    username = models.CharField(max_length=150, unique=True)
    name = EncryptedTextField(null=True, blank=True)
    email = EncryptedTextField(null=True, blank=True)
    email_hash = models.CharField(max_length=64, unique=True, null=True, blank=True)
    email_confirmed_at = models.DateTimeField(null=True, blank=True)
    # AbstractBaseUser provides `password` (the LLD's passwordHash) and `last_login`.
    role = models.CharField(max_length=18, choices=roles.ROLE_CHOICES, default=roles.ACCOUNT_USER)
    region = models.ForeignKey(Region, on_delete=models.PROTECT, null=True, blank=True, related_name="+")
    home_store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="+")
    is_frozen = models.BooleanField(default=False)
    tokens_valid_after = models.DateTimeField(default=timezone.now)
    agreement_version = models.CharField(max_length=16, null=True, blank=True)
    agreement_accepted_at = models.DateTimeField(null=True, blank=True)
    notifications_opt_in = models.BooleanField(default=False)
    location_opt_in = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    deleted_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "username"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        db_table = "userTable"
        constraints = [
            models.CheckConstraint(
                condition=Q(role=roles.LOGISTICS_MANAGER, region__isnull=False)
                | (~Q(role=roles.LOGISTICS_MANAGER) & Q(region__isnull=True)),
                name="user_region_only_for_logistics_manager",
            ),
            models.CheckConstraint(
                condition=(Q(deleted_at__isnull=True) & Q(email__isnull=False))
                | (Q(deleted_at__isnull=False) & Q(email__isnull=True)),
                name="user_email_null_iff_deleted",
            ),
            models.CheckConstraint(
                condition=(Q(deleted_at__isnull=True) & Q(email_hash__isnull=False))
                | (Q(deleted_at__isnull=False) & Q(email_hash__isnull=True)),
                name="user_email_hash_null_iff_deleted",
            ),
            models.CheckConstraint(
                condition=(Q(deleted_at__isnull=True) & Q(name__isnull=False))
                | (Q(deleted_at__isnull=False) & Q(name__isnull=True)),
                name="user_name_null_iff_deleted",
            ),
            models.CheckConstraint(
                condition=(Q(agreement_version__isnull=True) & Q(agreement_accepted_at__isnull=True))
                | (Q(agreement_version__isnull=False) & Q(agreement_accepted_at__isnull=False)),
                name="user_agreement_fields_together",
            ),
            models.CheckConstraint(condition=Q(role__in=[r for r, _ in roles.ROLE_CHOICES]), name="user_role_valid"),
        ]

    def __str__(self):
        return self.username

    # --- helpers -----------------------------------------------------------
    def set_email(self, email: str) -> None:
        """Set the email and its lookup hash. Clears confirmation (LLD emailConfirmedAt)."""
        self.email = email.strip()
        self.email_hash = email_hash(email)
        self.email_confirmed_at = None

    @property
    def is_active(self):  # used by Django auth and admin
        return self.deleted_at is None and not self.is_frozen

    @property
    def is_staff(self):  # Django admin access
        return self.role in (roles.ADMIN, roles.SUPER_ADMIN)

    @property
    def is_superuser(self):
        return self.role == roles.SUPER_ADMIN

    def has_perm(self, perm, obj=None):
        return self.is_active and self.is_superuser

    def has_module_perms(self, app_label):
        return self.is_active and self.is_superuser

    @property
    def agreement_required(self) -> bool:
        return self.agreement_version != settings.ACCOUNT_AGREEMENT_VERSION


class RevokedToken(SyncedModel):
    """Login tokens signed out with EndSession(). Checked on every request."""

    token_id = models.UUIDField(unique=True)  # the JWT's jti
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="+")
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "revokedToken"


class StaffAssignment(SyncedModel):
    """Which stores a manager, admin, or repair_staff account covers."""

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="staff_assignments")
    store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="staff_assignments")

    deterministic_id_fields = ("user_id", "store_id")

    class Meta:
        db_table = "staffAssignment"
        constraints = [models.UniqueConstraint(fields=["user", "store"], name="staff_assignment_unique")]


class Preference(SyncedModel):
    LIKE, DISLIKE = "like", "dislike"
    TYPE_CHOICES = [(LIKE, "Like"), (DISLIKE, "Dislike")]

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="preferences")
    ingredient = models.ForeignKey("catalog.Ingredient", on_delete=models.PROTECT, related_name="+")
    preference_type = models.CharField(max_length=7, choices=TYPE_CHOICES)

    deterministic_id_fields = ("user_id", "ingredient_id")

    class Meta:
        db_table = "preference"
        constraints = [
            models.UniqueConstraint(fields=["user", "ingredient"], name="preference_unique"),
            models.CheckConstraint(condition=Q(preference_type__in=["like", "dislike"]), name="preference_type_valid"),
        ]


class FavoriteDrink(SyncedModel):
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="favorites")
    drink = models.ForeignKey("catalog.Drink", on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)

    deterministic_id_fields = ("user_id", "drink_id")

    class Meta:
        db_table = "favoriteDrink"
        constraints = [models.UniqueConstraint(fields=["user", "drink"], name="favorite_drink_unique")]


class Rating(SyncedModel):
    """LLD rating: a user's 1-5 star rating of a drink they ordered, at most one per drink."""

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="ratings")
    drink = models.ForeignKey("catalog.Drink", on_delete=models.PROTECT, related_name="+")
    # The order is store-local data on another node, so no database FK (LLD Conventions).
    # RateDrink checks that the order belongs to the user and contains the drink.
    order_id = models.UUIDField()
    rating = models.SmallIntegerField()
    comment = models.TextField(null=True, blank=True)  # set to null when the user is deleted
    created_at = models.DateTimeField(default=timezone.now)

    deterministic_id_fields = ("user_id", "drink_id")

    class Meta:
        db_table = "rating"
        constraints = [
            models.UniqueConstraint(fields=["user", "drink"], name="rating_one_per_user_drink"),
            models.CheckConstraint(condition=Q(rating__gte=1, rating__lte=5), name="rating_1_to_5"),
        ]
