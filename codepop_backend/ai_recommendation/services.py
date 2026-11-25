"""AI Recommendation Module services (LLD > AI Recommendation Module).

AI Model:               get_available_options, get_taste_profile, generate_drink, get_recommendations
Data Analysis service:  get_popular_ingredients, get_drink_trends

Similarity is the cosine similarity of tag vectors built with scikit-learn's
CountVectorizer, as in the LLD. Nothing here writes to the database: a generated
recipe is only saved when the app calls catalog.services.create_custom_drink().
"""

import logging
import random
from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.db.models import DecimalField, F, Q, Sum
from django.utils import timezone
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from catalog.models import Drink, DrinkIngredient, Ingredient, IngredientFlavorTag, InventoryUsage
from catalog.pricing import price_drink, standard_amount
from catalog.services import (
    CATEGORIES,
    as_date,
    as_uuid,
    get_active_store,
    get_ingredients,
    get_menu,
    store_today,
)
from common.errors import Conflict, InvalidInput, NotFound, NotPermitted
from common.money import to_money
from orders.models import Order, OrderItem
from users import roles
from users.models import Preference, Store
from users.scope import is_staff_for_store, stores_for
from users.services import get_favorite_drinks, get_ratings_for

logger = logging.getLogger(__name__)

TASTE_WEIGHTS = {"like": 3, "favorite": 3, "order": 1}  # starting values from the LLD, to be tuned
# LLD GetTasteProfile: +2 for 5 stars, +1 for 4, 0 for 3, -1 for 2, -2 for 0 or 1.
RATING_WEIGHTS = {5: 2, 4: 1, 3: 0, 2: -1, 1: -2, 0: -2}
ORDER_HISTORY_DAYS = 180
ORDER_HALF_LIFE_DAYS = 60
COLD_START_MIN_SIGNALS = 3
POPULAR_WINDOW_DAYS = 30
POPULAR_MAX_LIMIT = 100
REPORT_MAX_DAYS = 366  # "at most one year apart"
RECOMMEND_MAX_LIMIT = 20
RECENT_ORDER_DAYS = 3  # drinks ordered this recently lose RECENT_ORDER_PENALTY points
RECENT_ORDER_PENALTY = 3
LOW_RATING_MAX_STARS = 2  # drinks the user rated this low are never recommended
TRENDS_WINDOW_DAYS = 30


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

    # Ratings, through the Accounts contract: only the user's own (userRating) count.
    own_ratings = {
        drink_id: summary["userRating"]
        for drink_id, summary in get_ratings_for(user=user).items()
        if summary["userRating"] is not None
    }
    signals += len(own_ratings)
    for drink in Drink.objects.filter(id__in=own_ratings).prefetch_related("ingredients"):
        weight = RATING_WEIGHTS[own_ratings[drink.id]]
        for di in drink.ingredients.all():
            scores[di.ingredient_id] += weight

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
        # Other AI functions only get ingredientId and rank (LLD), so rank 1 weighs the most.
        weight = {row["ingredientId"]: len(popular) - row["rank"] + 1 for row in popular}
        seeds = [(s, weight[s["id"]]) for s in syrups if s["id"] in weight]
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


