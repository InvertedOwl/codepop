// Favorite drink ids for the signed-in user, with a toggle. Guests get an empty set and no toggle.
import { useCallback, useEffect, useState } from 'react';

import * as backend from '../api/endpoints';
import { useAuth } from '../context/AuthContext';

export default function useFavorites() {
  const { isSignedIn } = useAuth();
  const [ids, setIds] = useState(new Set());
  const [error, setError] = useState(null);

  const reload = useCallback(async () => {
    if (!isSignedIn) return setIds(new Set());
    try {
      const res = await backend.getFavoriteDrinks();
      setIds(new Set(res.drinks.map((d) => d.id)));
    } catch (err) {
      setError(err);
    }
  }, [isSignedIn]);

  useEffect(() => {
    reload();
  }, [reload]);

  const toggle = useCallback(
    async (drinkId) => {
      setError(null);
      try {
        if (ids.has(drinkId)) await backend.removeFavoriteDrink(drinkId);
        else await backend.addFavoriteDrink(drinkId);
        await reload();
      } catch (err) {
        setError(err);
      }
    },
    [ids, reload],
  );

  return { favoriteIds: ids, toggleFavorite: isSignedIn ? toggle : null, favoritesError: error, reloadFavorites: reload };
}
