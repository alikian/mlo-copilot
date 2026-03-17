from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional, Any
from fastapi import APIRouter, HTTPException, Query
from app.schemas.case import CaseCreate, CaseOut, Deal, LoanTerms
from app.db.models import CaseModel, EventModel
from app.utils.ids import new_uuid

router = APIRouter(tags=["cases"])

def iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()

def deep_merge(base: dict, updates: dict) -> dict:
    """
    Deep merge two dictionaries. Updates are merged into base.
    For lists, the entire list is replaced (not merged).
    For dicts, recursively merge.
    """
    result = base.copy()
    for key, value in updates.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            # Recursively merge nested dicts
            result[key] = deep_merge(result[key], value)
        else:
            # Replace value (including lists and primitives)
            result[key] = value
    return result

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

    loan_terms = None
    if item.loan_terms:
        loan_terms = LoanTerms(
            rate=float(item.loan_terms.rate) if item.loan_terms.rate is not None else None,
            term_months=int(item.loan_terms.term_months) if item.loan_terms.term_months is not None else None,
            amortization_type=item.loan_terms.amortization_type,
        )

    return CaseOut(
        case_id=item.case_id,
        tenant_id=item.tenant_id,
        status=item.status,  # type: ignore
        created_at=item.created_at,
        updated_at=item.updated_at,
        deal=deal,
        loan_terms=loan_terms,
        payload=payload,
        calculations=calculations,
        risk_flags=risk_flags,
    )

