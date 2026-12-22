from typing import Literal

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.db import AsyncSession, get_db
from app.models.settings import General, SettingsSchema
from app.operation import OperatorType
from app.operation.settings import SettingsOperation
from app.utils import responses

from .authentication import require_owner, require_permission

settings_operator = SettingsOperation(operator_type=OperatorType.API)
router = APIRouter(tags=["Settings"], prefix="/api/settings", responses={401: responses._401, 403: responses._403})


@router.get("", response_model=SettingsSchema)
async def get_settings(db: AsyncSession = Depends(get_db), _=Depends(require_permission("settings", "read"))):
    return await settings_operator.get_settings(db)


@router.get("/general", response_model=General)
async def get_general_settings(
    db: AsyncSession = Depends(get_db), _=Depends(require_permission("settings", "read_general"))
):
    return await settings_operator.get_general_settings(db)


@router.put("", response_model=SettingsSchema)
async def modify_settings(
    modify: SettingsSchema, db: AsyncSession = Depends(get_db), _=Depends(require_permission("settings", "update"))
):
    return await settings_operator.modify_settings(db, modify)


class NotificationTestRequest(BaseModel):
    channel: Literal["telegram", "discord", "webhook"]


@router.post("/notifications/test")
async def test_notification_delivery(
    payload: NotificationTestRequest,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_owner),
):
    """Send a real test message to the currently configured Owner notification destination."""
    configured = await settings_operator.get_settings(db)
    message = "IDONT PANEL test notification — delivery is working."
    timeout = httpx.Timeout(12.0, connect=5.0)
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            if payload.channel == "telegram":
                settings = configured.notification_settings
                if not settings or not settings.notify_telegram or not settings.telegram_api_token or not settings.telegram_chat_id:
                    raise HTTPException(status_code=409, detail="Telegram notifications are not fully configured and enabled")
                response = await client.post(
                    f"https://api.telegram.org/bot{settings.telegram_api_token}/sendMessage",
                    json={"chat_id": settings.telegram_chat_id, "message_thread_id": settings.telegram_topic_id, "text": message},
                )
            elif payload.channel == "discord":
                settings = configured.notification_settings
                if not settings or not settings.notify_discord or not settings.discord_webhook_url:
                    raise HTTPException(status_code=409, detail="Discord notifications are not fully configured and enabled")
                response = await client.post(settings.discord_webhook_url, json={"content": message})
            else:
                settings = configured.webhook
                if not settings or not settings.enable or not settings.webhooks:
                    raise HTTPException(status_code=409, detail="Generic webhooks are not configured and enabled")
                target = settings.webhooks[0]
                response = await client.post(target.url, json={"type": "test", "message": message}, headers={"x-webhook-secret": target.secret} if target.secret else {})
            if response.status_code not in (200, 201, 202, 204):
                raise HTTPException(status_code=502, detail=f"Destination returned HTTP {response.status_code}")
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Notification delivery failed: {type(exc).__name__}") from exc
    return {"ok": True, "channel": payload.channel, "message": "Test notification delivered successfully"}
