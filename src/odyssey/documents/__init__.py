"""Multi-format document processing with graceful optional dependencies."""

from odyssey.documents.processor import (
    DocumentCapabilities,
    DocumentProcessor,
    get_document_capabilities,
)

__all__ = ["DocumentCapabilities", "DocumentProcessor", "get_document_capabilities"]
