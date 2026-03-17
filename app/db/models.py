from __future__ import annotations

from datetime import datetime, timezone
from pynamodb.models import Model
from pynamodb.attributes import (
    UnicodeAttribute,
    UTCDateTimeAttribute,
    MapAttribute,
    NumberAttribute,
)
from app.core.config import settings

def now_utc() -> datetime:
    return datetime.now(timezone.utc)

class CreatedByMap(MapAttribute):
    user_id = UnicodeAttribute(null=True)
    role = UnicodeAttribute(null=True)

class DealMap(MapAttribute):
    purpose = UnicodeAttribute(null=True)
    occupancy = UnicodeAttribute(null=True)
    property_type = UnicodeAttribute(null=True)
    state = UnicodeAttribute(null=True)
    target_close_days = NumberAttribute(null=True)

class LoanTermsMap(MapAttribute):
    rate = NumberAttribute(null=True)                    # e.g. 6.75 (percent)
    term_months = NumberAttribute(null=True)             # e.g. 360
    amortization_type = UnicodeAttribute(null=True)      # e.g. "fixed" | "arm"

class CaseModel(Model):
    """
    Top-level CASE item.
    """
    class Meta:
        table_name = settings.dynamo_table_name
        region = settings.aws_region
        if settings.dynamo_endpoint_url:
            host = settings.dynamo_endpoint_url

    pk = UnicodeAttribute(hash_key=True, attr_name='PK')   # TENANT#{tenant_id}
    sk = UnicodeAttribute(range_key=True, attr_name='SK')  # CASE#{case_id}

    entity_type = UnicodeAttribute(default="CASE")
    case_id = UnicodeAttribute()
    tenant_id = UnicodeAttribute()
    created_at = UTCDateTimeAttribute(default=now_utc)
    updated_at = UTCDateTimeAttribute(default=now_utc)

    status = UnicodeAttribute(default="intake")  # intake|submitted|approved|denied|withdrawn|stalled

    created_by = CreatedByMap(null=True)
    deal = DealMap(null=True)
    loan_terms = LoanTermsMap(null=True)

    # Store your big JSON sections as MapAttributes or raw JSON strings.
    # PynamoDB MapAttribute is best when you know structure; otherwise use UnicodeAttribute JSON.
    payload_json = UnicodeAttribute(null=True)  # flexible: entire schema as JSON string (optional)

    # Calculations (optional fields)
    ltv = NumberAttribute(null=True)
    front_dti = NumberAttribute(null=True)
    back_dti = NumberAttribute(null=True)

    # Risk flags stored as JSON string for flexibility
    risk_flags_json = UnicodeAttribute(null=True)

    # GSI helpers (optional; only if you add GSIs in CloudFormation)
    gsi1pk = UnicodeAttribute(null=True, attr_name='GSI1PK')  # CASE#{case_id}
    gsi1sk = UnicodeAttribute(null=True, attr_name='GSI1SK')  # TENANT#{tenant_id}
    gsi2pk = UnicodeAttribute(null=True, attr_name='GSI2PK')  # TENANT#{tenant_id}#STATUS#{status}
    gsi2sk = UnicodeAttribute(null=True, attr_name='GSI2SK')  # updated_at ISO string
    gsi3pk = UnicodeAttribute(null=True, attr_name='GSI3PK')  # TENANT#{tenant_id}#USER#{user_id}
    gsi3sk = UnicodeAttribute(null=True, attr_name='GSI3SK')  # created_at ISO string

class EventModel(Model):
    """
    EVENT items for audit trail.
    """
    class Meta:
        table_name = settings.dynamo_table_name
        region = settings.aws_region
        if settings.dynamo_endpoint_url:
            host = settings.dynamo_endpoint_url

    pk = UnicodeAttribute(hash_key=True, attr_name='PK')   # TENANT#{tenant_id}
    sk = UnicodeAttribute(range_key=True, attr_name='SK')  # EVENT#{case_id}#{timestamp_iso}

    entity_type = UnicodeAttribute(default="EVENT")
    case_id = UnicodeAttribute()
    tenant_id = UnicodeAttribute()

    created_at = UTCDateTimeAttribute(default=now_utc)
    event_type = UnicodeAttribute()  # created|updated|calculated|rag_query|snapshot|outcome_updated
    actor_user_id = UnicodeAttribute(null=True)
    diff_summary = UnicodeAttribute(null=True)   # short text
    trace_id = UnicodeAttribute(null=True)