// Notification endpoints (LLD User Management: notification functions; backend app `notifications`).
// One function per backend endpoint, named after the LLD function.
// Owner: Dev F (AI, Support & Notifications). Response shapes: http://localhost:8000/api/docs/

import { api } from './client';

// LLD GetNotifications: the signed-in user's own notifications, newest first.
// options: { unreadOnly, types: ['low_stock', ...], storeId, before (ISO time, for older pages), limit = 50 }
// Returns { notifications: [{ id, type, message, storeId, orderId, inventoryId, machineId, qrCodeId, isRead,
// createdAt }], unreadCount, unreachableStoreIds }.
export const getNotifications = ({ unreadOnly, types, storeId, before, limit = 50 } = {}) =>
  api.get('/me/notifications/', {
    unreadOnly: unreadOnly ? 'true' : undefined,
    types: types && types.length ? types.join(',') : undefined,
    storeId,
    before,
    limit,
  });

// LLD MarkNotificationRead: pass notification ids, or { all: true }.
// Returns { markedCount, unreadCount, unreachableStoreIds }.
export const markNotificationRead = ({ notificationIds, all = false } = {}) =>
  api.post('/me/notifications/read/', { notificationIds, all });

// LLD GetOrderNotifications: a guest order's notifications (e.g. "ready for pickup"), for anyone with the
// order id and pickup code. Poll at most every 15 seconds; the server rejects faster polling.
// Returns { notifications: [{ id, type, message, orderId, qrCodeId, isRead, createdAt }] }.
export const getOrderNotifications = (orderId, pickupCode, markRead = true) =>
  api.post('/notifications/order/', { orderId, pickupCode, markRead });

// LLD RegisterPushDevice: call after sign-in and whenever Firebase gives the device a new token.
// platform: 'ios' | 'android' | 'web'. Returns { device, notificationsOptIn }.
export const registerPushDevice = (deviceToken, platform) =>
  api.post('/me/push-devices/', { deviceToken, platform });

// LLD RemovePushDevice: call on sign-out so the device stops getting this account's notifications.
export const removePushDevice = (deviceToken) => api.delete('/me/push-devices/', { body: { deviceToken } });
