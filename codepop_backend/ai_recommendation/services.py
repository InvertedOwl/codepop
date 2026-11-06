"""AI Recommendation Module services (LLD > AI Recommendation Module).

AI Model:               get_available_options, get_taste_profile, generate_drink
Data Analysis service:  get_popular_ingredients

Similarity is the cosine similarity of tag vectors built with scikit-learn's
CountVectorizer, as in the LLD. Nothing here writes to the database: a generated
recipe is only saved when the app calls catalog.services.create_custom_drink().
"""

import logging
import random
from collections import defaultdict
from datetime import timedelta

from django.utils import timezone
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from catalog.models import Drink, DrinkIngredient, Ingredient, IngredientFlavorTag
from catalog.pricing import price_drink, standard_amount
from catalog.services import get_active_store, get_ingredients
from common.errors import Conflict, InvalidInput, NotPermitted
from orders.models import Order, OrderItem
from users.models import Preference

logger = logging.getLogger(__name__)

TASTE_WEIGHTS = {"like": 3, "favorite": 3, "order": 1}  # starting values from the LLD, to be tuned
ORDER_HISTORY_DAYS = 180
ORDER_HALF_LIFE_DAYS = 60
COLD_START_MIN_SIGNALS = 3
POPULAR_WINDOW_DAYS = 30


# ---------------------------------------------------------------------------
# Similarity helpers
# ---------------------------------------------------------------------------
def similarity(tags_a, tags_b) -> float:
    if not tags_a or not tags_b:
        return 0.0
    vectorizer = CountVectorizer(token_pattern=r"[^ ]+")
    matrix = vectorizer.fit_transform([" ".join(tags_a), " ".join(tags_b)])
    return float(cosine_similarity(matrix[0], matrix[1])[0][0])


def similarity_to_many(tags, others: list[list[str]]) -> list[float]:
    docs = [" ".join(tags)] + [" ".join(o) for o in others]
    if not tags or not any(others):
        return [0.0] * len(others)
    vectorizer = CountVectorizer(token_pattern=r"[^ ]+")
    matrix = vectorizer.fit_transform(docs)
    return [float(x) for x in cosine_similarity(matrix[0], matrix[1:])[0]]


# ---------------------------------------------------------------------------
# AI Model
# ---------------------------------------------------------------------------
def get_available_options(store_id, user=None, categories=None):
    """LLD GetAvailableOptions: in-stock ingredients with flavor profiles, minus dislikes."""
    grouped = get_ingredients(store_id)
    prefs = dict(Preference.objects.filter(user=user).values_list("ingredient_id", "preference_type")) if user else {}
    candidates = [
        ing
        for category, items in grouped.items()
        if not categories or category in categories
        for ing in items
        if ing["isAvailable"] and prefs.get(ing["id"]) != Preference.DISLIKE
    ]
    tags = defaultdict(lambda: defaultdict(list))
    for ingredient_id, tag_type, tag in IngredientFlavorTag.objects.filter(
        ingredient_id__in=[c["id"] for c in candidates]
    ).values_list("ingredient_id", "tag_type", "tag"):
        tags[ingredient_id][tag_type].append(tag)

    options = defaultdict(list)
    for ing in candidates:
        profile = tags.get(ing["id"])
        if not profile or not profile.get("flavor"):
            logger.warning("Ingredient %s has no flavor profile; the AI skips it.", ing["name"])
            continue
        options[ing["category"]].append(
            {
                "id": ing["id"],
                "name": ing["name"],
                "category": ing["category"],
                "unit": ing["unit"],
                "isLiked": prefs.get(ing["id"]) == Preference.LIKE if user else None,
                "flavor": profile.get("flavor", []),
                "pairsWithSyrup": profile.get("pairs_with_syrup", []),
                "pairsWithSoda": profile.get("pairs_with_soda", []),
            }
        )
    if not options.get("soda") or not options.get("syrup"):
        raise Conflict("This store doesn't have enough in stock to make a drink right now.", code="not_enough_stock")
    return dict(options)