# List cases for a tenant
@router.get("/tenants/{tenant_id}/cases", response_model=list[CaseOut])
def list_cases(
    tenant_id: str,
    status: Optional[str] = Query(None, description="Optional status filter"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of cases to return")
):
    """
    List all cases for a tenant, optionally filtered by status.
    Uses DynamoDB Query on the partition key TENANT#{tenant_id}.
    """
    pk = f"TENANT#{tenant_id}"

    try:
        # Query all items with PK = TENANT#{tenant_id} and SK begins with "CASE#"
        results = CaseModel.query(
            hash_key=pk,
            range_key_condition=CaseModel.sk.startswith("CASE#"),
            limit=limit
        )

        cases = []
        for item in results:
            # Filter by status if provided
            if status is None or item.status == status:
                cases.append(to_case_out(item))

        return cases
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list cases: {e}")

# Create a new case
@router.post("/tenants/{tenant_id}/cases", response_model=CaseOut)
def create_case(tenant_id: str, req: CaseCreate):
    case_id = new_uuid()
    pk = f"TENANT#{tenant_id}"
    sk = f"CASE#{case_id}"
    now = datetime.now(timezone.utc)

    payload_json = json.dumps(req.payload, separators=(",", ":"), ensure_ascii=False)

    created_by_map = None
    if req.created_by:
        created_by_map = {"user_id": req.created_by.user_id, "role": req.created_by.role}

    deal_map = None
    if req.deal:
        deal_map = req.deal.model_dump(exclude_none=True)

    loan_terms_map = None
    if req.loan_terms:
        loan_terms_map = req.loan_terms.model_dump(exclude_none=True)

    item = CaseModel(
        pk=pk,
        sk=sk,
        case_id=case_id,
        tenant_id=tenant_id,
        status=req.status,
        created_at=now,
        updated_at=now,
        payload_json=payload_json,
    )

    if created_by_map:
        item.created_by = created_by_map
    if deal_map:
        item.deal = deal_map
    if loan_terms_map:
        item.loan_terms = loan_terms_map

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
        tenant_id=tenant_id,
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

# Get a specific case
@router.get("/tenants/{tenant_id}/cases/{case_id}", response_model=CaseOut)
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

# Update a case
@router.patch("/tenants/{tenant_id}/cases/{case_id}", response_model=CaseOut)
def patch_case(tenant_id: str, case_id: str, req: dict[str, Any]):
    pk = f"TENANT#{tenant_id}"
    sk = f"CASE#{case_id}"

    try:
        item = CaseModel.get(pk, sk)
    except CaseModel.DoesNotExist:
        raise HTTPException(status_code=404, detail="Case not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read case: {e}")

    now = datetime.now(timezone.utc)

    # DEBUG: Log incoming request
    print(f"\n{'='*60}")
    print(f"PATCH REQUEST - Case: {case_id}")
    print(f"Request keys: {list(req.keys())}")
    print(f"Has 'payload' key: {'payload' in req}")
    print(f"Has 'borrowers' key: {'borrowers' in req}")
    if 'borrowers' in req:
        print(f"Borrowers count: {len(req['borrowers'])}")
        print(f"First borrower keys: {list(req['borrowers'][0].keys()) if req['borrowers'] else 'None'}")

    # Handle both structured format (with "payload" key) and flat format (everything in req)
    # If there's a "payload" key, use it; otherwise treat the entire request as payload
    if "payload" in req:
        # Structured format: {"payload": {...}, "deal": {...}, "status": "..."}
        payload_update = req.get("payload")
        print(f"Using STRUCTURED format")
    else:
        # Flat format: {"deal": {...}, "borrowers": [...], "income": {...}}
        # Everything except special keys goes into payload
        special_keys = {"status", "calculations", "risk_flags", "loan_terms"}
        payload_update = {k: v for k, v in req.items() if k not in special_keys and k != "deal"}
        print(f"Using FLAT format")
        print(f"Payload update keys: {list(payload_update.keys())}")

    # Merge payload using deep merge
    if payload_update:
        existing = json.loads(item.payload_json) if item.payload_json else {}
        print(f"Existing payload keys: {list(existing.keys())}")
        merged = deep_merge(existing, payload_update)
        print(f"Merged payload keys: {list(merged.keys())}")
        if 'borrowers' in merged:
            print(f"Merged borrowers count: {len(merged['borrowers'])}")
        item.payload_json = json.dumps(merged, separators=(",", ":"), ensure_ascii=False)
        print(f"Saved payload_json length: {len(item.payload_json)}")
        print(f"{'='*60}\n")

    # Update deal (can be in req.deal or req.payload.deal depending on format)
    if "deal" in req and req["deal"] is not None:
        deal_data = req["deal"]
        # Convert dict to proper format if needed, filtering out None values
        item.deal = {k: v for k, v in deal_data.items() if v is not None}

    # Update loan_terms
    if "loan_terms" in req and req["loan_terms"] is not None:
        lt_data = req["loan_terms"]
        if isinstance(lt_data, dict):
            item.loan_terms = {k: v for k, v in lt_data.items() if v is not None}

    # Update status
    if "status" in req and req["status"] is not None:
        item.status = req["status"]
        item.gsi2pk = f"{pk}#STATUS#{req['status']}"

    # Calculations
    calculations = req.get("calculations")
    if calculations:
        if "ltv" in calculations:
            item.ltv = float(calculations["ltv"])
        if "front_dti" in calculations:
            item.front_dti = float(calculations["front_dti"])
        if "back_dti" in calculations:
            item.back_dti = float(calculations["back_dti"])

    # Risk flags
    risk_flags = req.get("risk_flags")
    if risk_flags is not None:
        item.risk_flags_json = json.dumps(risk_flags, separators=(",", ":"), ensure_ascii=False)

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

# Debug endpoint to see raw DynamoDB data
@router.get("/tenants/{tenant_id}/cases/{case_id}/debug")
def debug_case(tenant_id: str, case_id: str):
    """Debug endpoint to see raw data from DynamoDB"""
    pk = f"TENANT#{tenant_id}"
    sk = f"CASE#{case_id}"

    try:
        item = CaseModel.get(pk, sk)
    except CaseModel.DoesNotExist:
        raise HTTPException(status_code=404, detail="Case not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read case: {e}")

    # Parse the payload_json
    payload = json.loads(item.payload_json) if item.payload_json else {}

    return {
        "case_id": item.case_id,
        "tenant_id": item.tenant_id,
        "status": item.status,
        "payload_json_raw": item.payload_json,
        "payload_parsed": payload,
        "borrowers_in_payload": payload.get("borrowers", []),
        "borrowers_count": len(payload.get("borrowers", [])),
        "deal": {
            "purpose": item.deal.purpose if item.deal else None,
            "occupancy": item.deal.occupancy if item.deal else None,
            "property_type": item.deal.property_type if item.deal else None,
            "state": item.deal.state if item.deal else None,
        } if item.deal else None,
        "updated_at": item.updated_at,
    }

# Perform calculations on a case
@router.post("/tenants/{tenant_id}/cases/{case_id}/calculate")
def calculate_case(tenant_id: str, case_id: str, payload: Optional[dict[str, Any]] = None):
    """
    Perform calculations on a case (LTV, DTI, etc.)
    Updates the calculations fields and creates an event.
    """
    pk = f"TENANT#{tenant_id}"
    sk = f"CASE#{case_id}"

    try:
        item = CaseModel.get(pk, sk)
    except CaseModel.DoesNotExist:
        raise HTTPException(status_code=404, detail="Case not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read case: {e}")

    now = datetime.now(timezone.utc)

    payload = payload or {}

    # Calculate values from the stored case payload in DynamoDB.
    case_payload = json.loads(item.payload_json) if item.payload_json else {}

    def to_float(value: Any) -> Optional[float]:
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            cleaned = value.strip().replace(",", "").replace("$", "")
            if cleaned == "" or cleaned.lower() == "unknown":
                return None
            if cleaned.endswith("%"):
                cleaned = cleaned[:-1]
            try:
                return float(cleaned)
            except ValueError:
                return None
        return None

    property_data = case_payload.get("property", {}) if isinstance(case_payload.get("property"), dict) else {}
    print(f"Property data keys:", list(property_data.keys()))
    print(property_data)
    liabilities_data = case_payload.get("liabilities", {}) if isinstance(case_payload.get("liabilities"), dict) else {}
    income_data = case_payload.get("income", {}) if isinstance(case_payload.get("income"), dict) else {}

    loan_amount = to_float(property_data.get("loan_amount"))
    estimated_value = to_float(property_data.get("estimated_value"))
    purchase_price = to_float(property_data.get("purchase_price"))
    collateral_value = estimated_value if estimated_value and estimated_value > 0 else purchase_price

    monthly_income = to_float(income_data.get("monthly_gross_income"))
    housing_payment = to_float(liabilities_data.get("future_housing_payment_est"))
    monthly_debts_total = to_float(liabilities_data.get("monthly_debts_total"))

    if loan_amount is not None and collateral_value is not None and collateral_value > 0:
        item.ltv = round((loan_amount / collateral_value) * 100, 2)

    if monthly_income is not None and monthly_income > 0 and housing_payment is not None:
        item.front_dti = round((housing_payment / monthly_income) * 100, 2)

    if monthly_income is not None and monthly_income > 0 and housing_payment is not None:
        debts = monthly_debts_total if monthly_debts_total is not None else 0.0
        item.back_dti = round(((housing_payment + debts) / monthly_income) * 100, 2)

    item.updated_at = now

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
        event_type="calculated",
        actor_user_id=payload.get("actor_user_id"),
        diff_summary="Calculations performed",
        trace_id=payload.get("trace_id"),
    )
    try:
        ev.save()
    except Exception:
        pass

    return {
        "case_id": case_id,
        "calculations": {
            "ltv": item.ltv,
            "front_dti": item.front_dti,
            "back_dti": item.back_dti,
        },
        "updated_at": item.updated_at,
    }

