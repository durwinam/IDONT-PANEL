from fastapi import APIRouter, Depends, status, HTTPException

from app.db import AsyncSession, get_db
from app.db.models import Admin, AdminHostPreference, ProxyHost
from app.models.personal_host import PersonalHostPreferenceList, PersonalHostView
from app.subscription.config_cache import clear_sub_config_cache
from sqlalchemy import select
from datetime import UTC, datetime
from app.models.admin import AdminDetails
from app.models.host import BaseHost, BulkHostsActionResponse, BulkHostSelection, CreateHost, RemoveHostsResponse
from app.operation import OperatorType
from app.operation.host import HostOperation
from app.utils import responses

from .authentication import get_current, require_owner, require_permission
from .dependencies import get_host_list_query

host_operator = HostOperation(operator_type=OperatorType.API)
router = APIRouter(tags=["Host"], prefix="/api/host", responses={401: responses._401, 403: responses._403})


@router.get("/{host_id}", response_model=BaseHost)
async def get_host(
    host_id: int, db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(require_permission("hosts", "read"))
):
    """
    get host by **id**
    """
    if not admin.is_owner:
        preference = await db.scalar(
            select(AdminHostPreference).where(
                AdminHostPreference.admin_id == admin.id,
                AdminHostPreference.host_id == host_id,
            )
        )
        # No per-admin row means the host follows the normal default visibility.
        # Only an explicit Owner revocation hides it from this admin.
        if preference is not None and not preference.is_assigned:
            raise HTTPException(status_code=404, detail="Host not found")
    return await host_operator.get_validated_host(db=db, host_id=host_id)


@router.get("s", response_model=list[BaseHost])
async def get_hosts(
    query=Depends(get_host_list_query),
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("hosts", "read")),
):
    """
    Get proxy hosts.
    """
    hosts = await host_operator.get_hosts(db=db, query=query)
    if admin.is_owner:
        return hosts
    preferences = (await db.scalars(
        select(AdminHostPreference).where(AdminHostPreference.admin_id == admin.id)
    )).all()
    assignments = {preference.host_id: preference.is_assigned for preference in preferences}
    # Missing rows inherit visibility by default; only explicit Owner revocations
    # hide a host. This also makes newly-created hosts available until assigned.
    return [host for host in hosts if assignments.get(host.id, True)]


@router.post("/", response_model=BaseHost, status_code=status.HTTP_201_CREATED)
async def create_host(
    new_host: CreateHost,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_owner),
):
    """
    create a new host

    **inbound_tag** must be available in one of the configured cores
    """
    return await host_operator.create_host(db, new_host=new_host, admin=admin)


@router.put("/{host_id}", response_model=BaseHost, responses={404: responses._404})
async def modify_host(
    host_id: int,
    modified_host: CreateHost,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_owner),
):
    """
    modify host by **id**

    **inbound_tag** must be available in one of the configured cores
    """
    return await host_operator.modify_host(db, host_id=host_id, modified_host=modified_host, admin=admin)


@router.delete(
    "/{host_id}",
    responses={404: responses._404, 409: responses._409},
    status_code=status.HTTP_204_NO_CONTENT,
)
async def remove_host(
    host_id: int,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_owner),
):
    """
    remove host by **id**
    """
    await host_operator.remove_host(db, host_id=host_id, admin=admin)
    return {}


@router.put("s", response_model=list[BaseHost])
async def modify_hosts(
    modified_hosts: list[CreateHost],
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_owner),
):
    """
    Modify proxy hosts and update the configuration.
    """
    return await host_operator.modify_hosts(db=db, modified_hosts=modified_hosts, admin=admin)


@router.post(
    "s/bulk/delete",
    response_model=RemoveHostsResponse,
    responses={400: responses._400, 403: responses._403, 404: responses._404, 409: responses._409},
)
async def bulk_delete_hosts(
    bulk_hosts: BulkHostSelection,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_owner),
):
    """Delete selected hosts by ID."""
    return await host_operator.bulk_remove_hosts(db, bulk_hosts, admin)


@router.post(
    "s/bulk/disable",
    response_model=BulkHostsActionResponse,
    responses={400: responses._400, 403: responses._403, 404: responses._404},
)
async def bulk_disable_hosts(
    bulk_hosts: BulkHostSelection,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_owner),
):
    """Disable selected hosts by ID."""
    return await host_operator.bulk_set_hosts_disabled(db, bulk_hosts, admin, is_disabled=True)


@router.post(
    "s/bulk/enable",
    response_model=BulkHostsActionResponse,
    responses={400: responses._400, 403: responses._403, 404: responses._404},
)
async def bulk_enable_hosts(
    bulk_hosts: BulkHostSelection,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_owner),
):
    """Enable selected hosts by ID."""
    return await host_operator.bulk_set_hosts_disabled(db, bulk_hosts, admin, is_disabled=False)


