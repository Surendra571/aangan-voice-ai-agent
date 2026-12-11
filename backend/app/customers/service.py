"""Customer data access and service layer."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.enums import IdentityVerificationStatus, Language
from app.core.exceptions import ConflictError, ResourceNotFoundError
from app.core.logging import get_logger
from app.core.security import mask_phone_number
from app.models.customer import Customer
from app.schemas.customer import CustomerCreate

logger = get_logger(__name__)


class CustomerService:
    """Handles customer registration, lookup, and filtered listing."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create_customer(self, payload: CustomerCreate) -> Customer:
        """Create a new customer record if the phone number is not already registered."""
        existing = self._db.scalar(
            select(Customer).where(Customer.phone_number == payload.phone_number)
        )
        if existing is not None:
            raise ConflictError("A customer with this phone number already exists.")

        customer = Customer(
            customer_name=payload.customer_name,
            phone_number=payload.phone_number,
            preferred_language=payload.preferred_language,
            identity_verification_status=payload.identity_verification_status,
        )
        self._db.add(customer)
        self._db.commit()
        self._db.refresh(customer)

        logger.info(
            "customer.created",
            customer_id=str(customer.id),
            phone_masked=mask_phone_number(customer.phone_number),
            preferred_language=customer.preferred_language.value,
        )
        return customer

    def get_customer(self, customer_id: UUID) -> Customer:
        """Fetch a customer by ID or raise ResourceNotFoundError."""
        customer = self._db.get(Customer, customer_id)
        if customer is None:
            raise ResourceNotFoundError(f"Customer {customer_id} not found.")
        return customer

    def list_customers(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
        preferred_language: Language | None = None,
        identity_verification_status: IdentityVerificationStatus | None = None,
        search: str | None = None,
    ) -> tuple[list[Customer], int]:
        """Return paginated customers and total matching count."""
        stmt = select(Customer)
        count_stmt = select(func.count()).select_from(Customer)

        if preferred_language is not None:
            stmt = stmt.where(Customer.preferred_language == preferred_language)
            count_stmt = count_stmt.where(
                Customer.preferred_language == preferred_language
            )

        if identity_verification_status is not None:
            stmt = stmt.where(
                Customer.identity_verification_status == identity_verification_status
            )
            count_stmt = count_stmt.where(
                Customer.identity_verification_status == identity_verification_status
            )

        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(Customer.customer_name.ilike(pattern))
            count_stmt = count_stmt.where(Customer.customer_name.ilike(pattern))

        total = self._db.scalar(count_stmt) or 0
        items = list(
            self._db.scalars(
                stmt.order_by(Customer.created_at.desc()).limit(limit).offset(offset)
            )
        )
        return items, total
