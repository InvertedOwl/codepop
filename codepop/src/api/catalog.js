// Soda Catalog endpoints. One function per backend endpoint, named after the LLD function.
// Owner: Dev D (Inventory, Supply & Forecasting). Response shapes: codepop_backend/openapi.yaml or http://localhost:8000/api/docs/

import { api } from './client';

// drinkIds (optional): look up these drinks (menu or custom) instead of the whole menu.
export const getMenu = (storeId, drinkIds) =>
  api.get('/catalog/menu/', { storeId, drinkIds: drinkIds && drinkIds.length ? drinkIds.join(',') : undefined });
export const getIngredients = (storeId) => api.get('/catalog/ingredients/', { storeId });
export const createCustomDrink = (drink) => api.post('/catalog/drinks/', drink);

// PLANNED ENDPOINTS: the app already calls these, but the backend doesn't serve them yet. Each one
// returns dummy data shaped like the planned response, so screens are built against the real
// contract. When the backend adds the endpoint, replace the body with its "Real version" comment;
// callers don't change.

const PLACEHOLDER_DRINK_IMAGE = require('../../assets/temp-carousel-drink.png');

// Proposed GetDrinkImages(DrinkIDs). Not in the LLD yet: the LLD Home and Cart pages show a "drink
// image", but no table or module function stores one. Add it to LowLevelDesign.md first.
// Planned route: GET /api/v1/catalog/drink-images/?drinkIds=a,b. Dummy data: one placeholder photo
// for every drink.
// Returns { images: { [drinkId]: imageSource } }, where each value can go straight into
// <Image source={...}>. Drinks without a photo are left out.
export async function getDrinkImages(drinkIds) {
  // Real version (server returns { images: { [drinkId]: url } }):
  //   const { images } = await api.get('/catalog/drink-images/', { drinkIds: drinkIds.join(',') });
  //   return { images: Object.fromEntries(Object.entries(images).map(([id, url]) => [id, { uri: url }])) };
  return { images: Object.fromEntries(drinkIds.map((id) => [id, PLACEHOLDER_DRINK_IMAGE])) };
}
