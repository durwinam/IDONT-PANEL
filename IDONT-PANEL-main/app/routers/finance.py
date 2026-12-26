from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
import csv
import io
import zipfile
from xml.sax.saxutils import escape as _xesc
from collections import defaultdict
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified

from app.db import AsyncSession, get_db
from app.db.models import Settings
from app.models.admin import AdminDetails
from app.models.finance import FinanceCostCreate, FinanceOrderCreate
from app.utils import responses
from .authentication import require_permission

router = APIRouter(tags=["Finance"], prefix="/api/finance", responses={401: responses._401, 403: responses._403})


def _safe_cell(value):
    # Prevent CSV/Excel formula injection from user-entered text.
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def _day(item: dict) -> str:
    raw = str(item.get("occurred_at") or item.get("created_at") or "")
    return raw[:10]


def _num(value) -> int:
    try:
        return int(value or 0)
    except (ValueError, TypeError):
        return 0


def _can_manage_costs(admin: AdminDetails) -> bool:
    role_name = (getattr(admin.role, "name", "") or "").strip().lower()
    return bool(admin.is_owner or role_name in {"admin", "administrator", "owner"})


def _account(general: dict, admin_id: int) -> dict:
    # Each admin has an independent ledger. No cross-account read or implicit owner access.
    root = general.get("idont_finance_accounts")
    if not isinstance(root, dict):
        root = {}
    account = root.get(str(admin_id))
    if not isinstance(account, dict):
        account = {"orders": [], "costs": [], "unit_price": 0}
    account.setdefault("orders", [])
    account.setdefault("costs", [])
    account.setdefault("unit_price", 0)
    root[str(admin_id)] = account
    general["idont_finance_accounts"] = root
    return account


async def _locked_settings(db: AsyncSession) -> Settings:
    row = (await db.execute(select(Settings).with_for_update())).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=503, detail="Panel settings are not initialized")
    return row


@router.get("")
async def get_finance(
    start: datetime | None = Query(default=None),
    end: datetime | None = Query(default=None),
    admin: AdminDetails = Depends(require_permission("settings", "read")),
    db: AsyncSession = Depends(get_db),
):
    row = (await db.execute(select(Settings))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=503, detail="Panel settings are not initialized")
    general = dict(row.general or {})
    account = _account(general, admin.id)
    if start and end and end < start:
        raise HTTPException(status_code=422, detail="end must be greater than or equal to start")
    start_ts = start.timestamp() if start else None
    end_ts = end.timestamp() if end else None

    def within(item: dict) -> bool:
        raw = item.get("occurred_at") or item.get("created_at") or item.get("due_at")
        if not raw:
            return True
        try:
            ts = datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
        except (ValueError, TypeError, AttributeError):
            return False
        return (start_ts is None or ts >= start_ts) and (end_ts is None or ts <= end_ts)

    orders = [x for x in account["orders"] if within(x)]
    costs = [x for x in account["costs"] if within(x)] if _can_manage_costs(admin) else []
    revenue = sum(_num(x.get("amount")) for x in orders)
    expense = sum(_num(x.get("amount")) for x in costs)
    daily_map: dict[str, int] = defaultdict(int)
    for x in orders:
        if _day(x):
            daily_map[_day(x)] += _num(x.get("amount"))
    daily = [{"date": d, "revenue": v} for d, v in sorted(daily_map.items())][-366:]
    best_day = max(daily, key=lambda r: r["revenue"]) if daily else None
    return {
        "unit_price": int(account.get("unit_price", 0)),
        "can_manage_costs": _can_manage_costs(admin),
        "daily": daily,
        "orders": orders[-500:],
        "costs": costs[-500:],
        "summary": {
            "order_count": len(orders),
            "customer_count": sum(_num(x.get("customer_count")) for x in orders),
            "volume_gb": str(sum((Decimal(str(x.get("volume_gb") or 0)) for x in orders), Decimal(0))),
            "revenue": revenue,
            "cost": expense,
            "net": revenue - expense,
            "best_day": best_day,
            "cost_coverage_percent": round(revenue * 100 / expense, 2) if expense else None,
        },
    }


@router.put("/unit-price")
async def set_unit_price(
    body: dict,
    admin: AdminDetails = Depends(require_permission("settings", "update")),
    db: AsyncSession = Depends(get_db),
):
    price = body.get("unit_price")
    if isinstance(price, bool) or not isinstance(price, int) or not 0 <= price <= 10**12:
        raise HTTPException(status_code=422, detail="unit_price must be an integer between 0 and 1e12")
    row = await _locked_settings(db)
    general = dict(row.general or {})
    account = _account(general, admin.id)
    account["unit_price"] = price
    row.general = general
    flag_modified(row, "general")
    await db.commit()
    return {"unit_price": price}


@router.post("/orders", status_code=201)
async def create_order(
    body: FinanceOrderCreate,
    admin: AdminDetails = Depends(require_permission("settings", "update")),
    db: AsyncSession = Depends(get_db),
):
    row = await _locked_settings(db)
    general = dict(row.general or {})
    account = _account(general, admin.id)
    order_data = body.model_dump(mode="json")
    # Never trust a client-supplied historical price: snapshot the current server-side price.
    order_data["unit_price_snapshot"] = int(account.get("unit_price", 0))
    item = {"id": str(uuid4()), **order_data, "created_at": datetime.now(UTC).isoformat()}
    account["orders"].append(item)
    account["orders"] = account["orders"][-5000:]
    row.general = general
    flag_modified(row, "general")
    await db.commit()
    return item


