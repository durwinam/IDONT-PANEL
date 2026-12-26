from aiogram import F, Router, types
from aiogram.filters import Command
from aiogram.filters.callback_data import CallbackData
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.admin import AdminDetails
from app.models.node import NodeListQuery
from app.operation.node import NodeOperation
from app.operation.system import SystemOperation
from app.operation import OperatorType

router = Router(name="owner_tools")
system_operator = SystemOperation(OperatorType.TELEGRAM)
node_operator = NodeOperation(OperatorType.TELEGRAM)


class OwnerAction(CallbackData, prefix="owner_tools"):
    action: str


def _owner_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="📊 وضعیت سیستم", callback_data=OwnerAction(action="status"))
    builder.button(text="🔄 همگام‌سازی کاربران", callback_data=OwnerAction(action="sync"))
    builder.button(text="♻️ اتصال مجدد Nodeها", callback_data=OwnerAction(action="reconnect"))
    builder.adjust(1)
    return builder.as_markup()


@router.message(Command("owner"))
async def owner_menu(message: types.Message, admin: AdminDetails | None = None):
    if not admin or not admin.is_owner:
        return await message.answer("این فرمان فقط برای Owner فعال است.")
    await message.answer("<b>IDONT PANEL · Owner Tools</b>\nعملیات مدیریتی سریع را انتخاب کنید:", reply_markup=_owner_keyboard())


@router.callback_query(OwnerAction.filter(F.action == "status"))
async def owner_status(callback: types.CallbackQuery, callback_data: OwnerAction, admin: AdminDetails | None = None, db: AsyncSession | None = None):
    if not admin or not admin.is_owner or db is None:
        return await callback.answer("دسترسی غیرمجاز", show_alert=True)
    stats = await system_operator.get_system_stats(db, admin)
    await callback.message.edit_text(f"<b>وضعیت IDONT PANEL</b>\n<pre>{str(stats)[:3500]}</pre>", reply_markup=_owner_keyboard())
    await callback.answer()


@router.callback_query(OwnerAction.filter(F.action == "sync"))
async def owner_sync(callback: types.CallbackQuery, callback_data: OwnerAction, admin: AdminDetails | None = None, db: AsyncSession | None = None):
    if not admin or not admin.is_owner or db is None:
        return await callback.answer("دسترسی غیرمجاز", show_alert=True)
    await callback.answer("همگام‌سازی شروع شد…")
    nodes = await node_operator.get_db_nodes(db, NodeListQuery())
    success = 0
    failed = 0
    for node in nodes.nodes:
        try:
            await node_operator.sync_node_users(db, node.id, flush_users=True)
            success += 1
        except Exception:
            failed += 1
    await callback.message.edit_text(f"<b>همگام‌سازی کاربران تمام شد</b>\nموفق: {success}\nناموفق: {failed}", reply_markup=_owner_keyboard())


@router.callback_query(OwnerAction.filter(F.action == "reconnect"))
async def owner_reconnect(callback: types.CallbackQuery, callback_data: OwnerAction, admin: AdminDetails | None = None, db: AsyncSession | None = None):
    if not admin or not admin.is_owner or db is None:
        return await callback.answer("دسترسی غیرمجاز", show_alert=True)
    await callback.answer("اتصال مجدد شروع شد…")
    try:
        await node_operator.restart_all_node(db=db, admin=admin)
        result = "درخواست اتصال مجدد ارسال شد."
    except Exception as exc:
        result = f"اتصال مجدد ناموفق بود: {str(exc)[:500]}"
    await callback.message.edit_text(f"<b>مدیریت Nodeها</b>\n{result}", reply_markup=_owner_keyboard())
