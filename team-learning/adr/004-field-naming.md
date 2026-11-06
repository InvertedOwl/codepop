# 004. LLD camelCase names map to snake_case in Python

- **Date:** 2026-11-02
- **Status:** proposed

## Context
The LLD names columns in camelCase (`homeStoreId`). Python and Django use snake_case.

## Decision
Model fields use snake_case (`home_store` → column `home_store_id`). Table names match the LLD
exactly via `db_table`. The API's JSON uses the LLD's camelCase names, set in each serializer.

## Consequences
Reading the LLD next to the code needs one mental rule. The app and the LLD speak the same
field names over the API.
