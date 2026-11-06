# 5-minute demo: first-pass refactor

Goal: show the team working software and the way of working, then decide whether to adopt it.

## Before the meeting

```bash
cd codepop_backend && python manage.py reset_db --seed --yes && python manage.py runserver 0.0.0.0:8000
cd codepop && npx expo start     # press w for web
```

Open <http://localhost:8000/api/docs/> in a second tab.

## Script

1. **Guest order (2 min).** On web: choose a store (allow location), **Surprise me**, show
   the reason line, **Try another**, **Add to cart**. Then **Browse the menu** and point out
   Huckleberry Sprite marked unavailable. **Checkout** → if the store is open, **Start now**,
   otherwise **Schedule a time** → **Place order and pay** → test checkout → **Pay** → pickup
   code. Press **Start my order** if available.
2. **Account features (1 min).** Sign in as `customer`, show preferences (Lavender is disliked,
   so the AI never uses it), favorites, and order history.
3. **The code (1 min).** In the editor, open `orders/services.py::create_order` next to
   `LowLevelDesign.md` > CreateOrder. Each Behavior step maps to a block of code. Then show
   `codepop_backend/` with one folder per module, the module = owner idea.
4. **Claude workflow (1 min).** Show `CLAUDE.md`, the `lld-function` skill, and
   `team-learning/review-2026-11-02.md` (what an independent review caught).

## Questions to settle

- Adopt as-is, adopt with changes, or keep the old structure?
- Who owns which module (`handoff.md` table)?
- Who runs `npx expo install --fix` and commits the lockfile?
