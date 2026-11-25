// AI Recommendation endpoints. One function per backend endpoint, named after the LLD function.
// Owner: Dev F (AI, Support & Notifications). Response shapes: codepop_backend/openapi.yaml or http://localhost:8000/api/docs/

import { getMenu } from './catalog'; // used only by the getDrinkTrends dummy data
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

// PLANNED ENDPOINTS: the app already calls these, but the backend doesn't serve them yet. Each one
// returns dummy data shaped like the planned response, so screens are built against the real
// contract. When the backend adds the endpoint, replace the body with its "Real version" comment;
// callers don't change.

// LLD GetDrinkTrends(StoreID, StartDate, EndDate, SortBy, Limit) (Data Analysis).
// Planned route: GET /api/v1/ai/drink-trends/. Dummy data: the store's menu, ranked in menu order.
// For guests and customers the LLD limits the result to active menu drinks with their drinkId, name,
// and rank, and requires StoreID.
// options: { startDate, endDate ('YYYY-MM-DD'), sortBy: 'orders' | 'rating', limit = 10 }
// Returns { drinks: [{ drinkId, name, rank }] }, rank 1 = most popular.
export async function getDrinkTrends(storeId, options = {}) {
  // Real version:
  //   const { startDate, endDate, sortBy = 'orders', limit = 10 } = options;
  //   return api.get('/ai/drink-trends/', { storeId, startDate, endDate, sortBy, limit });
  const { limit = 10 } = options;
  const { drinks } = await getMenu(storeId);
  return { drinks: drinks.slice(0, limit).map((drink, i) => ({ drinkId: drink.id, name: drink.name, rank: i + 1 })) };
}
