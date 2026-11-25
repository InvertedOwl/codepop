// AI Chatbot endpoints: the customer chat and support tickets for staff. One function per backend endpoint, named
// after the LLD function. Owner: Dev F (AI, Support & Notifications). Response shapes: http://localhost:8000/api/docs/

import { api } from './client';

// LLD SendChatMessage. Leave ticketId out to start a conversation; give orderId (and, for guests, pickupCode) when
// it is about an order. At most 10 messages a minute.
// Returns { ticket, message, reply, replyPending, suggestedAction: 'refund' | 'remake' | null }. When replyPending
// is true the chatbot is still answering: poll getChatConversation for the reply.
export const sendChatMessage = (message, { ticketId, orderId, pickupCode } = {}) =>
  api.post('/chat/messages/', { message, ticketId, orderId, pickupCode });

// LLD GetChatConversation. With ticketId: { ticket: { ..., refundStatus, messages: [{ id, sender, senderLabel,
// message, createdAt }] } }. Without it: { tickets: [{ ..., latestMessage }], unreachableStoreIds }.
// Guests pass the orderId and pickupCode of the order the conversations are about.
export const getChatConversation = ({ ticketId, orderId, pickupCode } = {}) =>
  api.post('/chat/conversations/', { ticketId, orderId, pickupCode });

// LLD GetSupportTickets (managers and admins for the store, super admins). Escalated first, then oldest first.
// options: { storeId, types: ['complaint', ...], statuses: ['open', 'escalated', 'resolved'] (default: open and
// escalated), startDate, endDate ('YYYY-MM-DD') }
// Returns { tickets: [{ id, type, status, storeId, orderId, ratingId, ratingStars, username, resolvedByUserId,
// createdAt, resolvedAt, latestMessage: { sender, message, createdAt } | null }] }.
export const getSupportTickets = ({ storeId, types, statuses, startDate, endDate } = {}) =>
  api.get('/support/tickets/', {
    storeId,
    types: types && types.length ? types.join(',') : undefined,
    statuses: statuses && statuses.length ? statuses.join(',') : undefined,
    startDate,
    endDate,
  });

// LLD GetSupportTickets(TicketID): one ticket with every message. Returns { ticket: { ..., messages: [...] } }.
export const getSupportTicket = (ticketId) => api.get(`/support/tickets/${ticketId}/`);

// LLD ResolveSupportTicket. notes (optional, at most 1,000 characters) are sent to the customer.
// Returns { ticket }.
export const resolveSupportTicket = (ticketId, notes) => api.post(`/support/tickets/${ticketId}/resolve/`, { notes });
