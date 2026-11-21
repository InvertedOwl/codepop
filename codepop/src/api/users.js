// User Management endpoints. One function per backend endpoint, named after the LLD function.
// Owner: Dev B (Accounts & Admin). Response shapes: codepop_backend/openapi.yaml or http://localhost:8000/api/docs/

import { api } from './client';

export const createUserAccount = (body) => api.post('/auth/register/', body, { auth: false });
export const authenticateUser = (usernameOrEmail, password) =>
  api.post('/auth/login/', { usernameOrEmail, password }, { auth: false });
export const endSession = () => api.post('/auth/logout/');
export const getAgreement = () => api.get('/auth/agreement/');
export const acceptAgreement = (version) => api.post('/auth/agreement/', { version });
export const getMe = () => api.get('/me/');
// LLD GetAccessibleInterfaces for the signed-in account. Returns { interfaces: [{ key, covers: { stores: [{ id, name }],
// region: { id, name } | null, allStores } }] }. A customer gets []. Use hooks/useAccessibleInterfaces in screens.
export const getAccessibleInterfaces = () => api.get('/me/interfaces/');
export const updateMe = (changes) => api.patch('/me/', changes);
export const getPreferences = () => api.get('/me/preferences/');
export const setPreferences = (preferences) => api.put('/me/preferences/', { preferences });
export const getFavoriteDrinks = () => api.get('/me/favorites/');
export const addFavoriteDrink = (drinkId) => api.post('/me/favorites/', { drinkId });
export const removeFavoriteDrink = (drinkId) => api.delete(`/me/favorites/${drinkId}/`);
// LLD RequestUserInfo (the user, an admin for the user's home store, or a super_admin). Returns { id, name, username,
// email, role, homeStoreId, homeStoreName, isFrozen, dateJoined, lastLogin, preferences: [{ ingredientId, preferenceType }] }.
export const requestUserInfo = (userId) => api.get(`/users/${userId}/`);
// LLD EditUser for any account the caller may change. Send only the fields to change:
// { name, username, password, email, role, preferences: [{ ingredientId, preferenceType }], storeIds, regionId,
//   notificationsOptIn, locationOptIn }. Returns the updated user (same shape as getMe()).
export const editUser = (userId, changes) => api.patch(`/users/${userId}/`, changes);
// LLD DeleteUser: anonymizes the account (yourself, an account at an admin's store, or any as super_admin).
// Resolves with nothing (204). Deleting your own account signs you out everywhere.
export const deleteUser = (userId) => api.delete(`/users/${userId}/`);
// LLD SetUserFrozen (an admin for the user's store, or a super_admin). frozen: true freezes the account and
// signs the user out everywhere; false unfreezes it. Resolves with nothing (204).
export const setUserFrozen = (userId, frozen) => api.put(`/users/${userId}/frozen/`, { frozen });
// LLD UpdateStaffAssignments (super_admin only). storeIds is the complete new list; regionId is for a
// logistics_manager. Returns { storeIds, regionId }. The staff member is signed out and signs in again.
export const updateStaffAssignments = (userId, { storeIds = [], regionId = null } = {}) =>
  api.put(`/users/${userId}/assignments/`, { storeIds, regionId });
// Saves or updates the signed-in user's 1-5 star rating of a drink from one of their orders.
// Returns { rating: { id, drinkId, orderId, rating, comment, createdAt }, ticketId: string | null }.
export const rateDrink = (drinkId, orderId, rating, comment = null) =>
  api.post('/me/ratings/', { drinkId, orderId, rating, comment });
// LLD RegisterStore (super_admin only). store: { name, regionId, address, latitude, longitude, timeZone,
// openingHours: [{ dayOfWeek: 0-6 (0 = Monday), openTime: 'HH:MM', closeTime: 'HH:MM' }], publicKey (Ed25519 PEM) }.
// The new store starts turned off. Returns { store, nearestHub: { id, name, distanceMiles } | null,
// warnings: [{ code, message }] }; code 'no_hub_in_range' means no hub is within 1,000 miles.
export const registerStore = (store) => api.post('/stores/register/', store);
// LLD UpdateStore. changes: any of { name, address, latitude, longitude, timeZone, openingHours, isActive }.
// openingHours replaces the whole week. An admin for the store may send only openingHours.
// Returns { store, warnings }. store: { id, name, regionId, address, latitude, longitude, timeZone, isActive,
// nodeId, openingHours }.
export const updateStore = (storeId, changes) => api.patch(`/stores/${storeId}/`, changes);
// LLD RegisterSupplyHub (super_admin only; one hub per region). hub: { name, regionId, address, latitude,
// longitude, timeZone, publicKey (Ed25519 PEM) }. Returns { hub: { id, name, regionId, address, latitude,
// longitude, timeZone, isActive, nodeId }, unreachableStores: [{ id, name, distanceMiles }] }: the region's
// stores more than 1,000 miles away, which this hub can't supply.
export const registerSupplyHub = (hub) => api.post('/hubs/register/', hub);
// SearchUsers (LLD addition; admins: their store, super_admin: everyone or one store). q matches part of a
// username or a whole email. Returns { users: [{ id, username, name, email, role, homeStoreId, homeStoreName,
// regionId, isFrozen, storeIds }], hasMore }. At most 50 users; hasMore means the search should be narrower.
export const searchUsers = (q = '', storeId = null) => api.get('/users/', storeId ? { q, storeId } : { q });
// LLD CreateUserAccount for a staff account (an admin adds managers to their own store; a super_admin adds any
// role). account: { name, username, email, password, role, storeIds, regionId }. Returns the new user.
export const createStaffAccount = (account) => api.post('/users/', account);
// GetStoreDirectory (LLD addition, super_admin): every store and hub, on or off. Returns { stores, hubs }, each
// [{ id, name, address, latitude, longitude, timeZone, isActive, region: { id, name }, nodeId, keyRevoked }].
export const getStoreDirectory = (q = '', regionId = null) =>
  api.get('/stores/directory/', regionId ? { q, regionId } : { q });
// LLD RevokeNodeKey (super_admin only). reason: 10-1,000 characters. newPublicKey (Ed25519 PEM) is optional; without
// it the key stays revoked until this is called again with one. Either way the store or hub is turned off, and is
// turned back on with updateStore. Returns { id, storeId, supplyHubId, keyRevokedAt, isActive }.
export const revokeNodeKey = (nodeId, reason, newPublicKey = null) =>
  api.post(`/nodes/${nodeId}/revoke-key/`, newPublicKey ? { reason, newPublicKey } : { reason });

// PLANNED ENDPOINTS: the app already calls these, but the backend doesn't serve them yet. Each one
// returns dummy data shaped like the planned response, so screens are built against the real
// contract. When the backend adds the endpoint, replace the body with its "Real version" comment;
// callers don't change.

// Proposed GetProfilePicture() for the signed-in user. Not in the LLD yet: the header mockup shows a
// profile picture, but no table or module function stores one. Add it to LowLevelDesign.md first.
// Planned route: GET /api/v1/me/picture/. Dummy data: no picture (the header shows an icon).
// Returns { picture: imageSource | null }.
export async function getProfilePicture() {
  // Real version (server returns { pictureUrl: string | null }):
  //   const { pictureUrl } = await api.get('/me/picture/');
  //   return { picture: pictureUrl ? { uri: pictureUrl } : null };
  return { picture: null };
}
