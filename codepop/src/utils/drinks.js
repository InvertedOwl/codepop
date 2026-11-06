// Standard serving amounts per category, by size. Mirrors codepop_backend/catalog/pricing.py
// (STANDARD_SERVING x SIZE_MULTIPLIER). The server sets prices; the app only sends amounts.

export const SIZES = ['small', 'medium', 'large'];
export const ICE_LEVELS = ['none', 'light', 'medium', 'heavy'];
const SIZE_MULTIPLIER = { small: 0.75, medium: 1, large: 1.5 };
const STANDARD = { soda: 16, syrup: 2, cream: 1, add_in: 1 };

export function standardAmount(category, size) {
  return Math.round(STANDARD[category] * SIZE_MULTIPLIER[size] * 100) / 100;
}

// Turn any drink-like object (menu drink, AI recipe) into the body CreateCustomDrink expects.
export function toCreateDrinkBody(recipe, source = 'manual') {
  return {
    name: recipe.name || undefined,
    size: recipe.size,
    iceLevel: recipe.iceLevel,
    source,
    ingredients: recipe.ingredients.map((i) => ({ ingredientId: i.ingredientId, amount: String(i.amount) })),
  };
}

export function describeIngredients(drink) {
  return (drink.ingredients || []).map((i) => i.name).join(' · ');
}
