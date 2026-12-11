"""Typed application exceptions."""


class AanganError(Exception):
    """Base exception for Aangan Voice AI."""


class ConfigurationError(AanganError):
    """Raised when required configuration is missing or invalid."""


class ExternalIntegrationError(AanganError):
    """Raised when an external service (e.g. Retell AI) fails or times out."""


class ResourceNotFoundError(AanganError):
    """Raised when a requested domain entity does not exist."""


class ConflictError(AanganError):
    """Raised when an operation violates a uniqueness or state constraint."""
