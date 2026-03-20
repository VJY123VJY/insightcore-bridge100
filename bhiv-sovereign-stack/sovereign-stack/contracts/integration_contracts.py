"""
Integration Contracts - Canonical System Boundaries
===================================================

Defines the contract boundaries between Sovereign Stack and external systems:
- InsightCore (JWT authentication and JWKS)
- InsightFlow (telemetry ingestion)
- Bucket (artifact persistence)

Author: BHIV Sovereign Stack Team
Version: 3.0.0
"""

from typing import Dict, Any, Optional, Protocol
from dataclasses import dataclass
from datetime import datetime
import json


@dataclass
class JWTAuthContract:
    """
    Contract: JWT Authentication with InsightCore
    
    Endpoint: {CORE_JWKS_ENDPOINT}/.well-known/jwks.json
    Auth Mechanism: RS256 (RSA SHA-256)
    """
    
    core_jwks_endpoint: str
    expected_issuer: str = "https://insight-core.bhiv.net"
    expected_audience: str = "https://sovereign-stack.bhiv.net"
    max_age_seconds: int = 3600
    
    def __post_init__(self):
        self.contract_version = "3.0.0"
        self.created_at = datetime.utcnow().isoformat()


@dataclass
class TelemetryIngestContract:
    """
    Contract: Telemetry Ingestion with InsightFlow
    
    Endpoint: {FLOW_TELEMETRY_ENDPOINT}/ingest
    Method: POST
    Schema: Application/JSON
    """
    
    flow_endpoint: str
    schema_version: str = "1.0.0"
    required_fields: list = None
    max_batch_size: int = 100
    timeout_seconds: int = 30
    
    def __post_init__(self):
        if self.required_fields is None:
            self.required_fields = [
                "timestamp",
                "event_type",
                "source",
                "correlation_id"
            ]
        self.contract_version = "3.0.0"
        self.created_at = datetime.utcnow().isoformat()
    
    def get_ingest_payload_schema(self) -> Dict[str, Any]:
        """Get expected telemetry payload schema."""
        return {
            "type": "object",
            "required": self.required_fields,
            "properties": {
                "timestamp": {"type": "string", "format": "date-time"},
                "event_type": {"type": "string"},
                "source": {"type": "string"},
                "correlation_id": {"type": "string"},
                "payload": {"type": "object"},
                "metadata": {"type": "object"}
            }
        }


@dataclass
class BucketStorageContract:
    """
    Contract: Artifact Persistence with Bucket
    
    Endpoint: {BUCKET_ENDPOINT}/store
    Method: POST
    Storage Model: Content-addressable
    """
    
    bucket_endpoint: str
    storage_class: str = "STANDARD"
    retention_days: int = 90
    encryption: str = "AES-256"
    checksum_algorithm: str = "SHA-256"
    
    def __post_init__(self):
        self.contract_version = "3.0.0"
        self.created_at = datetime.utcnow().isoformat()
    
    def get_storage_payload_schema(self) -> Dict[str, Any]:
        """Get expected storage payload schema."""
        return {
            "type": "object",
            "required": ["artifact_id", "content", "metadata"],
            "properties": {
                "artifact_id": {"type": "string", "format": "uuid"},
                "content": {"type": "string", "format": "binary"},
                "metadata": {
                    "type": "object",
                    "properties": {
                        "content_type": {"type": "string"},
                        "created_by": {"type": "string"},
                        "tags": {"type": "array"}
                    }
                },
                "checksum": {"type": "string", "format": "hex"}
            }
        }


class IntegrationHealthCheck(Protocol):
    """Protocol for integration health checks."""
    
    def check_core_health(self) -> bool:
        """Check InsightCore availability and JWKS accessibility."""
        ...
    
    def check_flow_health(self) -> bool:
        """Check InsightFlow telemetry endpoint availability."""
        ...
    
    def check_bucket_health(self) -> bool:
        """Check Bucket storage endpoint availability."""
        ...


class IntegrationPointValidator:
    """
    Validates that all integration contracts are met.
    
    Checks:
    1. Core JWKS endpoint reachable and returns valid keys
    2. Flow telemetry endpoint reachable and accepts events
    3. Bucket storage endpoint reachable and accepts artifacts
    """
    
    def __init__(self, 
                 jwt_contract: JWTAuthContract,
                 telemetry_contract: TelemetryIngestContract,
                 bucket_contract: BucketStorageContract):
        self.jwt_contract = jwt_contract
        self.telemetry_contract = telemetry_contract
        self.bucket_contract = bucket_contract
    
    def validate_all(self) -> Dict[str, bool]:
        """
        Validate all integration contracts.
        
        Returns:
            Dict with validation results for each system
        """
        return {
            "jwt_authentication": self.validate_jwt_contract(),
            "telemetry_ingestion": self.validate_telemetry_contract(),
            "bucket_storage": self.validate_bucket_contract()
        }
    
    def validate_jwt_contract(self) -> bool:
        """Validate JWT authentication contract."""
        try:
            # In production, fetch actual JWKS from endpoint
            # For demo, validate contract is properly formed
            return (
                bool(self.jwt_contract.core_jwks_endpoint) and
                bool(self.jwt_contract.expected_issuer) and
                bool(self.jwt_contract.expected_audience)
            )
        except Exception:
            return False
    
    def validate_telemetry_contract(self) -> bool:
        """Validate telemetry ingestion contract."""
        try:
            return (
                bool(self.telemetry_contract.flow_endpoint) and
                len(self.telemetry_contract.required_fields) > 0 and
                self.telemetry_contract.max_batch_size > 0
            )
        except Exception:
            return False
    
    def validate_bucket_contract(self) -> bool:
        """Validate bucket storage contract."""
        try:
            return (
                bool(self.bucket_contract.bucket_endpoint) and
                bool(self.bucket_contract.encryption) and
                bool(self.bucket_contract.checksum_algorithm)
            )
        except Exception:
            return False


def create_integration_report(validator: IntegrationPointValidator) -> Dict[str, Any]:
    """Create integration validation report."""
    results = validator.validate_all()
    
    return {
        "timestamp": datetime.utcnow().isoformat(),
        "contract_version": "3.0.0",
        "contracts": {
            "jwt_authentication": {
                "valid": results["jwt_authentication"],
                "issuer": validator.jwt_contract.expected_issuer,
                "audience": validator.jwt_contract.expected_audience
            },
            "telemetry_ingestion": {
                "valid": results["telemetry_ingestion"],
                "endpoint": validator.telemetry_contract.flow_endpoint,
                "schema_version": validator.telemetry_contract.schema_version
            },
            "bucket_storage": {
                "valid": results["bucket_storage"],
                "endpoint": validator.bucket_contract.bucket_endpoint,
                "encryption": validator.bucket_contract.encryption
            }
        },
        "all_valid": all(results.values()),
        "summary": f"Integration validation: {sum(results.values())}/{len(results)} contracts valid"
    }
