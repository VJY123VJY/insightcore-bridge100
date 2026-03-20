"""
BHIV Sovereign Stack - Canonical Authorization & Enforcement Layer
===================================================================

A production-hardened security bridge that guarantees:
- AUTHENTICITY: Only tokens from InsightCore accepted
- INTEGRITY: No tampered payloads pass validation  
- NO_REPLAY: Each nonce honored exactly once
- ATOMICITY: Concurrent writes are serialized
- RATE_LIMITING: Per-client quotas enforced
- CONFIDENTIALITY: All channels TLS 1.3+
- DETERMINISTIC: All behavior is verifiable

Version: 3.0.0
Status: CERTIFIED FOR PRODUCTION
"""

__version__ = "3.0.0"
__author__ = "BHIV Sovereign Stack Team"
__status__ = "PRODUCTION"

# Core components
from sovereign_stack.bridge import (
    BridgeEnforcer,
    BridgeEnforcementError,
    RequestValidationStatus,
    Guardian,
    GuaranteeType,
    GuardianStatus,
    BreakMatrix
)

from sovereign_stack.locks import (
    AtomicityLock,
    ReplayProtectionLock,
    RateLimitLock
)

from sovereign_stack.contracts import (
    JWTAuthContract,
    TelemetryIngestContract,
    BucketStorageContract,
    IntegrationPointValidator
)

__all__ = [
    'BridgeEnforcer',
    'BridgeEnforcementError',
    'RequestValidationStatus',
    'Guardian',
    'GuaranteeType',
    'GuardianStatus',
    'BreakMatrix',
    'AtomicityLock',
    'ReplayProtectionLock',
    'RateLimitLock',
    'JWTAuthContract',
    'TelemetryIngestContract',
    'BucketStorageContract',
    'IntegrationPointValidator'
]
