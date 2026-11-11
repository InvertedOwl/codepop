// Soda Catalog endpoints. One function per backend endpoint, named after the LLD function.
// Owner: Dev D (Inventory, Supply & Forecasting). Response shapes: codepop_backend/openapi.yaml or http://localhost:8000/api/docs/

import { api } from './client';

// drinkIds (optional): look up these drinks (menu or custom) instead of the whole menu.
export const getMenu = (storeId, drinkIds) =>
  api.get('/catalog/menu/', { storeId, drinkIds: drinkIds && drinkIds.length ? drinkIds.join(',') : undefined });
export const getIngredients = (storeId) => api.get('/catalog/ingredients/', { storeId });
export const createCustomDrink = (drink) => api.post('/catalog/drinks/', drink);
