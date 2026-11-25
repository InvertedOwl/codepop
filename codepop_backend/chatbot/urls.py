"""Routes for the `chatbot` app. The root urls.py already mounts this file under /api/v1/."""

from django.urls import path

from . import views

urlpatterns = [
    path("chat/messages/", views.ChatMessagesView.as_view(), name="chat-messages"),
    path("chat/conversations/", views.ChatConversationsView.as_view(), name="chat-conversations"),
    path("support/tickets/", views.SupportTicketsView.as_view(), name="support-tickets"),
    path("support/tickets/<uuid:ticket_id>/", views.SupportTicketDetailView.as_view(), name="support-ticket"),
    path("support/tickets/<uuid:ticket_id>/resolve/", views.ResolveTicketView.as_view(), name="support-ticket-resolve"),
]
