"""Routes for the `chatbot` app. The root urls.py already mounts this file under /api/v1/."""

from django.urls import path

from . import refund_views, views

urlpatterns = [
    path("chat/messages/", views.ChatMessagesView.as_view(), name="chat-messages"),
    path("chat/conversations/", views.ChatConversationsView.as_view(), name="chat-conversations"),
    path("support/tickets/", views.SupportTicketsView.as_view(), name="support-tickets"),
    path("support/tickets/<uuid:ticket_id>/", views.SupportTicketDetailView.as_view(), name="support-ticket"),
    path("support/tickets/<uuid:ticket_id>/resolve/", views.ResolveTicketView.as_view(), name="support-ticket-resolve"),
    # Refund and Remake services (Dev E): chatbot/refunds.py, remakes.py and refund_views.py
    path("refunds/requests/", refund_views.RefundRequestsView.as_view(), name="refund-requests"),
    path("refunds/requests/<uuid:order_id>/review/", refund_views.ReviewRefundView.as_view(), name="refund-review"),
    path("remakes/", refund_views.RemakeRequestsView.as_view(), name="remake-requests"),
]
