"""Resolve or read a Hayag account from a verified Supabase session."""
import re
from uuid import UUID

from postgrest.exceptions import APIError

from api.services.organization_access import has_available_organization
from api.services.supabase import get_supabase
from api.services.user_access import linked_account_required, supabase_user_required
from api.utils.envelope import error, success
from api.utils.opcodes import OpCode


EMAIL = re.compile(r"[^@\s]+@[^@\s]+")


def _access_response(db, account_uuid, message):
    state = "available" if has_available_organization(db, account_uuid) else "pending_membership"
    return success({"access": {"state": state}}, message=message), 200


@supabase_user_required
def start_session(user):
    """Resolve an account using a confirmed email from the trusted Auth lookup."""
    trusted_email = user.user.get("email")
    email = trusted_email.strip().lower() if isinstance(trusted_email, str) else ""
    if user.email_confirmed_at is None or not EMAIL.fullmatch(email):
        return error(OpCode.FORBIDDEN, "A verified email address is required to resolve a Hayag account."), 403

    auth_uuid = str(UUID(user.user_id))
    db = get_supabase(require_server_key=True)
    try:
        accounts = db.rpc("gs_sign_up_account", {
            "p_auth_user_uuid": auth_uuid,
            "p_verified_email": email,
            "p_display_name": None,
        }).execute().data
    except APIError as exc:
        if exc.code == "42501" and exc.message == "This account is archived":
            return error(OpCode.FORBIDDEN, "This account is archived."), 403
        if exc.code == "23505" and exc.message in {
            "This email belongs to a different account",
            "This email matches multiple accounts",
            "This email is linked to a different Auth user",
        }:
            return error(OpCode.CONFLICT, "This identity cannot be safely linked. Contact an administrator."), 409
        raise

    if len(accounts) != 1:
        raise ValueError("Account resolver must return exactly one row")
    account_uuid = str(UUID(accounts[0]["account_uuid"]))
    return _access_response(db, account_uuid, "Account successfully resolved.")


@linked_account_required
def current_account(db, account_uuid):
    """Return the current account's access state without linking or creating it."""
    return _access_response(db, account_uuid, "Account information retrieved.")
