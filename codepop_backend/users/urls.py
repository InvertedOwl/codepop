from django.urls import path

from . import views

urlpatterns = [
    path("auth/register/", views.RegisterView.as_view(), name="auth-register"),
    path("auth/login/", views.LoginView.as_view(), name="auth-login"),
    path("auth/logout/", views.LogoutView.as_view(), name="auth-logout"),
    path("auth/agreement/", views.AgreementView.as_view(), name="auth-agreement"),
    path("me/", views.MeView.as_view(), name="me"),
    path("me/interfaces/", views.AccessibleInterfacesView.as_view(), name="me-interfaces"),
    path("me/preferences/", views.PreferencesView.as_view(), name="me-preferences"),
    path("me/favorites/", views.FavoritesView.as_view(), name="me-favorites"),
    path("me/favorites/<uuid:drink_id>/", views.FavoriteDetailView.as_view(), name="me-favorite-detail"),
    path("me/ratings/", views.RatingsView.as_view(), name="me-ratings"),
    path("users/", views.UsersView.as_view(), name="users"),
    path("stores/directory/", views.StoreDirectoryView.as_view(), name="store-directory"),
    path("users/<uuid:user_id>/", views.UserDetailView.as_view(), name="user-detail"),
    path("users/<uuid:user_id>/frozen/", views.UserFrozenView.as_view(), name="user-frozen"),
    path("users/<uuid:user_id>/assignments/", views.StaffAssignmentsView.as_view(), name="user-staff-assignments"),
    # GET stores/ (nearby stores) belongs to Orders, so registering uses its own path.
    path("stores/register/", views.RegisterStoreView.as_view(), name="store-register"),
    path("stores/<uuid:store_id>/", views.StoreDetailView.as_view(), name="store-detail"),
    path("hubs/register/", views.RegisterSupplyHubView.as_view(), name="hub-register"),
    path("nodes/<uuid:node_id>/revoke-key/", views.RevokeNodeKeyView.as_view(), name="node-revoke-key"),
]
