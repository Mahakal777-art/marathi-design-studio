"""Classify only request failures caused by an in-flight main-frame navigation."""

def is_navigation_abort(request, navigation_pending):
    """Return True only for ERR_ABORTED on a non-navigation request during navigation."""
    return bool(
        navigation_pending
        and not request.is_navigation_request()
        and "ERR_ABORTED" in (request.failure or "")
    )
