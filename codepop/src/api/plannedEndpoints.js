// PLANNED ENDPOINTS: functions the app already calls for data the backend doesn't serve yet.
// Each one returns dummy data shaped like the planned response, so the screens are built against
// the real contract. When the backend adds an endpoint: replace the function body with the call in
// its "Real version" comment, move it to its module's file (api/ai.js, api/catalog.js, api/users.js),
// and delete its row here. Screens don't change.
//
// | Function          | Planned route                                     | Design doc                         | Dummy data today                        |
// | ----------------- | ------------------------------------------------- | ---------------------------------- | --------------------------------------- |
// | getDrinkTrends    | GET /api/v1/ai/drink-trends/                      | LLD GetDrinkTrends (Data Analysis) | the store's menu, ranked in menu order  |
// | getDrinkImages    | GET /api/v1/catalog/drink-images/?drinkIds=a,b    | not in the LLD yet (*)             | one placeholder photo for every drink   |
// | getProfilePicture | GET /api/v1/me/picture/                           | not in the LLD yet (*)             | no picture (the header shows an icon)   |
//
// (*) The LLD Home and Cart pages show a "drink image", and the header mockup shows a profile
// picture, but no table or module function stores either. Add them to LowLevelDesign.md first.

import { getMenu } from './catalog';

const PLACEHOLDER_DRINK_IMAGE = require('../../assets/temp-carousel-drink.png');

// LLD GetDrinkTrends(StoreID, StartDate, EndDate, SortBy, Limit). For guests and customers the LLD
// limits the result to active menu drinks with their drinkId, name, and rank, and requires StoreID.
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

// Proposed GetDrinkImages(DrinkIDs). Returns { images: { [drinkId]: imageSource } }, where each
// value can go straight into <Image source={...}>. Drinks without a photo are left out.
export async function getDrinkImages(drinkIds) {
  // Real version (server returns { images: { [drinkId]: url } }):
  //   const { images } = await api.get('/catalog/drink-images/', { drinkIds: drinkIds.join(',') });
  //   return { images: Object.fromEntries(Object.entries(images).map(([id, url]) => [id, { uri: url }])) };
  return { images: Object.fromEntries(drinkIds.map((id) => [id, PLACEHOLDER_DRINK_IMAGE])) };
}

// Proposed GetProfilePicture() for the signed-in user. Returns { picture: imageSource | null }.
export async function getProfilePicture() {
  // Real version (server returns { pictureUrl: string | null }):
  //   const { pictureUrl } = await api.get('/me/picture/');
  //   return { picture: pictureUrl ? { uri: pictureUrl } : null };
  return { picture: null };
}
