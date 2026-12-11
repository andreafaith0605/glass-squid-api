"""Organization endpoint behavior, separate from HTTP route definitions."""
from flask import request
from api.utils.envelope import error, success
from api.utils.opcodes import OpCode
from api.utils.pagination import get_pagination, pagination_data
from api.utils.batch import validate_batch_size


def list_organizations():
    """List organizations for the authenticated user (stub)."""
    pagination, validation_error = get_pagination()
    if validation_error:
        return error(OpCode.BAD_REQUEST, validation_error).to_dict(), 400
    organizations: list[dict] = []
    return success(data={"organizations": organizations, "pagination": pagination_data(pagination, len(organizations))}, op_code=OpCode.OK).to_dict(), 200


def create_organization():
    """Create a new organization (stub)."""
    data = request.get_json() or {}
    if isinstance(data, list):
        validation_error = validate_batch_size(data)
        if validation_error:
            return error(OpCode.BAD_REQUEST, validation_error).to_dict(), 400
        if any(not isinstance(item, dict) for item in data):
            return error(OpCode.BAD_REQUEST, "Each batch item must be a JSON object").to_dict(), 400
        return success(
            data={"organizations": [{"uuid": "stub-uuid", **item} for item in data]},
            op_code=OpCode.CREATED,
        ).to_dict(), 201
    if not isinstance(data, dict):
        return error(OpCode.BAD_REQUEST, "Request body must be a JSON object or array").to_dict(), 400
    return success(data={"organization": {"uuid": "stub-uuid", **data}}, op_code=OpCode.CREATED).to_dict(), 201
