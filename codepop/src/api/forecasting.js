// Supply Forecasting endpoints. One function per backend endpoint, named after the LLD function.
// Owner: Dev D (Inventory, Supply & Forecasting). Response shapes: http://localhost:8000/api/docs/

import { api } from './client';

const ids = (list) => (list && list.length ? list.join(',') : undefined);

// ImportSupplyUsageCSV. Sends the file's text (the API client only speaks JSON). Row problems come back in
// the result's `errors` ([{ line, field, message }]) with status "failed"; file problems throw an ApiError.
export const importSupplyUsageCSV = (fileName, content) =>
  api.post('/forecasting/supply-usage-imports/', { fileName, content });

// RunSupplyForecast. Queued in the background (202); read the result with getSupplyForecast later.
export const runSupplyForecast = ({ storeIds, ingredientIds } = {}) =>
  api.post('/forecasting/forecast-runs/', { storeIds, ingredientIds });

// GetSupplyForecast. groupBy: "day" | "week". Dates are "YYYY-MM-DD" within the next 30 days.
export const getSupplyForecast = ({ storeId, ingredientIds, startDate, endDate, groupBy } = {}) =>
  api.get('/forecasting/forecasts/', { storeId, ingredientIds: ids(ingredientIds), startDate, endDate, groupBy });

// GetSupplySchedules.
export const getSupplySchedules = ({ storeId, supplyHubId, ingredientIds } = {}) =>
  api.get('/forecasting/supply-schedules/', { storeId, supplyHubId, ingredientIds: ids(ingredientIds) });

// SaveSupplySchedule. Creates a schedule, or updates `scheduleId`. Answers { schedule, distanceMiles, warning }.
// schedule: { storeId, ingredientId, supplyHubId, quantity, frequency, startDate }.
export const saveSupplySchedule = (schedule, scheduleId) =>
  scheduleId
    ? api.put(`/forecasting/supply-schedules/${scheduleId}/`, schedule)
    : api.post('/forecasting/supply-schedules/', schedule);

// DeleteSupplySchedule.
export const deleteSupplySchedule = (scheduleId) => api.delete(`/forecasting/supply-schedules/${scheduleId}/`);
