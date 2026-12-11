"""Authentication for API operations reachable only through the web proxy."""
from functools import wraps
from hmac import compare_digest

from flask import request

from api.utils.config import get_config
from api.utils.envelope import error
from api.utils.opcodes import OpCode


def require_web_proxy(f):
    """Require both private proxy headers on web-only API operations."""
    @wraps(f)
    def decorated(*args, **kwargs):
        config = get_config()
        api_key = config["api_proxy_key"]
        web_key = config["web_proxy_key"]
        supplied_api_key = request.headers.get("X-Glass-Squid-Api-Proxy-Key", "")
        supplied_web_key = request.headers.get("X-Glass-Squid-Web-Proxy-Key", "")

        if (
            not api_key
            or not web_key
            or not compare_digest(supplied_api_key, api_key)
            or not compare_digest(supplied_web_key, web_key)
        ):
            return error(OpCode.FORBIDDEN, "This operation must use the web proxy").to_dict(), 403

        return f(*args, **kwargs)
    return decorated
