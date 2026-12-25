from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.db import AsyncSession, get_db
from app.db.models import Admin, AdminRole, Group
from app.db.crud.admin import build_admin_details
from app.models.admin import AdminCreate, AdminDetails, AdminModify
from app.operation import OperatorType
from app.operation.admin import AdminOperation
from .authentication import get_current

router = APIRouter(tags=["Sub-operators"], prefix="/api/my-suboperators")
admin_operation = AdminOperation(operator_type=OperatorType.API)


async def _check_suboperator_feature(admin: AdminDetails):
    if not admin.is_owner and not admin.suboperators_enabled:
        raise HTTPException(status_code=403, detail="Sub-operator management is disabled for this account")
    if not admin.is_owner and (admin.is_disabled or admin.is_limited or admin.is_parent_blocked):
        raise HTTPException(status_code=403, detail="Your admin account must be active to manage sub-operators")


async def _require_own_child(db: AsyncSession, admin_id: int, admin: AdminDetails) -> None:
    """Non-owner admins may only touch sub-operators they created themselves."""
    target = await db.get(Admin, admin_id)
    if target is None or target.created_by_admin_id is None or target.created_by_admin_id != admin.id:
        raise HTTPException(status_code=404, detail="Sub-operator not found")


@router.get("/options")
async def get_suboperator_options(db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(get_current)):
    await _check_suboperator_feature(admin)
    role = await db.scalar(select(AdminRole).where(AdminRole.name.ilike("operator")).limit(1))
    if role is None:
        raise HTTPException(status_code=409, detail="Operator role is not configured")
    group_query = select(Group).order_by(Group.name)
    allowed = admin.allowed_group_ids
    if allowed is None and admin.role and admin.role.access:
        allowed = admin.role.access.allowed_group_ids
    if allowed is not None:
        group_query = group_query.where(Group.id.in_(allowed))
    groups = (await db.scalars(group_query)).all()
    return {"role_id": role.id, "groups": [{"id": g.id, "name": g.name} for g in groups], "my_hosts_enabled": bool(admin.my_hosts_enabled)}


@router.get("")
async def list_suboperators(db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(get_current)):
    await _check_suboperator_feature(admin)
    query = select(Admin).options(selectinload(Admin.role)).order_by(Admin.created_at.desc())
    if not admin.is_owner:
        query = query.where(Admin.created_by_admin_id == admin.id)
    else:
        query = query.where(Admin.created_by_admin_id.is_not(None))
    rows = (await db.scalars(query)).all()
    creator_ids = {row.created_by_admin_id for row in rows if row.created_by_admin_id is not None}
    creators = {}
    if creator_ids:
        creator_rows = (await db.scalars(select(Admin).where(Admin.id.in_(creator_ids)))).all()
        creators = {row.id: row.username for row in creator_rows}
    return [{**build_admin_details(row).model_dump(), "created_by_username": creators.get(row.created_by_admin_id)} for row in rows]


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_suboperator(payload: AdminCreate, db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(get_current)):
    await _check_suboperator_feature(admin)
    if admin.is_owner:
        raise HTTPException(status_code=400, detail="Owner creates administrators through the Admins page")
    return await admin_operation.create_admin(db, payload, admin)


@router.put("/{admin_id}")
async def update_suboperator(admin_id: int, payload: AdminModify, db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(get_current)):
    await _check_suboperator_feature(admin)
    if admin.is_owner:
        # Owner may manage every sub-operator through this endpoint.
        target = await db.get(Admin, admin_id)
        if target is None or target.created_by_admin_id is None:
            raise HTTPException(status_code=404, detail="Sub-operator not found")
    else:
        await _require_own_child(db, admin_id, admin)
    return await admin_operation.modify_admin_by_id(db, admin_id, payload, admin)


@router.delete("/{admin_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_suboperator(admin_id: int, db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(get_current)):
    await _check_suboperator_feature(admin)
    if admin.is_owner:
        target = await db.get(Admin, admin_id)
        if target is None or target.created_by_admin_id is None:
            raise HTTPException(status_code=404, detail="Sub-operator not found")
    else:
        await _require_own_child(db, admin_id, admin)
    await admin_operation.remove_admin_by_id(db, admin_id, admin)
    return None