def get_recommendations(caller, user, store_id, limit=5, now=None):
    """LLD GetRecommendations. Drinks in GetMenu() format, each with a `reason`, best first.

    Having nothing to recommend is not an error: the list is empty. Availability comes from GetMenu(),
    which uses CheckInventory()'s rule (an ingredient with no stock means the drink can't be made).
    """
    if caller is None or user is None or caller.id != user.id:
        raise NotPermitted("Only you can see your recommendations.")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= RECOMMEND_MAX_LIMIT:
        raise InvalidInput(f"Limit must be from 1 to {RECOMMEND_MAX_LIMIT}.", code="limit_invalid")
    store = get_active_store(store_id)
    now = now or timezone.now()
    profile = get_taste_profile(caller, user, now=now)

    # Step 2: the store's menu, the user's favorites, and drinks from their counted orders, each once.
    favorite_ids = {d["id"] for d in get_favorite_drinks(caller)}
    ordered_at = _ordered_drinks(user, since=now - timedelta(days=ORDER_HISTORY_DAYS))
    drinks = get_menu(store.id)
    extra_ids = (favorite_ids | set(ordered_at)) - {d["id"] for d in drinks}
    if extra_ids:
        drinks += get_menu(store.id, drink_ids=sorted(extra_ids, key=str))  # inactive drinks are left out

    # Step 3: drinks the store can make, with no excluded ingredient, that the user didn't rate 2 stars or lower.
    excluded = set(profile["excluded"])
    own = get_ratings_for(user=user, drink_ids=[d["id"] for d in drinks])

    def rated_low(drink_id):
        stars = own[drink_id]["userRating"]
        return stars is not None and stars <= LOW_RATING_MAX_STARS

    drinks = [
        d
        for d in drinks
        if d["isAvailable"]
        and not any(i["ingredientId"] in excluded for i in d["ingredients"])
        and not rated_low(d["id"])
    ]

    # Steps 4-5: score each drink, or rank by popularity at the store for a cold start.
    ingredient_scores = dict(profile["ingredientScores"])
    if profile["isColdStart"]:  # GetDrinkTrends(StoreID) for the last 30 days; rank 1 scores the most
        end = now.astimezone(ZoneInfo(store.time_zone)).date()
        start = end - timedelta(days=TRENDS_WINDOW_DAYS - 1)
        ranks = get_drink_trends(None, store.id, start, end, limit=POPULAR_MAX_LIMIT, internal=True)
        weight = {row["drinkId"]: len(ranks) - row["rank"] + 1 for row in ranks}
        scored = [(weight.get(d["id"], 0), d) for d in drinks]
    else:
        flavor_scores = profile["flavorScores"]
        tags = _flavor_tags({i["ingredientId"] for d in drinks for i in d["ingredients"]})
        recent_since = now - timedelta(days=RECENT_ORDER_DAYS)
        scored = []
        for d in drinks:
            ids = [i["ingredientId"] for i in d["ingredients"]]
            score = sum(ingredient_scores.get(i, 0) for i in ids)
            score += sum(flavor_scores.get(tag, 0) for tag in {t for i in ids for t in tags.get(i, ())})
            if d["averageRating"] is not None:
                score += max(float(d["averageRating"]) - 3, 0)  # 1 point per star above 3
            if d["id"] in ordered_at and ordered_at[d["id"]] >= recent_since:
                score -= RECENT_ORDER_PENALTY
            scored.append((score, d))
    scored.sort(key=lambda pair: (-pair[0], pair[1]["name"]))

    # Step 6: the best `limit`, with no more than half of them drinks the user has ordered before.
    max_repeats, repeats, picked = limit // 2, 0, []
    for _, d in scored:
        if len(picked) == limit:
            break
        if d["id"] in ordered_at:
            if repeats == max_repeats:
                continue
            repeats += 1
        picked.append({**d, "reason": _recommendation_reason(d, profile, favorite_ids, ingredient_scores)})
    return picked


def _recommendation_reason(drink, profile, favorite_ids, ingredient_scores):
    if drink["id"] in favorite_ids:
        return "One of your favorites"
    if profile["isColdStart"]:
        return "Popular at this store"
    best = max(drink["ingredients"], key=lambda i: ingredient_scores.get(i["ingredientId"], 0), default=None)
    if best is not None and ingredient_scores.get(best["ingredientId"], 0) > 0:
        return f"Because you like {best['name']}"
    return "Something new to try"


def _ordered_drinks(user, *, since) -> dict:
    """{drink_id: start of the user's latest counted order of it}, for orders started since `since`."""
    latest = {}
    for drink_id, started_at in OrderItem.objects.filter(order__user=user, order__started_at__gte=since).values_list(
        "drink_id", "order__started_at"
    ):
        if drink_id not in latest or started_at > latest[drink_id]:
            latest[drink_id] = started_at
    return latest


def _flavor_tags(ingredient_ids) -> dict:
    tags = defaultdict(list)
    for ingredient_id, tag in IngredientFlavorTag.objects.filter(
        ingredient_id__in=ingredient_ids, tag_type="flavor"
    ).values_list("ingredient_id", "tag"):
        tags[ingredient_id].append(tag)
    return tags


