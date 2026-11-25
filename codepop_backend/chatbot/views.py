"""AI Chatbot API: the customer chat (LLD SendChatMessage, GetChatConversation) and support tickets for the
manager dashboard (GetSupportTickets, ResolveSupportTicket)."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle
from rest_framework.views import APIView

from common.api import caller_of, valid

from . import serializers as s
from . import services


class ChatThrottle(SimpleRateThrottle):
    """LLD SendChatMessage: each caller (signed-in user, or IP address for guests) sends at most 10 a minute."""

    scope = "chat_messages"
    rate = "10/min"

    def get_cache_key(self, request, view):
        user = caller_of(request)
        ident = f"user:{user.pk}" if user is not None else f"ip:{self.get_ident(request)}"
        return self.cache_format % {"scope": self.scope, "ident": ident}


class ChatMessagesView(APIView):
    """SendChatMessage. Guests chat about an order by sending its orderId and pickupCode.

    When `replyPending` is true the chatbot is still answering; poll POST /chat/conversations/ for the reply."""

    permission_classes = [AllowAny]
    throttle_classes = [ChatThrottle]

    @extend_schema(request=s.SendChatMessageSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        data = valid(s.SendChatMessageSerializer, request)
        result = services.send_chat_message(
            caller_of(request),
            data["message"],
            ticket_id=data.get("ticketId"),
            order_id=data.get("orderId"),
            pickup_code=data.get("pickupCode"),
        )
        return Response(result)


class ChatConversationsView(APIView):
    """GetChatConversation: the caller's conversations, or one (ticketId) with every message.

    POST so a guest's pickup code stays out of URLs and server logs."""

    permission_classes = [AllowAny]

    @extend_schema(request=s.ChatConversationSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request):
        data = valid(s.ChatConversationSerializer, request)
        result = services.get_chat_conversation(
            caller_of(request),
            ticket_id=data.get("ticketId"),
            order_id=data.get("orderId"),
            pickup_code=data.get("pickupCode"),
        )
        return Response(result)


def _split(value):
    return [v.strip() for v in value.split(",") if v.strip()] if value else None


class SupportTicketsView(APIView):
    """GetSupportTickets. Without storeId: every store the caller covers. Escalated first, then oldest."""

    permission_classes = [IsAuthenticated]

    @extend_schema(parameters=[s.TicketsQuerySerializer], responses=OpenApiTypes.OBJECT)
    def get(self, request):
        q = valid(s.TicketsQuerySerializer, request, request.query_params)
        tickets = services.get_support_tickets(
            caller_of(request),
            store_id=q.get("storeId"),
            types=_split(q.get("types")),
            statuses=_split(q.get("statuses")),
            start_date=q.get("startDate"),
            end_date=q.get("endDate"),
        )
        return Response({"tickets": tickets})


class SupportTicketDetailView(APIView):
    """GetSupportTickets(TicketID): one ticket with every message."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OpenApiTypes.OBJECT)
    def get(self, request, ticket_id):
        (ticket,) = services.get_support_tickets(caller_of(request), ticket_id=ticket_id)
        return Response({"ticket": ticket})


class ResolveTicketView(APIView):
    """ResolveSupportTicket. Notes are sent to the customer as a staff message."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=s.ResolveTicketSerializer, responses=OpenApiTypes.OBJECT)
    def post(self, request, ticket_id):
        data = valid(s.ResolveTicketSerializer, request)
        ticket = services.resolve_support_ticket(caller_of(request), ticket_id, data.get("notes"))
        return Response({"ticket": ticket})