# Query guidelines for a case
@router.post("/tenants/{tenant_id}/cases/{case_id}/guidelines/query")
def query_guidelines(tenant_id: str, case_id: str, payload: dict[str, Any]):
    """
    Query RAG system for guideline information related to this case.
    Creates an event for audit trail.
    """
    pk = f"TENANT#{tenant_id}"
    sk = f"CASE#{case_id}"

    try:
        item = CaseModel.get(pk, sk)
    except CaseModel.DoesNotExist:
        raise HTTPException(status_code=404, detail="Case not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read case: {e}")

    now = datetime.now(timezone.utc)

    # TODO: Implement RAG query logic here
    query = payload.get("query", "")

    # Event
    ev = EventModel(
        pk=pk,
        sk=f"EVENT#{case_id}#{iso(now)}",
        case_id=case_id,
        tenant_id=tenant_id,
        event_type="rag_query",
        actor_user_id=payload.get("actor_user_id"),
        diff_summary=f"Guidelines query: {query[:100]}",
        trace_id=payload.get("trace_id"),
    )
    try:
        ev.save()
    except Exception:
        pass

    return {
        "case_id": case_id,
        "query": query,
        "response": "TODO: Implement RAG query",
        "timestamp": now,
    }

# Create a snapshot of case state
@router.post("/tenants/{tenant_id}/cases/{case_id}/snapshot")
def create_snapshot(tenant_id: str, case_id: str, payload: Optional[dict[str, Any]] = None):
    """
    Create a snapshot of the current case state.
    Creates an event for audit trail.
    """
    pk = f"TENANT#{tenant_id}"
    sk = f"CASE#{case_id}"

    try:
        item = CaseModel.get(pk, sk)
    except CaseModel.DoesNotExist:
        raise HTTPException(status_code=404, detail="Case not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read case: {e}")

    now = datetime.now(timezone.utc)

    # TODO: Store snapshot in DynamoDB or S3
    snapshot_data = {
        "case_id": item.case_id,
        "tenant_id": item.tenant_id,
        "status": item.status,
        "payload": json.loads(item.payload_json) if item.payload_json else {},
        "calculations": {
            "ltv": item.ltv,
            "front_dti": item.front_dti,
            "back_dti": item.back_dti,
        },
        "timestamp": iso(now),
    }

    # Event
    payload = payload or {}
    ev = EventModel(
        pk=pk,
        sk=f"EVENT#{case_id}#{iso(now)}",
        case_id=case_id,
        tenant_id=tenant_id,
        event_type="snapshot",
        actor_user_id=payload.get("actor_user_id"),
        diff_summary="Snapshot created",
        trace_id=payload.get("trace_id"),
    )
    try:
        ev.save()
    except Exception:
        pass

    return {
        "case_id": case_id,
        "snapshot": snapshot_data,
        "created_at": now,
    }

