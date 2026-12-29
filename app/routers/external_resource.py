import hashlib

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.db import AsyncSession, get_db
from app.db.models import UserExternalResource
from app.models.admin import AdminDetails
from app.models.external_resource import ExternalResourceCreate, ExternalResourceResponse, ExternalResourceUpdate
from app.operation.user import UserOperation
from app.subscription.external_resources import invalidate_subscription_links
from app.operation import OperatorType
from app.utils import responses
from .authentication import require_permission

router = APIRouter(tags=["External Resources"], prefix="/api/user/{username}/external-resources", responses={401: responses._401})
user_operator = UserOperation(operator_type=OperatorType.API)


async def _owned_user(db: AsyncSession, username: str, admin: AdminDetails, scope: str = "update"):
    user = await user_operator.get_validated_user(db, username, admin, scope_action=scope)
    if user.admin_id is None:
        raise HTTPException(status_code=400, detail="External resources require an owned user")
    return user


@router.get("", response_model=list[ExternalResourceResponse])
async def list_resources(username: str, db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(require_permission("users", "read"))):
    user = await _owned_user(db, username, admin, "read")
    rows = await db.scalars(select(UserExternalResource).where(
        UserExternalResource.user_id == user.id,
        UserExternalResource.admin_id == user.admin_id,
    ).order_by(UserExternalResource.sort_order, UserExternalResource.id))
    return list(rows.all())


@router.post("", response_model=ExternalResourceResponse, status_code=status.HTTP_201_CREATED)
async def create_resource(username: str, payload: ExternalResourceCreate, db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(require_permission("users", "update"))):
    user = await _owned_user(db, username, admin)
    data = payload.model_dump()
    data["url_hash"] = hashlib.sha256(data["url"].encode("utf-8")).hexdigest()
    row = UserExternalResource(user_id=user.id, admin_id=user.admin_id, **data)
    db.add(row)
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        raise HTTPException(status_code=409, detail="This resource is already assigned to the user")
    await db.refresh(row)
    invalidate_subscription_links(user.id)
    return row


@router.put("/{resource_id}", response_model=ExternalResourceResponse)
async def update_resource(username: str, resource_id: int, payload: ExternalResourceUpdate, db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(require_permission("users", "update"))):
    user = await _owned_user(db, username, admin)
    row = await db.scalar(select(UserExternalResource).where(
        UserExternalResource.id == resource_id,
        UserExternalResource.user_id == user.id,
        UserExternalResource.admin_id == user.admin_id,
    ))
    if row is None:
        raise HTTPException(status_code=404, detail="External resource not found")
    changes = payload.model_dump(exclude_unset=True)
    if "url" in changes and changes["url"] != row.url:
        # Revalidate against the resource's immutable type and refresh its digest.
        ExternalResourceCreate(resource_type=row.resource_type, name=row.name, url=changes["url"])
        changes["url_hash"] = hashlib.sha256(changes["url"].encode("utf-8")).hexdigest()
    for key, value in changes.items():
        setattr(row, key, value)
    await db.commit()
    await db.refresh(row)
    invalidate_subscription_links(user.id)
    return row


@router.delete("/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_resource(username: str, resource_id: int, db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(require_permission("users", "update"))):
    user = await _owned_user(db, username, admin)
    row = await db.scalar(select(UserExternalResource).where(
        UserExternalResource.id == resource_id,
        UserExternalResource.user_id == user.id,
        UserExternalResource.admin_id == user.admin_id,
    ))
    if row is None:
        raise HTTPException(status_code=404, detail="External resource not found")
    await db.delete(row)
    await db.commit()
    invalidate_subscription_links(user.id)
