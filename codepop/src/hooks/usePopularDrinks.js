// Popular drinks for the Home carousel (LLD Home Page "Entry/data"): GetDrinkTrends() for the last
// 30 days at the customer's store, then the drinks' details with GetMenu(DrinkIDs). With no store
// known (or no trends yet), the LLD fallback: GetMenu() sorted in the app by average rating.
// Each drink gets an `image` (an <Image> source, or null) from GetDrinkImages().
// getDrinkTrends (api/ai.js) and getDrinkImages (api/catalog.js) are planned endpoints that return
// dummy data until the backend serves them.
// Owner: Dev F (AI, Support & Notifications).
import { useCallback, useEffect, useRef, useState } from 'react';

import * as aiApi from '../api/ai';
import * as catalogApi from '../api/catalog';

const LIMIT = 10;
const TREND_DAYS = 30;

function dateDaysAgo(days) {
  const d = new Date();
  d.setDate(d.getDate() - days);
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function byRating(drinks) {
  const rating = (d) => (d.averageRating == null ? -1 : Number(d.averageRating));
  // Array.sort is stable, so unrated drinks keep the server's order (by name).
  return [...drinks].sort((a, b) => rating(b) - rating(a) || (b.ratingCount || 0) - (a.ratingCount || 0));
}

async function loadTrending(storeId) {
  const { drinks: trends } = await aiApi.getDrinkTrends(storeId, {
    startDate: dateDaysAgo(TREND_DAYS),
    endDate: dateDaysAgo(0),
    sortBy: 'orders',
    limit: LIMIT,
  });
  const ids = [...trends].sort((a, b) => a.rank - b.rank).map((t) => t.drinkId);
  if (!ids.length) return [];
  const { drinks } = await catalogApi.getMenu(storeId, ids);
  const byId = new Map(drinks.map((d) => [d.id, d]));
  return ids.map((id) => byId.get(id)).filter(Boolean);
}

async function withImages(drinks) {
  try {
    const { images } = await catalogApi.getDrinkImages(drinks.map((d) => d.id));
    return drinks.map((d) => ({ ...d, image: images[d.id] || null }));
  } catch {
    return drinks.map((d) => ({ ...d, image: null })); // photos are a nice-to-have; show the drinks anyway
  }
}

export default function usePopularDrinks(storeId) {
  const [drinks, setDrinks] = useState(null);
  const [error, setError] = useState(null);
  const latest = useRef(0);

  const load = useCallback(async () => {
    const request = ++latest.current;
    setError(null);
    try {
      let list = storeId ? await loadTrending(storeId) : [];
      if (!list.length) list = byRating((await catalogApi.getMenu(storeId)).drinks).slice(0, LIMIT);
      list = await withImages(list);
      if (request === latest.current) setDrinks(list);
    } catch (err) {
      if (request === latest.current) setError(err);
    }
  }, [storeId]);

  useEffect(() => {
    setDrinks(null);
    load();
  }, [load]);

  return { drinks, error, reload: load };
}
