"""Django admin (/admin/) for browsing data during development. Sign in as `superadmin`."""

from django.contrib import admin

from .models import FavoriteDrink, Node, Preference, Rating, Region, StaffAssignment, Store, StoreHours, SupplyHub, User


class StoreHoursInline(admin.TabularInline):
    model = StoreHours
    fields = ("day_of_week", "open_time", "close_time")
    extra = 0


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ("name", "region", "time_zone", "is_active")
    list_filter = ("region", "is_active")
    search_fields = ("name", "address")
    inlines = [StoreHoursInline]


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("username", "role", "home_store", "is_frozen", "deleted_at", "date_joined")
    list_filter = ("role", "is_frozen")
    search_fields = ("username",)
    exclude = ("password",)
    readonly_fields = ("email_hash", "last_login", "date_joined", "tokens_valid_after")


admin.site.register([Region, SupplyHub, Node, StaffAssignment, Preference, FavoriteDrink])


@admin.register(Rating)
class RatingAdmin(admin.ModelAdmin):
    list_display = ("user", "drink", "rating", "order_id", "created_at")
    list_filter = ("rating",)