def get_taste_profile(caller, user, now=None):
    """LLD GetTasteProfile. Calculated on request, never stored."""
    if caller is None or caller.id != user.id:
        raise NotPermitted("Only you can see your taste profile.")
    now = now or timezone.now()
    scores = defaultdict(float)
    excluded, signals = [], 0

    for ingredient_id, kind in Preference.objects.filter(user=user).values_list("ingredient_id", "preference_type"):
        signals += 1
        if kind == Preference.DISLIKE:
            excluded.append(ingredient_id)
        else:
            scores[ingredient_id] += TASTE_WEIGHTS["like"]

    favorite_ids = list(user.favorites.values_list("drink_id", flat=True))
    signals += len(favorite_ids)
    for drink in Drink.objects.filter(id__in=favorite_ids).prefetch_related("ingredients"):
        for di in drink.ingredients.all():
            scores[di.ingredient_id] += TASTE_WEIGHTS["favorite"]

    # TODO(Sprint 2): ratings (+2/+1/0/-1/-2) once the rating table exists.
    tried = set()
    since = now - timedelta(days=ORDER_HISTORY_DAYS)
    counted = Order.objects.filter(user=user, started_at__isnull=False, started_at__gte=since)
    signals += counted.count()
    for item in (
        OrderItem.objects.filter(order__in=counted).select_related("order").prefetch_related("drink__ingredients")
    ):
        age_days = (now - item.order.started_at).days
        weight = TASTE_WEIGHTS["order"] * 0.5 ** (age_days / ORDER_HALF_LIFE_DAYS)
        for di in item.drink.ingredients.all():
            scores[di.ingredient_id] += weight
            tried.add(di.ingredient_id)

    for ingredient_id in excluded:
        scores.pop(ingredient_id, None)
    flavor_scores = defaultdict(float)
    for ingredient_id, tag in IngredientFlavorTag.objects.filter(
        ingredient_id__in=scores, tag_type="flavor"
    ).values_list("ingredient_id", "tag"):
        flavor_scores[tag] += scores[ingredient_id]

    return {
        "ingredientScores": sorted(scores.items(), key=lambda kv: -kv[1]),
        "flavorScores": dict(flavor_scores),
        "excluded": excluded,
        "triedIngredientIds": sorted(tried, key=str),
        "isColdStart": signals < COLD_START_MIN_SIGNALS,
    }


def generate_drink(caller, store_id, size="medium", ice_level="medium", rng=None):
    """LLD GenerateDrink. Returns an unsaved recipe; nothing is written to the database."""
    if size not in Drink.SIZES:
        raise InvalidInput("Size must be small, medium, or large.", code="size_invalid")
    if ice_level not in Drink.ICE_LEVELS:
        raise InvalidInput("Ice must be none, light, medium, or heavy.", code="ice_invalid")
    rng = rng or random.Random()
    store = get_active_store(store_id)
    options = get_available_options(store.id, caller)
    syrups = options["syrup"]

    profile = get_taste_profile(caller, caller) if caller is not None else None
    seeds, reason_template = [], ""
    if profile and not profile["isColdStart"]:
        score = dict(profile["ingredientScores"])
        seeds = [(s, score[s["id"]]) for s in syrups if score.get(s["id"], 0) > 0]
        reason_template = "Built around {}, which you like"
    if not seeds:
        popular = get_popular_ingredients(None, store.id, category=Ingredient.SYRUP, internal=True)
        rank = {row["ingredientId"]: row["orderCount"] for row in popular}
        seeds = [(s, rank[s["id"]]) for s in syrups if rank.get(s["id"])]
        reason_template = "Built around {}, popular at this store this month"
    if not seeds:  # a brand-new store with no orders yet
        seeds = [(s, 1.0) for s in syrups]
        reason_template = "Built around {}, picked at random for you"

    seeds.sort(key=lambda pair: -pair[1])
    for attempt in range(3):
        recipe = _build(options, seeds[attempt:] or seeds, profile, size, rng)
        if recipe:
            recipe.update(size=size, iceLevel=ice_level, reason=reason_template.format(recipe["seedName"]))
            recipe.pop("seedName")
            return recipe
    raise Conflict("Couldn't come up with a drink right now. Try again or build your own.", code="generation_failed")


