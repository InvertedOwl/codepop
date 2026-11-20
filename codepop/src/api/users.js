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
export const updateMe = (changes) => api.patch('/me/', changes);
export const getPreferences = () => api.get('/me/preferences/');
export const setPreferences = (preferences) => api.put('/me/preferences/', { preferences });
export const getFavoriteDrinks = () => api.get('/me/favorites/');
export const addFavoriteDrink = (drinkId) => api.post('/me/favorites/', { drinkId });
export const removeFavoriteDrink = (drinkId) => api.delete(`/me/favorites/${drinkId}/`);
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
