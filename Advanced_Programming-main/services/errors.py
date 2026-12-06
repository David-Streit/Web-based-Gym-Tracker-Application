"""Service-level errors.

Both subclass ValueError, so older callers (NiceGUI pages) that catch
ValueError keep working. The web pages and the REST API map them to
HTTP status codes without comparing message strings.
"""


class NotFoundError(ValueError):
    """The object does not exist or belongs to another user (-> 404)."""


class ValidationError(ValueError):
    """The input breaks a business rule (-> 400)."""
