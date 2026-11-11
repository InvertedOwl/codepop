// AI Recommendation endpoints. One function per backend endpoint, named after the LLD function.
// Owner: Dev F (AI, Support & Notifications). Response shapes: codepop_backend/openapi.yaml or http://localhost:8000/api/docs/

import { api } from './client';

export const generateDrink = (storeId, size = 'medium', iceLevel = 'medium') =>
  api.post('/ai/generate-drink/', { storeId, size, iceLevel });