@router.post("/costs", status_code=201)
async def create_cost(
    body: FinanceCostCreate,
    admin: AdminDetails = Depends(require_permission("settings", "update")),
    db: AsyncSession = Depends(get_db),
):
    if not _can_manage_costs(admin):
        raise HTTPException(status_code=403, detail="Cost management is restricted to Owner and Admin roles")
    row = await _locked_settings(db)
    general = dict(row.general or {})
    account = _account(general, admin.id)
    item = {"id": str(uuid4()), **body.model_dump(mode="json"), "created_at": datetime.now(UTC).isoformat()}
    account["costs"].append(item)
    account["costs"] = account["costs"][-5000:]
    row.general = general
    flag_modified(row, "general")
    await db.commit()
    return item


@router.get("/export.csv")
async def export_finance_csv(
    start: datetime | None = Query(default=None),
    end: datetime | None = Query(default=None),
    admin: AdminDetails = Depends(require_permission("settings", "read")),
    db: AsyncSession = Depends(get_db),
):
    row = (await db.execute(select(Settings))).scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=503, detail="Panel settings are not initialized")
    account = _account(dict(row.general or {}), admin.id)
    if start and end and end < start:
        raise HTTPException(status_code=422, detail="end must be greater than or equal to start")
    start_ts = start.timestamp() if start else None
    end_ts = end.timestamp() if end else None
    def in_range(item: dict) -> bool:
        raw = item.get("occurred_at") or item.get("created_at") or item.get("due_at")
        if not raw:
            return True
        try:
            stamp = datetime.fromisoformat(raw.replace("Z", "+00:00")).timestamp()
        except (ValueError, TypeError, AttributeError):
            return False
        return (start_ts is None or stamp >= start_ts) and (end_ts is None or stamp <= end_ts)
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(["type", "id", "date", "title", "volume_gb", "customers", "amount", "unit_price_snapshot", "note"])
    for item in account["orders"]:
        if in_range(item):
            writer.writerow(["order", item.get("id"), item.get("occurred_at"), "sale", item.get("volume_gb"), item.get("customer_count"), item.get("amount"), item.get("unit_price_snapshot"), _safe_cell(item.get("note"))])
    if _can_manage_costs(admin):
        for item in account["costs"]:
            if in_range(item):
                writer.writerow(["cost", item.get("id"), item.get("created_at"), _safe_cell(item.get("title")), item.get("quantity_gb"), "", item.get("amount"), item.get("unit_price"), _safe_cell(item.get("note"))])
    content = "\ufeff" + buffer.getvalue()
    return StreamingResponse(iter([content]), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=idont-finance.csv"})


def _xlsx(rows: list[list]) -> bytes:
    """Minimal dependency-free XLSX writer (inline strings, numbers)."""
    def col(i: int) -> str:
        out = ""
        i += 1
        while i:
            i, r = divmod(i - 1, 26)
            out = chr(65 + r) + out
        return out
    body = []
    for r, row in enumerate(rows, 1):
        cells = []
        for c, v in enumerate(row):
            ref = f"{col(c)}{r}"
            if v is None or v == "":
                continue
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                cells.append(f'<c r="{ref}"><v>{v}</v></c>')
            else:
                cells.append(f'<c r="{ref}" t="inlineStr"><is><t>{_xesc(str(v))}</t></is></c>')
        body.append(f'<row r="{r}">{"".join(cells)}</row>')
    sheet = '<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>' + "".join(body) + "</sheetData></worksheet>"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Finance" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", sheet)
    return buf.getvalue()


@router.get("/export.xlsx")
async def export_finance_xlsx(
    start: datetime | None = Query(default=None),
    end: datetime | None = Query(default=None),
    admin: AdminDetails = Depends(require_permission("settings", "read")),
    db: AsyncSession = Depends(get_db),
):
    from fastapi.responses import Response
    data = await get_finance(start=start, end=end, admin=admin, db=db)
    rows: list[list] = [["type", "id", "date", "title", "volume_gb", "customers", "amount", "unit_price_snapshot", "note"]]
    for x in data["orders"]:
        rows.append(["order", x.get("id"), x.get("occurred_at"), "sale", str(x.get("volume_gb")), x.get("customer_count"), _num(x.get("amount")), x.get("unit_price_snapshot"), _safe_cell(x.get("note"))])
    for x in data["costs"]:
        rows.append(["cost", x.get("id"), x.get("created_at"), _safe_cell(x.get("title")), x.get("quantity_gb"), "", _num(x.get("amount")), x.get("unit_price"), _safe_cell(x.get("note"))])
    return Response(_xlsx(rows), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=idont-finance.xlsx"})


@router.delete("/{kind}/{entry_id}", status_code=204)
async def delete_entry(
    kind: str,
    entry_id: str,
    admin: AdminDetails = Depends(require_permission("settings", "update")),
    db: AsyncSession = Depends(get_db),
):
    if kind not in {"orders", "costs"}:
        raise HTTPException(status_code=404, detail="Entry not found")
    if kind == "costs" and not _can_manage_costs(admin):
        raise HTTPException(status_code=403, detail="Cost management is restricted to Owner and Admin roles")
    row = await _locked_settings(db)
    general = dict(row.general or {})
    account = _account(general, admin.id)
    before = len(account[kind])
    account[kind] = [x for x in account[kind] if x.get("id") != entry_id]
    if len(account[kind]) == before:
        raise HTTPException(status_code=404, detail="Entry not found")
    row.general = general
    flag_modified(row, "general")
    await db.commit()