async def _get_personal_host_views(db: AsyncSession, admin_id: int, *, owner_view: bool = False) -> list[PersonalHostView]:
    hosts_result = await db.execute(select(ProxyHost).order_by(ProxyHost.priority.asc(), ProxyHost.id.asc()))
    hosts = hosts_result.scalars().all()
    prefs_result = await db.execute(select(AdminHostPreference).where(AdminHostPreference.admin_id == admin_id))
    preferences = {item.host_id: item for item in prefs_result.scalars().all()}
    views = []
    for host in hosts:
        pref = preferences.get(host.id)
        # A missing personal row inherits the active Host by default. Only an
        # explicit Owner unassignment hides it from this admin.
        assigned = True if pref is None else bool(pref.is_assigned)
        if not owner_view and not assigned:
            continue
        views.append(PersonalHostView(
            host_id=host.id,
            original_remark=host.remark,
            remark=pref.custom_remark if pref and pref.custom_remark is not None else host.remark,
            original_priority=host.priority,
            priority=pref.custom_priority if pref and pref.custom_priority is not None else host.priority,
            inbound_tag=host.inbound_tag,
            enabled=bool((pref.is_enabled if pref else True) and not host.is_disabled),
            assigned=assigned,
        ))
    return views


async def _save_personal_host_preferences(
    db: AsyncSession, admin_id: int, payload: PersonalHostPreferenceList, *, owner_assignment: bool = False
) -> list[PersonalHostView]:
    host_ids = [item.host_id for item in payload.items]
    if host_ids:
        host_result = await db.execute(select(ProxyHost.id).where(ProxyHost.id.in_(host_ids)))
        existing_ids = set(host_result.scalars().all())
        missing = sorted(set(host_ids) - existing_ids)
        if missing:
            raise HTTPException(status_code=404, detail=f"Unknown host IDs: {missing}")
    existing_result = await db.execute(select(AdminHostPreference).where(AdminHostPreference.admin_id == admin_id))
    existing = {item.host_id: item for item in existing_result.scalars().all()}
    submitted_ids = set(host_ids)

    if not owner_assignment:
        # New Hosts without a personal row are visible by default. Explicit
        # Owner unassignments remain protected and cannot be re-enabled here.
        all_hosts_result = await db.execute(select(ProxyHost.id))
        visible_by_default_ids = set(all_hosts_result.scalars().all()) - {
            host_id for host_id, pref in existing.items() if not pref.is_assigned
        }
        unauthorized = sorted(submitted_ids - visible_by_default_ids)
        if unauthorized:
            raise HTTPException(status_code=403, detail="One or more hosts have not been assigned by the Owner")

    for item in payload.items:
        pref = existing.get(item.host_id)
        if pref is None:
            # Missing preference means default visibility; persist only the
            # requested personal overrides without changing Owner assignment.
            pref = AdminHostPreference(
                admin_id=admin_id,
                host_id=item.host_id,
                is_assigned=True if not owner_assignment else bool(item.assigned),
            )
            db.add(pref)
        if owner_assignment:
            if item.assigned is not None:
                pref.is_assigned = item.assigned
            # Owner controls assignment; display overrides can be reset here.
            pref.custom_remark = item.remark
            pref.custom_priority = item.priority
            pref.is_enabled = item.enabled
        else:
            # Admins may personalize or hide their visible Hosts, but cannot
            # override an explicit Owner unassignment or alter the shared Host record.
            pref.custom_remark = item.remark
            pref.custom_priority = item.priority
            pref.is_enabled = item.enabled
        pref.updated_at = datetime.now(UTC)

    if owner_assignment:
        # Preserve omitted assignments rather than silently revoking access.
        pass
    await db.commit()
    clear_sub_config_cache()
    return await _get_personal_host_views(db, admin_id, owner_view=owner_assignment)

@router.get("/personal/preferences", response_model=list[PersonalHostView])
async def get_personal_hosts(
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(get_current),
):
    """List only hosts assigned to the authenticated non-owner account."""
    if admin.id is None or admin.is_owner:
        raise HTTPException(status_code=403, detail="Personal host preferences are available to admin accounts only")
    if not admin.my_hosts_enabled:
        raise HTTPException(status_code=403, detail="My Hosts is disabled for this admin account")
    return await _get_personal_host_views(db, admin.id, owner_view=False)


@router.put("/personal/preferences", response_model=list[PersonalHostView])
async def update_personal_hosts(
    payload: PersonalHostPreferenceList,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(get_current),
):
    """Persist only this admin's own host display preferences."""
    if admin.id is None or admin.is_owner:
        raise HTTPException(status_code=403, detail="Personal host preferences are available to admin accounts only")
    if not admin.my_hosts_enabled:
        raise HTTPException(status_code=403, detail="My Hosts is disabled for this admin account")
    return await _save_personal_host_preferences(db, admin.id, payload, owner_assignment=False)


@router.get("/admins/{admin_id}/preferences", response_model=list[PersonalHostView])
async def get_admin_host_preferences(
    admin_id: int,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_owner),
):
    """Owner-only view of the hosts assigned to a specific admin."""
    if await db.get(Admin, admin_id) is None:
        raise HTTPException(status_code=404, detail="Admin not found")
    return await _get_personal_host_views(db, admin_id, owner_view=True)


@router.put("/admins/{admin_id}/preferences", response_model=list[PersonalHostView])
async def update_admin_host_preferences(
    admin_id: int,
    payload: PersonalHostPreferenceList,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_owner),
):
    """Owner-only assignment of subscription hosts to a target admin."""
    if await db.get(Admin, admin_id) is None:
        raise HTTPException(status_code=404, detail="Admin not found")
    return await _save_personal_host_preferences(db, admin_id, payload, owner_assignment=True)
