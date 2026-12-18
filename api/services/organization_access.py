"""Membership predicate for authenticated Hayag account access."""
from uuid import UUID

from supabase import Client


BATCH_SIZE = 100


def _eligible_organizations(db: Client, account_uuid: str):
    """Yield organizations from qualifying memberships scoped to this account."""
    # Membership uses logical UUID references, so PostgREST cannot embed its
    # organization relation. Scan scoped memberships in small batches.
    after_id = None
    while True:
        query = (
            db.table("membership").select("id,organization_uuid")
            .eq("account_uuid", account_uuid).eq("is_active", True)
            .is_("archived_at", "null").order("id").limit(BATCH_SIZE)
        )
        if after_id is not None:
            query = query.gt("id", after_id)
        memberships = query.execute().data
        if not memberships:
            return

        organization_uuids = set()
        for membership in memberships:
            membership_id = membership["id"]
            if type(membership_id) is not int or (after_id is not None and membership_id <= after_id):
                raise ValueError("Invalid membership cursor")
            after_id = membership_id
            organization_uuids.add(str(UUID(membership["organization_uuid"])))

        # Query only these memberships' organizations, and keep fetching if the
        # service returns fewer rows than requested. Archived rows are excluded.
        while organization_uuids:
            organizations = (
                db.table("organization").select("uuid,name")
                .in_("uuid", sorted(organization_uuids)).is_("archived_at", "null")
                .limit(BATCH_SIZE).execute().data
            )
            if not organizations:
                break
            for row in organizations:
                organization_uuid = str(UUID(row["uuid"]))
                name = row["name"]
                if organization_uuid not in organization_uuids or not isinstance(name, str):
                    raise ValueError("Unexpected organization in membership result")
                organization_uuids.remove(organization_uuid)
                yield {"uuid": organization_uuid, "name": name}


def has_available_organization(db: Client, account_uuid: str) -> bool:
    return next(_eligible_organizations(db, account_uuid), None) is not None


def list_available_organizations(db: Client, account_uuid: str) -> list[dict]:
    distinct = {org["uuid"]: org for org in _eligible_organizations(db, account_uuid)}
    return sorted(distinct.values(), key=lambda org: (org["name"], org["uuid"]))
