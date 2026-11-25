"""AI Chatbot Module tables (LLD > Database tables > Support and Notifications). Owned by Dev F.

Every conversation, complaint, refund request and remake request is a SupportTicket, and each
message in it is a ChatMessage.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from common.models import SyncedModel

TICKET_TYPES = ("complaint", "refund_request", "remake_request", "other")
TICKET_STATUSES = ("open", "escalated", "resolved")
SENDERS = ("user", "ai", "staff")


class SupportTicket(SyncedModel):
    """LLD supportTicket: one support conversation or complaint.

    A resolved ticket with no resolved_by was resolved automatically (e.g. by RequestRemake).
    """

    COMPLAINT, REFUND_REQUEST, REMAKE_REQUEST, OTHER = TICKET_TYPES
    OPEN, ESCALATED, RESOLVED = TICKET_STATUSES
    TYPES = [(t, t.replace("_", " ").capitalize()) for t in TICKET_TYPES]
    STATUSES = [(s, s.capitalize()) for s in TICKET_STATUSES]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="support_tickets"
    )
    store = models.ForeignKey(
        "users.Store", on_delete=models.PROTECT, null=True, blank=True, related_name="support_tickets"
    )
    # A ticket can be opened at another store than the one that owns the order, so no database FK
    # (LLD Conventions). The application checks the order when the ticket is created.
    order_id = models.UUIDField(null=True, blank=True)
    rating = models.OneToOneField(
        "users.Rating", on_delete=models.SET_NULL, null=True, blank=True, related_name="support_ticket"
    )
    type = models.CharField(max_length=14, choices=TYPES)
    status = models.CharField(max_length=9, choices=STATUSES, default=OPEN)
    # RESTRICT, not SET NULL: a staff-resolved ticket must never look automatically resolved (LLD).
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(default=timezone.now)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "supportTicket"
        indexes = [models.Index(fields=["store", "status"], name="ticket_store_status_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(type__in=TICKET_TYPES), name="ticket_type_valid"),
            models.CheckConstraint(condition=Q(status__in=TICKET_STATUSES), name="ticket_status_valid"),
            models.CheckConstraint(
                condition=(Q(status="resolved") & Q(resolved_at__isnull=False))
                | (~Q(status="resolved") & Q(resolved_at__isnull=True)),
                name="ticket_resolved_at_iff_resolved",
            ),
            models.CheckConstraint(
                condition=Q(status="resolved") | Q(resolved_by__isnull=True),
                name="ticket_resolver_only_when_resolved",
            ),
        ]

    def __str__(self):
        return f"{self.type} ticket ({self.status})"


class ChatMessage(SyncedModel):
    """LLD chatMessage: one message in a SupportTicket, from the user, the AI, or a staff member."""

    USER, AI, STAFF = SENDERS
    SENDER_CHOICES = [(s, s.upper() if s == "ai" else s.capitalize()) for s in SENDERS]

    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name="messages")
    sender = models.CharField(max_length=5, choices=SENDER_CHOICES)
    # RESTRICT, not SET NULL, since SET NULL would break the CHECK below (LLD).
    sender_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    message = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "chatMessage"
        indexes = [models.Index(fields=["ticket", "created_at"], name="chat_msg_ticket_created_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(sender__in=SENDERS), name="chat_message_sender_valid"),
            models.CheckConstraint(
                condition=(Q(sender="staff") & Q(sender_user__isnull=False))
                | (~Q(sender="staff") & Q(sender_user__isnull=True)),
                name="chat_message_staff_has_sender_user",
            ),
        ]

    def __str__(self):
        return f"{self.sender}: {self.message[:40]}"
