"""FastAPI dependency injection helpers."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.calls.service import CallService
from app.conversation.service import ConversationService
from app.core.config import Settings, get_settings
from app.customers.service import CustomerService
from app.database.session import get_db
from app.integrations.retell.client import RetellClient
from app.services.analytics import AnalyticsService

SettingsDep = Annotated[Settings, Depends(get_settings)]
DbSessionDep = Annotated[Session, Depends(get_db)]


def get_retell_client(settings: SettingsDep) -> RetellClient:
    """Provide a RetellClient configured from application settings."""
    return RetellClient(settings)


def get_customer_service(db: DbSessionDep) -> CustomerService:
    """Provide a request-scoped CustomerService."""
    return CustomerService(db)


def get_conversation_service(db: DbSessionDep) -> ConversationService:
    """Provide a request-scoped ConversationService."""
    return ConversationService(db)


def get_call_service(db: DbSessionDep) -> CallService:
    """Provide a request-scoped CallService."""
    return CallService(db)


def get_analytics_service(db: DbSessionDep) -> AnalyticsService:
    """Provide a request-scoped AnalyticsService."""
    return AnalyticsService(db)


CustomerServiceDep = Annotated[CustomerService, Depends(get_customer_service)]
ConversationServiceDep = Annotated[
    ConversationService, Depends(get_conversation_service)
]
CallServiceDep = Annotated[CallService, Depends(get_call_service)]
AnalyticsServiceDep = Annotated[AnalyticsService, Depends(get_analytics_service)]
RetellClientDep = Annotated[RetellClient, Depends(get_retell_client)]
