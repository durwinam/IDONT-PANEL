from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.db import AsyncSession, get_db
from app.db.models import Admin
from app.models.admin import AdminDetails
from app.subscription.template_catalog import get_subscription_template_catalog
from .authentication import get_current

router = APIRouter(tags=["Subscription Templates"], prefix="/api/subscription-templates")


class SubscriptionTemplateSelection(BaseModel):
    template_key: str = Field(min_length=1, max_length=64)


@router.get("")
async def list_subscription_templates(admin: AdminDetails = Depends(get_current)):
    catalog = get_subscription_template_catalog()
    return {
        "templates": [
            {"key": key, **{k: v for k, v in item.items() if k in {"name", "label", "preview", "source", "group"}}, "selected": key == (admin.subscription_template_key or "original")}
            for key, item in catalog.items()
        ],
        "selected": admin.subscription_template_key or "original",
    }


@router.put("/selection")
async def select_subscription_template(
    payload: SubscriptionTemplateSelection,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(get_current),
):
    catalog = get_subscription_template_catalog()
    if payload.template_key not in catalog:
        raise HTTPException(status_code=422, detail="Unknown subscription template")
    db_admin = await db.scalar(select(Admin).where(Admin.id == admin.id))
    if db_admin is None:
        raise HTTPException(status_code=404, detail="Admin account not found")
    db_admin.subscription_template_key = payload.template_key
    await db.commit()
    return {"selected": payload.template_key}
