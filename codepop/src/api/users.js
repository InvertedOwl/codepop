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
