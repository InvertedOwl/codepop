// Machine Maintenance endpoints. One function per backend endpoint, named after the LLD function.
// Owner: Dev E (Machines). Response shapes: http://localhost:8000/api/docs/

import { api } from './client';

// GetMachineStatuses. Without storeId: every store the caller covers. `statuses` is a list.
export const getMachineStatuses = ({ storeId, statuses, dueWithinDays } = {}) =>
  api.get('/machines/', { storeId, statuses: statuses?.join(','), dueWithinDays });

// AddMachine. machine: { storeId, machineType, operationalSince, maxWarningDuration? (seconds) }.
export const addMachine = (machine) => api.post('/machines/', machine);

export const setMachineStatus = (machineId, status, notes) =>
  api.post(`/machines/${machineId}/status/`, notes ? { status, notes } : { status });

export const retireMachine = (machineId, reason) => api.post(`/machines/${machineId}/retire/`, { reason });

// GetMaintenanceSchedule. query: { storeId, assignedToUserId, startDate, endDate, includeCompleted }.
export const getMaintenanceSchedule = (query) => api.get('/maintenance/visits/', query);

// ScheduleMaintenance. visit: { machineId, scheduledDate, visitId?, assignedToUserId?, notes? }.
// Send visitId to move or reassign an open visit instead of making a new one.
export const scheduleMaintenance = (visit) => api.post('/maintenance/visits/', visit);

export const cancelMaintenance = (visitId, reason) => api.post(`/maintenance/visits/${visitId}/cancel/`, { reason });

// PlanRepairRoute. plan: { date, startLatitude?, startLongitude?, visitIds?, save? }.
// With save: true the visits on the route are moved to `date`.
export const planRepairRoute = (plan) => api.post('/maintenance/repair-route/', plan);

// ImportMaintenanceCSV. Sends the file's text (the API client only speaks JSON). Row problems come back in
// the result's `errors` ([{ line, field, message }]) with status "failed"; file problems throw an ApiError.
export const importMaintenanceCSV = (fileName, content) => api.post('/maintenance/imports/', { fileName, content });
