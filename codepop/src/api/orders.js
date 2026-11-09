// Order Management endpoints. One function per backend endpoint, named after the LLD function.
// Owner: Dev C (Orders, Pickup & Revenue). Response shapes: codepop_backend/openapi.yaml or http://localhost:8000/api/docs/

import { api } from './client';

export const getNearbyStores = (latitude, longitude, limit = 10) =>
  api.get('/stores/', latitude == null ? { limit } : { latitude, longitude, limit });
export const createOrder = (body) => api.post('/orders/', body);
export const getOrderInfo = (orderId, pickupCode) => api.get(`/orders/${orderId}/`, { pickupCode });
export const updateOrder = (orderId, changes) => api.patch(`/orders/${orderId}/`, changes);
export const getMyOrders = () => api.get('/me/orders/');
export const startCardPayment = (orderId, pickupCode) =>
  api.post(`/orders/${orderId}/payments/`, pickupCode ? { pickupCode } : {});
export const confirmCardPayment = (processorPaymentId) => api.post('/payments/confirm/', { processorPaymentId });

// Development only: plays the customer on the fake checkout screen (PAYMENT_PROVIDER=fake).
export const simulateFakePayment = (processorPaymentId, outcome) =>
  api.post(`/dev/fake-payments/${processorPaymentId}/`, { outcome });