# ---------------------------------------------------------------------------
# Data Analysis service
# ---------------------------------------------------------------------------
def get_popular_ingredients(
    caller, store_id=None, start_date=None, end_date=None, category=None, limit=10, internal=False
):
    """LLD GetPopularIngredients.

    Staff get the full report: a manager or admin for the store, a logistics_manager for its region, or a
    super_admin. Without `store_id` it covers every store the caller can see. Other AI functions pass
    `internal=True` with a store and get only ingredientId and rank. Dates are each store's local days
    (inclusive) and default to the last 30 days; orders count on the day they started being made.
    """
    if category is not None and category not in CATEGORIES:
        raise InvalidInput("Category must be soda, syrup, cream, or add_in.", code="category_invalid")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= POPULAR_MAX_LIMIT:
        raise InvalidInput(f"Limit must be from 1 to {POPULAR_MAX_LIMIT}.", code="limit_invalid")
    stores = _report_stores(caller, store_id, internal)
    end_date = as_date(end_date, "date_range_invalid") if end_date else _today(stores)
    start_date = (
        as_date(start_date, "date_range_invalid") if start_date else end_date - timedelta(days=POPULAR_WINDOW_DAYS - 1)
    )
    _check_range(start_date, end_date)

    # Steps 2 and 4: counted orders containing each ingredient, ranked by that count.
    orders_by_ingredient, total_orders = _orders_by_ingredient(stores, start_date, end_date)
    qs = Ingredient.objects.filter(id__in=orders_by_ingredient, is_active=True)
    if category:
        qs = qs.filter(category=category)
    ranked = sorted(qs, key=lambda ing: (-len(orders_by_ingredient[ing.id]), ing.name))[:limit]
    if internal:
        return [{"ingredientId": ing.id, "rank": n + 1} for n, ing in enumerate(ranked)]

    # Steps 1 and 3: amount used, share of orders, and change from the same number of days before.
    days = (end_date - start_date).days + 1
    previous, _ = _orders_by_ingredient(stores, start_date - timedelta(days=days), start_date - timedelta(days=1))
    used = _used_by_ingredient(stores, start_date, end_date)
    rows = []
    for n, ing in enumerate(ranked):
        count, before = len(orders_by_ingredient[ing.id]), len(previous.get(ing.id, ()))
        rows.append(
            {
                "ingredientId": ing.id,
                "name": ing.name,
                "category": ing.category,
                "rank": n + 1,
                "totalUsed": used.get(ing.id, Decimal("0.00")),
                "unit": ing.unit,
                "orderCount": count,
                "shareOfOrders": round(count / total_orders, 4) if total_orders else 0.0,
                "previousOrderCount": before,
                "orderCountChange": count - before,
            }
        )
    return rows


def _report_stores(caller, store_id, internal) -> list:
    """The stores a Data Analysis report covers, after the LLD permission checks."""
    if internal:
        return [get_active_store(store_id)]
    if caller is None or caller.role not in roles.ANALYTICS_ROLES:
        raise NotPermitted("Only managers, admins, and logistics managers can see store reports.")
    if store_id is not None:
        store = Store.objects.filter(id=as_uuid(store_id)).first()
        if store is None:
            raise NotFound("That store was not found.", code="store_not_found")
        if not is_staff_for_store(caller, store.id):
            raise NotPermitted("You can only see reports for the stores you work with.")
        return [store]
    scope = stores_for(caller)
    stores = Store.objects.filter(is_active=True) if scope is None else Store.objects.filter(id__in=scope)
    return list(stores.order_by("name"))


def _today(stores):
    return store_today(stores[0]) if len(stores) == 1 else timezone.now().date()


def _check_range(start_date, end_date):
    if start_date > end_date:
        raise InvalidInput("The start date must be on or before the end date.", code="date_range_invalid")
    if (end_date - start_date).days > REPORT_MAX_DAYS:
        raise InvalidInput("Choose dates at most one year apart.", code="date_range_invalid")


def _in_local_days(stores, start_date, end_date, store_field, time_field) -> Q:
    """Rows of `stores` whose `time_field` falls in each store's local days start_date..end_date."""
    q = Q()
    for store in stores:
        tz = ZoneInfo(store.time_zone)
        start = datetime.combine(start_date, time.min, tzinfo=tz)
        end = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=tz)
        q |= Q(**{store_field: store.id, f"{time_field}__gte": start, f"{time_field}__lt": end})
    return q


