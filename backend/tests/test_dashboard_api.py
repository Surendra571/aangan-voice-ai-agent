"""Tests for dashboard listing, callback updates, and Retell status/test endpoints."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.enums import (
    CallbackStatus,
    ConversationStatus,
    EligibilityStatus,
    Language,
)
from app.models import (
    CallbackRequest,
    Conversation,
    Customer,
    EligibilityApplication,
)


def test_dashboard_list_and_callback_endpoints(
    client: TestClient, db_session: Session
) -> None:
    customer = Customer(
        customer_name="Dashboard Sample",
        phone_number="+919000000950",
        preferred_language=Language.ENGLISH,
    )
    conv = Conversation(
        customer=customer,
        status=ConversationStatus.ACTIVE,
        current_question="property_type",
        language=Language.ENGLISH,
    )
    elig = EligibilityApplication(
        conversation=conv,
        eligibility_status=EligibilityStatus.QUALIFIED,
    )
    cb = CallbackRequest(
        customer=customer,
        conversation=conv,
        callback_type="SENIOR_LOAN_EXPERT",
        status=CallbackStatus.PENDING,
    )
    db_session.add_all([customer, conv, elig, cb])
    db_session.commit()

    convs_resp = client.get("/api/v1/conversations?status=ACTIVE")
    assert convs_resp.status_code == 200
    assert convs_resp.json()["meta"]["total"] == 1

    elig_resp = client.get("/api/v1/eligibility?eligibility_status=QUALIFIED")
    assert elig_resp.status_code == 200
    assert elig_resp.json()["meta"]["total"] == 1
    elig_id = elig_resp.json()["data"][0]["id"]

    elig_detail = client.get(f"/api/v1/eligibility/{elig_id}")
    assert elig_detail.status_code == 200

    cb_list = client.get("/api/v1/callbacks?status=PENDING")
    assert cb_list.status_code == 200
    assert cb_list.json()["meta"]["total"] == 1

    cb_patch = client.patch(
        f"/api/v1/callbacks/{cb.id}",
        json={"status": "SCHEDULED", "notes": "Scheduled for 4 PM"},
    )
    assert cb_patch.status_code == 200
    assert cb_patch.json()["data"]["status"] == "SCHEDULED"

    retell_st = client.get("/api/v1/retell/status")
    assert retell_st.status_code == 200
    assert "data_retention_days" in retell_st.json()["data"]

    test_agent = client.post(
        "/api/v1/retell/test-agent",
        json={"utterance": "Residential flat, sole ownership, need 40 lakh for 10 years"},
    )
    assert test_agent.status_code == 200
    assert "property_type" in test_agent.json()["data"]["extracted_fields"]
