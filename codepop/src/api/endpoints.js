// One function per backend endpoint. Names match the Low Level Design functions.
// Response shapes: see codepop_backend/openapi.yaml or http://localhost:8000/api/docs/

import { api } from './client';

// ---- User Management --------------------------------------------------------
export const createUserAccount = (body) => api.post('/auth/register/', body, { auth: false });
export const authenticateUser = (usernameOrEmail, password) =>
  api.post('/auth/login/', { usernameOrEmail, password }, { auth: false });
export const endSession = () => api.post('/auth/logout/');
export const getAgreement = () => api.get('/auth/agreement/');
export const acceptAgreement = (version) => api.post('/auth/agreement/', { version });
export const getMe = () => api.get('/me/');
export const updateMe = (changes) => api.patch('/me/', changes);
export const getPreferences = () => api.get('/me/preferences/');
export const setPreferences = (preferences) => api.put('/me/preferences/', { preferences });
export const getFavoriteDrinks = () => api.get('/me/favorites/');
export const addFavoriteDrink = (drinkId) => api.post('/me/favorites/', { drinkId });
export const removeFavoriteDrink = (drinkId) => api.delete(`/me/favorites/${drinkId}/`);

// ---- Soda Catalog -----------------------------------------------------------
// drinkIds (optional): look up these drinks (menu or custom) instead of the whole menu.
export const getMenu = (storeId, drinkIds) =>
  api.get('/catalog/menu/', { storeId, drinkIds: drinkIds && drinkIds.length ? drinkIds.join(',') : undefined });
export const getIngredients = (storeId) => api.get('/catalog/ingredients/', { storeId });
export const createCustomDrink = (drink) => api.post('/catalog/drinks/', drink);

// ---- AI Recommendation ------------------------------------------------------
export const generateDrink = (storeId, size = 'medium', iceLevel = 'medium') =>
  api.post('/ai/generate-drink/', { storeId, size, iceLevel });

// ---- Order Management -------------------------------------------------------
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
