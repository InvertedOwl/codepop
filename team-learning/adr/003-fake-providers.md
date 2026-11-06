# 003. External services behind adapters with offline fakes

- **Date:** 2026-11-02
- **Status:** proposed

## Context
This is a class project. We build as if CodePop were live, but we won't take real payments or
send real email.

## Decision
Every external service sits behind an adapter in `common/providers/`. `PAYMENT_PROVIDER=fake`
(default) keeps payment state in a local table and lets the app or a test choose the outcome
(succeed, decline, processing, outage). `PAYMENT_PROVIDER=stripe` uses Stripe test-mode keys.
Email uses Django's console backend.

## Consequences
- Anyone can clone and run the full order flow with no accounts or keys.
- Failure paths (declines, outages, duplicate webhooks) are testable on purpose.
- The Stripe adapter is only exercised manually with test keys; keep it small.