def _build(options, seeds, profile, size, rng):
    syrups = options["syrup"]
    first = rng.choices([s for s, _ in seeds], weights=[max(w, 0.01) for _, w in seeds], k=1)[0]
    chosen = [first]

    if rng.random() < 0.5 and len(syrups) > 1:
        others = [s for s in syrups if s["id"] != first["id"]]
        sims = similarity_to_many(first["flavor"], [s["flavor"] for s in others])
        top = [s for _, s in sorted(zip(sims, others, strict=True), key=lambda p: -p[0])[:5]]
        tried = set(profile["triedIngredientIds"]) if profile else set()
        untried = [s for s in top if s["id"] not in tried]
        pool = untried if profile and untried and rng.random() < 1 / 3 else top
        if pool:
            chosen.append(rng.choice(pool))

    syrup_flavors = [t for s in chosen for t in s["flavor"]]
    sodas = options["soda"]
    sims = similarity_to_many(syrup_flavors, [s["pairsWithSyrup"] or s["flavor"] for s in sodas])
    ranked = [s for _, s in sorted(zip(sims, sodas, strict=True), key=lambda p: -p[0])]
    liked = [s for s in ranked if s["isLiked"]]
    if liked:
        soda = liked[0]
    elif ranked:
        soda = rng.choice(ranked[:5])
    else:
        return None

    extras = []
    pool = (options.get("cream") or []) + (options.get("add_in") or [])
    if pool:
        scored = []
        for ing in pool:
            match = similarity(syrup_flavors, ing["pairsWithSyrup"]) + similarity(soda["flavor"], ing["pairsWithSoda"])
            if match > 0:
                scored.append((match + (1.0 if ing["isLiked"] else 0.0), ing))
        scored.sort(key=lambda p: -p[0])
        count = rng.randint(0, 2)
        candidates = [ing for _, ing in scored[:6]]
        liked_first = [i for i in candidates if i["isLiked"]] + [i for i in candidates if not i["isLiked"]]
        for ing in liked_first:
            if len(extras) >= count:
                break
            if ing["category"] == "cream" and any(e["category"] == "cream" for e in extras):
                continue
            if rng.random() < 0.7 or ing["isLiked"]:
                extras.append(ing)

    parts = [soda] + chosen + extras
    return {
        "name": " + ".join([soda["name"]] + [s["name"] for s in chosen]),
        "estimatedPrice": price_drink(size, [p["category"] for p in parts]),
        "ingredients": [
            {
                "ingredientId": p["id"],
                "name": p["name"],
                "category": p["category"],
                "amount": standard_amount(p["category"], size),
                "unit": p["unit"],
            }
            for p in parts
        ],
        "seedName": first["name"],
    }


# ---------------------------------------------------------------------------
# Data Analysis service
# ---------------------------------------------------------------------------
def get_popular_ingredients(caller, store_id, start=None, end=None, category=None, limit=10, internal=False):
    """LLD GetPopularIngredients (order counts part). `internal=True` for other AI functions.

    TODO(Sprint 2): totalUsed from inventoryUsage, share of orders, change from the previous period,
    and a staff endpoint for the manager dashboard.
    """
    if not internal:
        from users import roles
        from users.scope import is_staff_for_store

        if caller is None or caller.role not in roles.ANALYTICS_ROLES or not is_staff_for_store(caller, store_id):
            raise NotPermitted()
    end = end or timezone.now()
    start = start or end - timedelta(days=POPULAR_WINDOW_DAYS)
    counted = Order.objects.filter(store_id=store_id, started_at__gte=start, started_at__lte=end)
    pairs = OrderItem.objects.filter(order__in=counted).values_list("order_id", "drink_id")
    orders_by_drink = defaultdict(set)
    for order_id, drink_id in pairs:
        orders_by_drink[drink_id].add(order_id)
    orders_by_ingredient = defaultdict(set)
    for drink_id, ingredient_id in DrinkIngredient.objects.filter(drink_id__in=orders_by_drink).values_list(
        "drink_id", "ingredient_id"
    ):
        orders_by_ingredient[ingredient_id] |= orders_by_drink[drink_id]
    qs = Ingredient.objects.filter(id__in=orders_by_ingredient, is_active=True)
    if category:
        qs = qs.filter(category=category)
    rows = sorted(qs, key=lambda ing: (-len(orders_by_ingredient[ing.id]), ing.name))[:limit]
    return [
        {
            "ingredientId": ing.id,
            "name": ing.name,
            "category": ing.category,
            "rank": n + 1,
            "orderCount": len(orders_by_ingredient[ing.id]),
        }
        for n, ing in enumerate(rows)
    ]
