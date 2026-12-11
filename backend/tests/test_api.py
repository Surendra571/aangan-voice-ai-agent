"""API endpoint integration tests for customers, conversations, calls, and analytics."""

from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.enums import (
    CallStatus,
    ConversationStatus,
    EligibilityStatus,
    IdentityVerificationStatus,
    Language,
)
from app.models import CallbackRequest, CallRecord, Conversation, Customer


def test_create_and_get_customer(client: TestClient) -> None:
    """POST and GET /api/v1/customers should persist customer and mask phone number."""
    create_resp = client.post(
        "/api/v1/customers",
        json={
            "customer_name": "Sample Customer One",
            "phone_number": "+91 90000-00011",
            "preferred_language": "hi",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["success"] is True
    customer_id = created["data"]["id"]
    assert created["data"]["customer_name"] == "Sample Customer One"
    assert created["data"]["phone_number_masked"] == "+********0011"
    assert "phone_number" not in created["data"]
    assert created["data"]["preferred_language"] == "hi"
    assert created["data"]["identity_verification_status"] == "PENDING"

    get_resp = client.get(f"/api/v1/customers/{customer_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["data"]["id"] == customer_id


def test_create_customer_validation_and_conflict(client: TestClient) -> None:
    """Invalid input returns 422; duplicate phone number returns 409."""
    invalid_resp = client.post(
        "/api/v1/customers",
        json={"customer_name": "A", "phone_number": "123"},
    )
    assert invalid_resp.status_code == 422

    first = client.post(
        "/api/v1/customers",
        json={"customer_name": "Sample User", "phone_number": "+919000000022"},
    )
    assert first.status_code == 201

    duplicate = client.post(
        "/api/v1/customers",
        json={"customer_name": "Another User", "phone_number": "+919000000022"},
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "CONFLICT"


def test_list_customers_pagination_and_filtering(client: TestClient) -> None:
    """GET /api/v1/customers supports limit, offset, and filters."""
    customers = [
        {
            "customer_name": "Alpha Sample",
            "phone_number": "+919000000101",
            "preferred_language": "en",
            "identity_verification_status": "VERIFIED",
        },
        {
            "customer_name": "Beta Sample",
            "phone_number": "+919000000102",
            "preferred_language": "hi",
            "identity_verification_status": "PENDING",
        },
        {
            "customer_name": "Gamma Sample",
            "phone_number": "+919000000103",
            "preferred_language": "hi",
            "identity_verification_status": "VERIFIED",
        },
    ]
    for payload in customers:
        assert client.post("/api/v1/customers", json=payload).status_code == 201

    page_resp = client.get("/api/v1/customers?limit=2&offset=0")
    assert page_resp.status_code == 200
    assert page_resp.json()["meta"] == {"total": 3, "limit": 2, "offset": 0}
    assert len(page_resp.json()["data"]) == 2

    filtered_resp = client.get(
        "/api/v1/customers?preferred_language=hi&identity_verification_status=VERIFIED"
    )
    assert filtered_resp.status_code == 200
    assert filtered_resp.json()["meta"]["total"] == 1
    assert filtered_resp.json()["data"][0]["customer_name"] == "Gamma Sample"

    missing_resp = client.get(f"/api/v1/customers/{uuid4()}")
    assert missing_resp.status_code == 404


def test_conversations_and_eligibility_endpoints(client: TestClient) -> None:
    """POST/GET conversations and GET eligibility return persisted records."""
    cust_resp = client.post(
        "/api/v1/customers",
        json={
            "customer_name": "Conversation Sample",
            "phone_number": "+919000000201",
            "preferred_language": "hi",
        },
    )
    customer_id = cust_resp.json()["data"]["id"]

    conv_resp = client.post(
        "/api/v1/conversations",
        json={
            "customer_id": customer_id,
            "retell_call_id": "retell_api_001",
            "current_question": "identity_verification",
        },
    )
    assert conv_resp.status_code == 201
    conv_data = conv_resp.json()["data"]
    conv_id = conv_data["id"]
    assert conv_data["language"] == "hi"
    assert conv_data["status"] == "CREATED"

    get_conv = client.get(f"/api/v1/conversations/{conv_id}")
    assert get_conv.status_code == 200
    assert get_conv.json()["data"]["retell_call_id"] == "retell_api_001"

    elig_resp = client.get(f"/api/v1/conversations/{conv_id}/eligibility")
    assert elig_resp.status_code == 200
    elig_data = elig_resp.json()["data"]
    assert elig_data["conversation_id"] == conv_id
    assert elig_data["eligibility_status"] == "IN_PROGRESS"
    assert elig_data["property_type"] == "UNKNOWN"

    missing_customer_conv = client.post(
        "/api/v1/conversations",
        json={"customer_id": str(uuid4())},
    )
    assert missing_customer_conv.status_code == 404


def test_calls_and_analytics_overview_endpoints(
    client: TestClient, db_session: Session
) -> None:
    """GET /api/v1/calls, /calls/{id}, and /analytics/overview reflect real DB records."""
    customer = Customer(
        customer_name="Analytics Sample",
        phone_number="+919000000301",
        preferred_language=Language.ENGLISH,
        identity_verification_status=IdentityVerificationStatus.VERIFIED,
    )
    db_session.add(customer)
    db_session.flush()

    conv = Conversation(
        customer_id=customer.id,
        retell_call_id="retell_analytics_01",
        status=ConversationStatus.COMPLETED,
        language=Language.ENGLISH,
    )
    db_session.add(conv)
    db_session.flush()

    from app.models.eligibility import EligibilityApplication

    elig = EligibilityApplication(
        conversation_id=conv.id,
        requested_loan_amount=Decimal("2500000.00"),
        estimated_market_value=Decimal("6000000.00"),
        eligibility_status=EligibilityStatus.QUALIFIED,
    )
    call_1 = CallRecord(
        conversation_id=conv.id,
        retell_call_id="retell_analytics_01",
        call_status=CallStatus.COMPLETED,
        call_duration=120,
        transcript="Sample transcript 1",
    )
    call_2 = CallRecord(
        conversation_id=conv.id,
        retell_call_id="retell_analytics_02",
        call_status=CallStatus.NO_ANSWER,
        call_duration=None,
    )
    callback = CallbackRequest(
        customer_id=customer.id,
        conversation_id=conv.id,
        callback_type="SENIOR_LOAN_EXPERT",
    )
    db_session.add_all([elig, call_1, call_2, callback])
    db_session.commit()

    calls_resp = client.get("/api/v1/calls?call_status=COMPLETED")
    assert calls_resp.status_code == 200
    assert calls_resp.json()["meta"]["total"] == 1
    call_id = calls_resp.json()["data"][0]["id"]

    call_detail = client.get(f"/api/v1/calls/{call_id}")
    assert call_detail.status_code == 200
    assert call_detail.json()["data"]["call_duration"] == 120

    missing_call = client.get(f"/api/v1/calls/{uuid4()}")
    assert missing_call.status_code == 404

    analytics_resp = client.get("/api/v1/analytics/overview")
    assert analytics_resp.status_code == 200
    overview = analytics_resp.json()["data"]
    assert overview["total_customers"] == 1
    assert overview["total_conversations"] == 1
    assert overview["total_calls"] == 2
    assert overview["total_callback_requests"] == 1
    assert overview["average_call_duration_seconds"] == 120.0
    assert overview["eligibility_by_status"]["QUALIFIED"] == 1
    assert overview["calls_by_status"]["COMPLETED"] == 1
    assert overview["calls_by_status"]["NO_ANSWER"] == 1
