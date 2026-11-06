// The cart lives on the device until checkout. Each line holds a saved drink (it already has a
// server id and price) and a quantity. Totals here are estimates; the order's totals come from the server.
import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';

import { sumMoney } from '../utils/format';
import { KEYS, loadJSON, saveJSON } from '../utils/storage';

const CartContext = createContext(null);
const MAX_PER_LINE = 10;

let nextKey = Date.now();
const newKey = () => String(nextKey++);

export function CartProvider({ children }) {
  const [lines, setLines] = useState([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    loadJSON(KEYS.cart, []).then((saved) => {
      setLines(Array.isArray(saved) ? saved : []);
      setLoaded(true);
    });
  }, []);

  useEffect(() => {
    if (loaded) saveJSON(KEYS.cart, lines);
  }, [lines, loaded]);

  const addDrink = useCallback((drink, quantity = 1) => {
    setLines((current) => {
      const existing = current.find((l) => l.drink.id === drink.id);
      if (existing) {
        return current.map((l) =>
          l === existing ? { ...l, quantity: Math.min(MAX_PER_LINE, l.quantity + quantity) } : l,
        );
      }
      return [...current, { key: newKey(), drink, quantity }];
    });
  }, []);

  const replaceDrink = useCallback((key, drink) => {
    setLines((current) => current.map((l) => (l.key === key ? { ...l, drink } : l)));
  }, []);

  const setQuantity = useCallback((key, quantity) => {
    setLines((current) =>
      quantity <= 0
        ? current.filter((l) => l.key !== key)
        : current.map((l) => (l.key === key ? { ...l, quantity: Math.min(MAX_PER_LINE, quantity) } : l)),
    );
  }, []);

  const clear = useCallback(() => setLines([]), []);

  const value = useMemo(
    () => ({
      lines,
      count: lines.reduce((n, l) => n + l.quantity, 0),
      estimatedSubtotal: sumMoney(lines.map((l) => ({ price: l.drink.basePrice, quantity: l.quantity }))),
      addDrink,
      replaceDrink,
      setQuantity,
      clear,
    }),
    [lines, addDrink, replaceDrink, setQuantity, clear],
  );
  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}

export function useCart() {
  return useContext(CartContext);
}
