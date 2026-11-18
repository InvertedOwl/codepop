// Soda Catalog endpoints. One function per backend endpoint, named after the LLD function.
// Owner: Dev D (Inventory, Supply & Forecasting). Response shapes: codepop_backend/openapi.yaml or http://localhost:8000/api/docs/

import { api } from './client';

// drinkIds (optional): look up these drinks (menu or custom) instead of the whole menu.
export const getMenu = (storeId, drinkIds) =>
  api.get('/catalog/menu/', { storeId, drinkIds: drinkIds && drinkIds.length ? drinkIds.join(',') : undefined });
export const getIngredients = (storeId) => api.get('/catalog/ingredients/', { storeId });
export const createCustomDrink = (drink) => api.post('/catalog/drinks/', drink);

const ids = (list) => (list && list.length ? list.join(',') : undefined);

// --- Inventory service (staff) ---
// CheckInventory. Staff for the store also get quantity, thresholdLevel, isLow, lastUpdated, predictedRunOutDate.
export const checkInventory = (storeId, { ingredientIds, drinkIds } = {}) =>
  api.get(`/stores/${storeId}/inventory/`, { ingredientIds: ids(ingredientIds), drinkIds: ids(drinkIds) });
// UpdateInventory. reason: "restock" | "waste" | "correction". changeAmount is a string like "-4.5".
export const updateInventory = (storeId, { ingredientId, changeAmount, reason }) =>
  api.post(`/stores/${storeId}/inventory/`, { ingredientId, changeAmount, reason });
// RequestSupplies. items: [{ ingredientId, quantity }]; neededBy: "YYYY-MM-DD" or null.
export const requestSupplies = (storeId, { items, neededBy, notes }) =>
  api.post(`/stores/${storeId}/supply-requests/`, { items, neededBy: neededBy || null, notes: notes || null });
// CheckForecastedShortages. Answers { shortages: [...], reported }, or ApiError code "no_forecast".
export const checkForecastedShortages = (storeId, daysAhead = 2) =>
  api.post(`/stores/${storeId}/forecasted-shortages/`, { daysAhead });

// CreateShipment. shipment: { storeId, scheduledDate, items: [{ ingredientId, quantity }], supplyHubId | localSupplierName }.
export const createShipment = (shipment) => api.post('/shipments/', shipment);
// The same checks as createShipment, without saving: distance, the hub's available stock, and any errors.
export const previewShipment = (shipment) => api.post('/shipments/', { ...shipment, preview: true });
// UpdateShipmentStatus. status: "in_transit" | "delivered" | "canceled".
export const updateShipmentStatus = (shipmentId, status) => api.post(`/shipments/${shipmentId}/status/`, { status });
// The shipments the signed-in staff member can see. statuses: ["planned", "in_transit", ...].
export const getShipments = ({ storeId, supplyHubId, statuses } = {}) =>
  api.get('/shipments/', { storeId, supplyHubId, status: ids(statuses) });

// The stores and supply hubs this staff member works with: { role, region, stores, hubs }.
export const getSupplyLocations = () => api.get('/supply/locations/');
// A hub's stock and what its planned shipments leave available.
export const getHubInventory = (hubId) => api.get(`/supply/hubs/${hubId}/inventory/`);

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