# Update case outcome
@router.post("/tenants/{tenant_id}/cases/{case_id}/outcome")
def update_outcome(tenant_id: str, case_id: str, payload: dict[str, Any]):
    """
    Update the outcome/decision for a case.
    Creates an event for audit trail.
    """
    pk = f"TENANT#{tenant_id}"
    sk = f"CASE#{case_id}"

    try:
        item = CaseModel.get(pk, sk)
    except CaseModel.DoesNotExist:
        raise HTTPException(status_code=404, detail="Case not found")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read case: {e}")

    now = datetime.now(timezone.utc)

    # Update status if provided
    new_status = payload.get("status")
    if new_status:
        item.status = new_status
        item.gsi2pk = f"{pk}#STATUS#{new_status}"

    # Store outcome in payload
    existing_payload = json.loads(item.payload_json) if item.payload_json else {}
    existing_payload["outcome"] = payload.get("outcome", {})
    item.payload_json = json.dumps(existing_payload, separators=(",", ":"), ensure_ascii=False)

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
        event_type="outcome_updated",
        actor_user_id=payload.get("actor_user_id"),
        diff_summary=f"Outcome updated: {new_status or 'no status change'}",
        trace_id=payload.get("trace_id"),
    )
    try:
        ev.save()
    except Exception:
        pass

    return to_case_out(item)

