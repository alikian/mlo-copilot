from __future__ import annotations

import json
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from app.schemas.case import CaseCreate, CasePatch, CaseOut, Deal
from app.db.models import CaseModel, EventModel
from app.utils.ids import new_uuid

router = APIRouter(prefix="/cases", tags=["cases"])

def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()

def to_case_out(item: CaseModel) -> CaseOut:
    payload = json.loads(item.payload_json) if item.payload_json else {}
    risk_flags = json.loads(item.risk_flags_json) if item.risk_flags_json else []
    calculations = {}
    if item.ltv is not None:
        calculations["ltv"] = item.ltv
    if item.front_dti is not None:
        calculations["front_dti"] = item.front_dti
    if item.back_dti is not None:
        calculations["back_dti"] = item.back_dti

    deal = None
    if item.deal:
        deal = Deal(
            purpose=item.deal.purpose,
            occupancy=item.deal.occupancy,
            property_type=item.deal.property_type,
            state=item.deal.state,
            target_close_days=int(item.deal.target_close_days) if item.deal.target_close_days is not None else None,
        )

    return CaseOut(
        case_id=item.case_id,
        tenant_id=item.tenant_id,
        status=item.status,  # type: ignore
        created_at=item.created_at,
        updated_at=item.updated_at,
        deal=deal,
        payload=payload,
        calculations=calculations,
        risk_flags=risk_flags,
    )

@router.post("", response_model=CaseOut)
def create_case(req: CaseCreate):
    case_id = new_uuid()
    pk = f"TENANT#{req.tenant_id}"
    sk = f"CASE#{case_id}"
    now = datetime.now(timezone.utc)

    payload_json = json.dumps(req.payload, separators=(",", ":"), ensure_ascii=False)

    created_by_map = None
    if req.created_by:
        created_by_map = {"user_id": req.created_by.user_id, "role": req.created_by.role}

    deal_map = None
    if req.deal:
        deal_map = req.deal.model_dump(exclude_none=True)

    item = CaseModel(
        pk=pk,
        sk=sk,
        case_id=case_id,
        tenant_id=req.tenant_id,
        status=req.status,
        created_at=now,
        updated_at=now,
        payload_json=payload_json,
    )

    if created_by_map:
        item.created_by = created_by_map
    if deal_map:
        item.deal = deal_map

    # Optional GSI fields
    item.gsi1pk = f"CASE#{case_id}"
    item.gsi1sk = pk
    item.gsi2pk = f"{pk}#STATUS#{req.status}"
    item.gsi2sk = iso(now)
    if req.created_by and req.created_by.user_id:
        item.gsi3pk = f"{pk}#USER#{req.created_by.user_id}"
        item.gsi3sk = iso(now)

    try:
        item.save(CaseModel.pk.does_not_exist())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create case: {e}")

    # Write event
    ev = EventModel(
        pk=pk,
        sk=f"EVENT#{case_id}#{iso(now)}",
        case_id=case_id,
        tenant_id=req.tenant_id,
        event_type="created",
        actor_user_id=req.created_by.user_id if req.created_by else None,
        diff_summary="Case created",
        trace_id=None,
    )
    try:
        ev.save()
    except Exception:
        # Non-fatal; you can log this in real life
        pass

    return to_case_out(item)

@router.get("/{case_id}", response_model=CaseOut)
def get_case(tenant_id: str, case_id: str):
    pk = f"TENANT#{tenant_id}"
    sk = f"CASE#{case_id}"

    try:
        item = CaseModel.get(pk, sk)
    except CaseModel.DoesNotExist:
        raise HTTPException(status_code=404, detail="Case not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read case: {e}")

    return to_case_out(item)

@router.patch("/{case_id}", response_model=CaseOut)
def patch_case(tenant_id: str, case_id: str, req: CasePatch):
    pk = f"TENANT#{tenant_id}"
    sk = f"CASE#{case_id}"

    try:
        item = CaseModel.get(pk, sk)
    except CaseModel.DoesNotExist:
        raise HTTPException(status_code=404, detail="Case not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read case: {e}")

    now = datetime.now(timezone.utc)

    # Merge payload
    if req.payload is not None:
        existing = json.loads(item.payload_json) if item.payload_json else {}
        existing.update(req.payload)
        item.payload_json = json.dumps(existing, separators=(",", ":"), ensure_ascii=False)

    # Update deal
    if req.deal is not None:
        item.deal = req.deal.model_dump(exclude_none=True)

    # Update status
    if req.status is not None:
        item.status = req.status
        item.gsi2pk = f"{pk}#STATUS#{req.status}"

    # Calculations
    if req.calculations:
        if "ltv" in req.calculations:
            item.ltv = float(req.calculations["ltv"])
        if "front_dti" in req.calculations:
            item.front_dti = float(req.calculations["front_dti"])
        if "back_dti" in req.calculations:
            item.back_dti = float(req.calculations["back_dti"])

    # Risk flags
    if req.risk_flags is not None:
        item.risk_flags_json = json.dumps(req.risk_flags, separators=(",", ":"), ensure_ascii=False)

    item.updated_at = now
    item.gsi2sk = iso(now)

    try:
        item.save()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update case: {e}")

    # Event
    ev = EventModel(
        pk=pk,
        sk=f"EVENT#{case_id}#{iso(now)}",
        case_id=case_id,
        tenant_id=tenant_id,
        event_type="updated",
        actor_user_id=None,
        diff_summary="Case updated",
        trace_id=None,
    )
    try:
        ev.save()
    except Exception:
        pass

    return to_case_out(item)