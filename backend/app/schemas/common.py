"""Common API response envelopes and pagination schemas."""

from pydantic import BaseModel, Field


class ApiResponse[T](BaseModel):
    """Consistent single-resource API response envelope."""

    success: bool = True
    data: T
    message: str | None = None


class PaginatedMeta(BaseModel):
    """Pagination metadata."""

    total: int = Field(ge=0)
    limit: int = Field(ge=1)
    offset: int = Field(ge=0)


class PaginatedResponse[T](BaseModel):
    """Consistent paginated list API response envelope."""

    success: bool = True
    data: list[T]
    meta: PaginatedMeta
