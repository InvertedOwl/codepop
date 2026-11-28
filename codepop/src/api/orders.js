// Order Management endpoints. One function per backend endpoint, named after the LLD function.
// Owner: Dev C (Orders, Pickup & Revenue). Response shapes: codepop_backend/openapi.yaml or http://localhost:8000/api/docs/

import { api } from './client';

export const getNearbyStores = (latitude, longitude, limit = 10) =>
  api.get('/stores/', latitude == null ? { limit } : { latitude, longitude, limit });
export const createOrder = (body) => api.post('/orders/', body);
export const getOrderInfo = (orderId, pickupCode) => api.get(`/orders/${orderId}/`, { pickupCode });
export const updateOrder = (orderId, changes) => api.patch(`/orders/${orderId}/`, changes);
export const getMyOrders = () => api.get('/me/orders/');
export const reportUserLocation = (orderId, latitude, longitude, pickupCode) =>
  api.post(`/orders/${orderId}/location/`, pickupCode ? { latitude, longitude, pickupCode } : { latitude, longitude });
export const startCardPayment = (orderId, pickupCode) =>
  api.post(`/orders/${orderId}/payments/`, pickupCode ? { pickupCode } : {});
export const confirmCardPayment = (processorPaymentId) => api.post('/payments/confirm/', { processorPaymentId });

// Manager dashboard (GetStoreOrders, GetOrderStats, GetRevenueReport, GetStoreExpenses, AddStoreExpense).
// `statuses` is a list; the backend takes it comma-separated.
export const getStoreOrders = (storeId, { statuses, ...query } = {}) =>
  api.get(`/stores/${storeId}/orders/`, { ...query, statuses: statuses?.join(',') });
export const getOrderStats = (query) => api.get('/order-stats/', query);
export const getRevenueReport = (query) => api.get('/revenue/', query);
export const getStoreExpenses = (storeId, query) => api.get(`/stores/${storeId}/expenses/`, query);
export const addStoreExpense = (storeId, expense) => api.post(`/stores/${storeId}/expenses/`, expense);

// Pickup cooler. A manager sets the device up once (the token is kept on the device); the cooler then checks codes
// with that token and no user login (VerifyPickupCode, called by "the store system").
export const issuePickupDevice = (storeId) => api.post(`/stores/${storeId}/pickup-devices/`);
export const verifyPickupCode = (storeId, pickupCode, deviceToken) =>
  api.post(`/stores/${storeId}/pickup/`, { pickupCode, deviceToken }, { auth: false });

// Development only: plays the customer on the fake checkout screen (PAYMENT_PROVIDER=fake).
export const simulateFakePayment = (processorPaymentId, outcome) =>
  api.post(`/dev/fake-payments/${processorPaymentId}/`, { outcome });