def _orders_by_ingredient(stores, start_date, end_date):
    """({ingredient_id: {counted order ids}}, number of counted orders) for the stores' local days."""
    if not stores:
        return {}, 0
    order_ids = list(
        Order.objects.filter(_in_local_days(stores, start_date, end_date, "store_id", "started_at")).values_list(
            "id", flat=True
        )
    )
    orders_by_drink = defaultdict(set)
    for order_id, drink_id in OrderItem.objects.filter(order_id__in=order_ids).values_list("order_id", "drink_id"):
        orders_by_drink[drink_id].add(order_id)
    orders_by_ingredient = defaultdict(set)
    for drink_id, ingredient_id in DrinkIngredient.objects.filter(drink_id__in=orders_by_drink).values_list(
        "drink_id", "ingredient_id"
    ):
        orders_by_ingredient[ingredient_id] |= orders_by_drink[drink_id]
    return orders_by_ingredient, len(order_ids)


def _used_by_ingredient(stores, start_date, end_date) -> dict:
    """{ingredient_id: amount used by orders} from InventoryUsage rows with reason `order` (read only)."""
    if not stores:
        return {}
    rows = (
        InventoryUsage.objects.filter(
            _in_local_days(stores, start_date, end_date, "inventory__store_id", "created_at"),
            reason=InventoryUsage.ORDER,
        )
        .values("inventory__ingredient_id")
        .annotate(total=Sum("change_amount"))
    )
    return {row["inventory__ingredient_id"]: -row["total"] for row in rows}  # order usage is negative


# ---------------------------------------------------------------------------
# Data Analysis service: GetDrinkTrends
# ---------------------------------------------------------------------------
TREND_SORTS = ("orders", "rating", "revenue")
TREND_MIN_RATINGS = 5  # LLD: sorting by rating leaves out drinks with fewer ratings
PUBLIC_TRENDS_CACHE_SECONDS = 3600
SUMMARY_ROWS = ((Drink.MANUAL, "Custom drinks"), (Drink.AI_GENERATED, "AI-generated drinks"))


def get_drink_trends(caller, store_id=None, start_date=None, end_date=None, sort_by="orders", limit=10, internal=False):
    """LLD GetDrinkTrends. Three ways to call it:

    - staff (a manager or admin for the store, a logistics_manager for its region, a super_admin): the full
      report, {"drinks": [...], "summary": [custom row, AI-generated row]}. Without `store_id` it covers every
      store they can see. Logistics managers cannot sort by revenue and get no revenue column.
    - anyone else, including guests (the Home page's popular drinks): `store_id` is required, `sort_by` is
      orders or rating, and the result is {"drinks": [{drinkId, name, rank}]} for active menu drinks only.
      Cached for an hour per store.
    - other AI functions (`internal=True`): [{drinkId, rank}] for active menu drinks.

    Drinks are listed only when they were in a counted order in the dates (store-local days, default the
    last 30), so a store with no orders yet returns an empty list. Free remake orders are left out.
    """
    if sort_by not in TREND_SORTS:
        raise InvalidInput("Sort by orders, rating, or revenue.", code="sort_invalid")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= POPULAR_MAX_LIMIT:
        raise InvalidInput(f"Limit must be from 1 to {POPULAR_MAX_LIMIT}.", code="limit_invalid")

    if internal:
        mode, stores = "internal", [get_active_store(store_id)]
    elif _covers_for_trends(caller, store_id):
        mode, stores = "staff", _report_stores(caller, store_id, internal=False)
        if sort_by == "revenue" and caller.role == roles.LOGISTICS_MANAGER:
            raise InvalidInput("Logistics managers can sort by orders or rating.", code="sort_invalid")
    else:
        if store_id is None:
            raise InvalidInput("Choose a store.", code="store_required")
        if sort_by == "revenue":
            raise InvalidInput("Sort popular drinks by orders or rating.", code="sort_invalid")
        mode, stores = "public", [get_active_store(store_id)]

    end_date = as_date(end_date, "date_range_invalid") if end_date else _today(stores)
    start_date = (
        as_date(start_date, "date_range_invalid") if start_date else end_date - timedelta(days=POPULAR_WINDOW_DAYS - 1)
    )
    _check_range(start_date, end_date)

    if mode == "public":
        key = f"ai:drink-trends:{stores[0].id}:{start_date}:{end_date}:{sort_by}:{limit}"
        cached = cache.get(key)
        if cached is None:
            cached = _drink_trends(stores, start_date, end_date, sort_by, limit, mode)
            cache.set(key, cached, PUBLIC_TRENDS_CACHE_SECONDS)
        return cached
    result = _drink_trends(stores, start_date, end_date, sort_by, limit, mode)
    if mode == "staff" and caller.role == roles.LOGISTICS_MANAGER:  # logistics managers can't see revenue
        for row in result["drinks"] + result["summary"]:
            row.pop("revenue", None)
    return result


