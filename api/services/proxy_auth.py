"""Authentication for API operations reachable only through the web proxy."""
from functools import wraps
from hmac import compare_digest

from flask import request

from api.utils.config import get_config
from api.utils.envelope import error
from api.utils.opcodes import OpCode


def web_proxy_allowed(*, allow_direct: bool = False) -> bool:
    """Require a valid pair whenever a caller supplies proxy credentials."""
    supplied_api_key = request.headers.get("X-Glass-Squid-Api-Proxy-Key")
    supplied_web_key = request.headers.get("X-Glass-Squid-Web-Proxy-Key")
    if supplied_api_key is None and supplied_web_key is None:
        return allow_direct
    if not supplied_api_key or not supplied_web_key:
        return False

    config = get_config()
    api_key = config["api_proxy_key"]
    web_key = config["web_proxy_key"]
    return bool(
        api_key and web_key
        and supplied_api_key.isascii() and supplied_web_key.isascii()
        and compare_digest(supplied_api_key.encode(), api_key.encode())
        and compare_digest(supplied_web_key.encode(), web_key.encode())
    )


def require_web_proxy(f):
    """Require both private proxy headers on web-only API operations."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not web_proxy_allowed():
            return error(OpCode.FORBIDDEN, "This operation must use the web proxy").to_dict(), 403

        return f(*args, **kwargs)
    return decorated
