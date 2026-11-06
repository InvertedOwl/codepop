# 002. Signed JWT login tokens instead of DRF database tokens

- **Date:** 2026-11-02
- **Status:** proposed

## Context
LLD `AuthenticateUser` issues "a signed login token (JWT) that every store node accepts".
DRF's `TokenAuthentication` stores tokens in one database, which a multi-node design can't share.

## Decision
Use `djangorestframework-simplejwt` access tokens with a random `jti`. Every request checks
`revokedToken` (sign-out), `userTable.tokensValidAfter` (revoke all), frozen/deleted accounts,
and the account agreement (`users/authentication.py`).

## Consequences
- Sprint 1 signs with the server secret (HS256). Sprint 2 should sign with each node's private
  key and put the node id in `kid`, as the LLD's `node` table describes.
- No refresh tokens: one token valid for `JWT_LIFETIME_DAYS` (default 7).
