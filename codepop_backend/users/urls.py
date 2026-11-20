from django.urls import path

from . import views

urlpatterns = [
    path("auth/register/", views.RegisterView.as_view(), name="auth-register"),
    path("auth/login/", views.LoginView.as_view(), name="auth-login"),
    path("auth/logout/", views.LogoutView.as_view(), name="auth-logout"),
    path("auth/agreement/", views.AgreementView.as_view(), name="auth-agreement"),
    path("me/", views.MeView.as_view(), name="me"),
    path("me/preferences/", views.PreferencesView.as_view(), name="me-preferences"),
    path("me/favorites/", views.FavoritesView.as_view(), name="me-favorites"),
    path("me/favorites/<uuid:drink_id>/", views.FavoriteDetailView.as_view(), name="me-favorite-detail"),
    path("me/ratings/", views.RatingsView.as_view(), name="me-ratings"),
    path("users/<uuid:user_id>/", views.UserDetailView.as_view(), name="user-detail"),
    path("users/<uuid:user_id>/frozen/", views.UserFrozenView.as_view(), name="user-frozen"),
    path("users/<uuid:user_id>/assignments/", views.StaffAssignmentsView.as_view(), name="user-staff-assignments"),
]
