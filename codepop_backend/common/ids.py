"""Deterministic IDs (LLD Conventions > Deterministic IDs).

Rows identified by a unique combination of fields that more than one node may
create (preference, favoriteDrink, storeHours, ...) use a uuid5 of those fields,
so two stores creating "the same" row offline produce the same id.
"""

import uuid

# Fixed namespace for every CodePop deterministic id. Never change it.
CODEPOP_NAMESPACE = uuid.UUID("5f0c0a4e-3c1b-5d6e-9a7f-c0de0c0de000")


def deterministic_uuid(table: str, *values) -> uuid.UUID:
    key = table + ":" + "|".join(str(v) for v in values)
    return uuid.uuid5(CODEPOP_NAMESPACE, key)
