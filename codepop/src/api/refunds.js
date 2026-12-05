// Refund and Remake service endpoints (LLD RequestRefund, GetRefundRequests, ReviewRefund, RequestRemake). Owner: Dev E.
// One function per backend endpoint, named after the LLD function. Response shapes: http://localhost:8000/api/docs/

import { api } from './client';

// LLD RequestRefund, for the customer who placed the order. Guests pass the order's pickupCode. ticketId is the
// chat conversation it came from, if any.
// Returns { result: 'requested', ticketId, refunds: [{ id, paymentId, amount, status }], totalRequested },
// or { result: 'remake_offered', orderStatus } when the drinks are already being made.
export const requestRefund = (orderId, reason, { pickupCode, ticketId } = {}) =>
  api.post('/refunds/requests/', { orderId, reason, pickupCode, ticketId });

// LLD GetRefundRequests (managers and admins for the store, super admins). Oldest request first.
// status: 'requested' (default), 'approved', 'denied', 'completed', or 'all'.
// Returns { requests: [{ order: { id, storeId, pickupCode, status, scheduledReadyTime, totalPrice, createdAt },
// refunds: [{ id, paymentId, amount, paymentMethod, status, createdAt }], totalRequested,
// ticket: { id, status, reason, messages } | null }] }.
export const getRefundRequests = ({ storeId, status } = {}) => api.get('/refunds/requests/', { storeId, status });

// LLD ReviewRefund. approve: true or false. notes go to the customer and are needed to deny (at most 500 characters).
// Returns { refunds: [{ id, paymentId, amount, status }], orderStatus, ticketId }.
export const reviewRefund = (orderId, approve, notes) =>
  api.post(`/refunds/requests/${orderId}/review/`, { approve, notes });

// LLD RequestRemake: a picked-up order is made again for free at the same store. Guests pass the pickupCode.
// options: { orderItemIds (default: every item), startMethod (default 'start_button'), scheduledReadyTime,
// pickupCode, ticketId }.
// Returns { result: 'created', order (as GetOrderInfo, with pickupCode), estimatedReadyTime,
// estimatedSecondsAfterStart, ticketId }, or { result: 'refund_offered', orderStatus } when the order hasn't started.
export const requestRemake = (
  orderId,
  reason,
  { orderItemIds, startMethod, scheduledReadyTime, pickupCode, ticketId } = {},
) => api.post('/remakes/', { orderId, reason, orderItemIds, startMethod, scheduledReadyTime, pickupCode, ticketId });