def _covers_for_trends(caller, store_id) -> bool:
    """Whether the caller gets the staff report: an analytics role that covers the store (or no store given)."""
    if caller is None or caller.role not in roles.ANALYTICS_ROLES:
        return False
    if store_id is None:
        return True
    return Store.objects.filter(id=as_uuid(store_id)).exists() and is_staff_for_store(caller, store_id)


def _drink_trends(stores, start_date, end_date, sort_by, limit, mode):
    # Step 1: quantity and revenue per drink in the counted orders, without free remakes.
    orders = Order.objects.filter(
        _in_local_days(stores, start_date, end_date, "store_id", "started_at"), original_order_id__isnull=True
    )
    totals = (
        OrderItem.objects.filter(order__in=orders)
        .values("drink_id")
        .annotate(
            total_quantity=Sum("quantity"),
            total_revenue=Sum(
                F("quantity") * F("unit_price"), output_field=DecimalField(max_digits=14, decimal_places=2)
            ),
        )
    )
    totals = {row["drink_id"]: row for row in totals}
    drinks = {d.id: d for d in Drink.objects.filter(id__in=totals)}
    # Step 2: ratings through the Accounts contract (see the merge request: it has no date filter yet).
    ratings = get_ratings_for(drink_ids=list(drinks)) if drinks else {}

    # Step 3: menu drinks one by one; custom and AI-generated drinks as two summary rows.
    rows, summary = [], {
        source: {"quantity": 0, "revenue": Decimal("0.00"), "drinkCount": 0} for source, _ in SUMMARY_ROWS
    }
    for drink_id, total in totals.items():
        drink = drinks[drink_id]
        revenue = to_money(total["total_revenue"] or 0)
        if drink.source != Drink.MENU:
            summary[drink.source]["quantity"] += total["total_quantity"]
            summary[drink.source]["revenue"] += revenue
            summary[drink.source]["drinkCount"] += 1
            continue
        if mode != "staff" and not drink.is_active:
            continue
        rating = ratings.get(drink_id, {})
        rows.append(
            {
                "drinkId": drink_id,
                "name": drink.name,
                "quantity": total["total_quantity"],
                "revenue": revenue,
                "averageRating": rating.get("averageRating"),
                "ratingCount": rating.get("ratingCount", 0),
            }
        )

    # Step 4: rank by SortBy.
    if sort_by == "rating":
        rows = [r for r in rows if r["ratingCount"] >= TREND_MIN_RATINGS]
        rows.sort(key=lambda r: (-r["averageRating"], -r["ratingCount"], r["name"]))
    elif sort_by == "revenue":
        rows.sort(key=lambda r: (-r["revenue"], r["name"]))
    else:
        rows.sort(key=lambda r: (-r["quantity"], r["name"]))
    rows = rows[:limit]
    for n, row in enumerate(rows):
        row["rank"] = n + 1

    if mode == "internal":
        return [{"drinkId": r["drinkId"], "rank": r["rank"]} for r in rows]
    if mode == "public":
        return {"drinks": [{"drinkId": r["drinkId"], "name": r["name"], "rank": r["rank"]} for r in rows]}
    return {
        "drinks": rows,
        "summary": [{"source": source, "name": name, **summary[source]} for source, name in SUMMARY_ROWS],
    }
