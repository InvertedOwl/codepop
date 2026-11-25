// AI Recommendation endpoints. One function per backend endpoint, named after the LLD function.
// Owner: Dev F (AI, Support & Notifications). Response shapes: codepop_backend/openapi.yaml or http://localhost:8000/api/docs/

import { api } from './client';

export const generateDrink = (storeId, size = 'medium', iceLevel = 'medium') =>
  api.post('/ai/generate-drink/', { storeId, size, iceLevel });

// LLD GetRecommendations (signed-in users only). Returns { drinks: [GetMenu entry + reason] }, best first.
// An empty list means nothing to recommend, not an error.
export const getRecommendations = (storeId, limit = 5) => api.get('/ai/recommendations/', { storeId, limit });

// LLD GetPopularIngredients (managers, admins, logistics managers, super admins). Leave storeId out for
// every store the caller can see. Dates are 'YYYY-MM-DD'. Returns { ingredients: [{ ingredientId, name,
// category, rank, totalUsed, unit, orderCount, shareOfOrders, previousOrderCount, orderCountChange }] }.
export const getPopularIngredients = (startDate, endDate, { storeId, category, limit = 10 } = {}) =>
  api.get('/ai/popular-ingredients/', { storeId, startDate, endDate, category, limit });

// LLD GetDrinkTrends(StoreID, StartDate, EndDate, SortBy, Limit) (Data Analysis).
// options: { startDate, endDate ('YYYY-MM-DD', default the last 30 days), sortBy: 'orders' | 'rating' | 'revenue',
// limit = 10 }
// Guests and customers (the Home page): storeId is required, sortBy is 'orders' or 'rating', and the result is
// { drinks: [{ drinkId, name, rank }] }, rank 1 = most popular. Only drinks ordered in the dates are listed, so a
// new store returns an empty list.
// Staff for the store (leave storeId out for all their stores) also get quantity, revenue (not for logistics
// managers), averageRating and ratingCount per drink, plus summary rows for custom and AI-generated drinks.
export const getDrinkTrends = (storeId, { startDate, endDate, sortBy = 'orders', limit = 10 } = {}) =>
  api.get('/ai/drink-trends/', { storeId, startDate, endDate, sortBy, limit });
