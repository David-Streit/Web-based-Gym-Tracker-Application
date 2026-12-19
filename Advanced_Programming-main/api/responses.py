"""Error responses shown in the OpenAPI documentation (/docs).

FastAPI only documents 200/201/204 and 422 by itself. These dictionaries add
the errors our routes really return, so the contract matches the code.
tests/test_api_access.py checks that every protected endpoint documents 401.
"""
NOT_SIGNED_IN = {401: {"description": "Missing, invalid or expired bearer token"}}
NO_PERMISSION = {403: {"description": "Signed in, but the account's role does not allow this (e.g. admin on personal data)"}}
NOT_FOUND = {404: {"description": "Does not exist or belongs to another user (existence is not revealed)"}}
RULE_BROKEN = {400: {"description": "A business rule was broken (message in `detail`)"}}

USER_ROUTER = {**NOT_SIGNED_IN, **NO_PERMISSION}
