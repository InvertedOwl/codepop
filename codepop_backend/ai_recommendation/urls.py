from django.urls import path

from . import views

urlpatterns = [
    path("ai/generate-drink/", views.GenerateDrinkView.as_view(), name="ai-generate-drink"),
]
