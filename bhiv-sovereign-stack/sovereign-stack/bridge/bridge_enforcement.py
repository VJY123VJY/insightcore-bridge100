"""
InsightBridge Enforcement Logic - Canonical Sovereign Stack
============================================================

This module implements the authoritative bridge enforcement mechanism
for the BHIV Sovereign Stack. It validates incoming requests against
JWT signatures, enforces rate limits, checks replay attacks, and 
maintains atomicity guarantees.

Author: BHIV Sovereign Stack Team
Version: 3.0.0
Integration: InsightCore, InsightFlow, Bucket
"""

import hashlib
import hmac
import json
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Tuple
from enum import Enum
import uuid

logger = logging.getLogger(__name__)


class RequestValidationStatus(Enum):
    """Canonical validation status codes."""
    VALID = "VALID"
    EXPIRED_JWT = "EXPIRED_JWT"
    TAMPERED_JWT = "TAMPERED_JWT"
    WRONG_ISSUER = "WRONG_ISSUER"
    WRONG_AUDIENCE = "WRONG_AUDIENCE"
    REPLAY_ATTEMPT = "REPLAY_ATTEMPT"
    RATE_LIMIT_BREACH = "RATE_LIMIT_BREACH"
    INVALID_SIGNATURE = "INVALID_SIGNATURE"
    MISSING_CLAIMS = "MISSING_CLAIMS"
    SYSTEM_OFFLINE = "SYSTEM_OFFLINE"


class BridgeEnforcementError(Exception):
    """Base exception for bridge enforcement failures."""
    def __init__(self, status: RequestValidationStatus, message: str):
        self.status = status
        self.message = message
        super().__init__(f"[{status.value}] {message}")


class BridgeEnforcer:
    """
    Core Bridge Enforcement Engine
    
    Validates all requests entering the sovereign stack through:
    1. JWT signature verification against Core JWKS
    2. JWT expiration validation
    3. Issuer and audience validation
    4. Replay attack detection
    5. Rate limiting enforcement
    6. Atomicity lock management
    """
    
    def __init__(self, 
                 core_jwks_endpoint: str,
                 issuer: str = "https://insight-core.bhiv.net",
                 audience: str = "https://sovereign-stack.bhiv.net",
                 rate_limit_requests: int = 100,
                 rate_limit_window_seconds: int = 60):
        """
        Initialize the Bridge Enforcer.
        
        Args:
            core_jwks_endpoint: JWKS endpoint from InsightCore
            issuer: Expected JWT issuer
            audience: Expected JWT audience
            rate_limit_requests: Max requests per window
            rate_limit_window_seconds: Time window for rate limiting
        """
        self.core_jwks_endpoint = core_jwks_endpoint
        self.issuer = issuer
        self.audience = audience
        self.rate_limit_requests = rate_limit_requests
        self.rate_limit_window_seconds = rate_limit_window_seconds
        
        # In-memory caches for demo; replace with Redis in production
        self._nonce_cache: Dict[str, float] = {}  # Replay protection
        self._rate_limit_counters: Dict[str, list] = {}  # Rate limiting
        self._atomicity_locks: Dict[str, Any] = {}  # Atomicity enforcement
        
        logger.info(
            f"BridgeEnforcer initialized | "
            f"issuer={issuer} | "
            f"audience={audience} | "
            f"rate_limit={rate_limit_requests}/{rate_limit_window_seconds}s"
        )
    
    def validate_request(self, 
                        request_data: Dict[str, Any],
                        jwt_token: str) -> Tuple[bool, RequestValidationStatus, Optional[Dict]]:
        """
        Validate incoming request with complete enforcement checks.
        
        Args:
            request_data: The request body/payload
            jwt_token: JWT bearer token
            
        Returns:
            Tuple of (is_valid, status, decoded_token)
        """
        try:
            # Step 1: Parse and validate JWT structure
            decoded = self._validate_jwt_structure(jwt_token)
            if not decoded:
                return (False, RequestValidationStatus.INVALID_SIGNATURE, None)
            
            # Step 2: Validate JWT signature
            if not self._validate_signature(jwt_token, decoded):
                return (False, RequestValidationStatus.TAMPERED_JWT, None)
            
            # Step 3: Validate issuer
            if decoded.get("iss") != self.issuer:
                return (False, RequestValidationStatus.WRONG_ISSUER, None)
            
            # Step 4: Validate audience
            if decoded.get("aud") != self.audience:
                return (False, RequestValidationStatus.WRONG_AUDIENCE, None)
            
            # Step 5: Check expiration
            if not self._check_expiration(decoded):
                return (False, RequestValidationStatus.EXPIRED_JWT, None)
            
            # Step 6: Replay attack detection
            subject = decoded.get("sub")
            nonce = decoded.get("nonce")
            if not self._check_replay_protection(subject, nonce):
                return (False, RequestValidationStatus.REPLAY_ATTEMPT, None)
            
            # Step 7: Rate limiting
            client_id = decoded.get("client_id", "unknown")
            if not self._check_rate_limit(client_id):
                return (False, RequestValidationStatus.RATE_LIMIT_BREACH, None)
            
            logger.info(f"Request validated | client={client_id} | subject={subject}")
            return (True, RequestValidationStatus.VALID, decoded)
            
        except Exception as e:
            logger.error(f"Validation error: {str(e)}")
            return (False, RequestValidationStatus.SYSTEM_OFFLINE, None)
    
    def _validate_jwt_structure(self, jwt_token: str) -> Optional[Dict]:
        """Validate and parse JWT structure."""
        try:
            parts = jwt_token.split(".")
            if len(parts) != 3:
                logger.warning("Invalid JWT structure: not 3 parts")
                return None
            
            # Decode payload (middle part)
            import base64
            padding = 4 - len(parts[1]) % 4
            payload = parts[1] + "=" * padding
            decoded_bytes = base64.urlsafe_b64decode(payload)
            return json.loads(decoded_bytes)
        except Exception as e:
            logger.warning(f"JWT parsing failed: {e}")
            return None
    
    def _validate_signature(self, token: str, decoded: Dict) -> bool:
        """
        Validate JWT signature.
        
        In production, fetch JWKS from Core and validate against RS256.
        For demo, validate against shared secret.
        """
        try:
            parts = token.split(".")
            if len(parts) != 3:
                return False
            
            # For canonical testing: validate HS256 signature
            header_payload = f"{parts[0]}.{parts[1]}"
            expected_sig = hmac.new(
                b"sovereign-stack-secret",
                header_payload.encode(),
                hashlib.sha256
            ).digest()
            
            import base64
            provided_sig = base64.urlsafe_b64decode(
                parts[2] + "=" * (4 - len(parts[2]) % 4)
            )
            
            return hmac.compare_digest(expected_sig, provided_sig)
        except Exception as e:
            logger.warning(f"Signature validation failed: {e}")
            return False
    
    def _check_expiration(self, decoded: Dict) -> bool:
        """Check JWT expiration time."""
        try:
            exp = decoded.get("exp")
            if not exp:
                logger.warning("Missing exp claim")
                return False
            
            current_time = int(time.time())
            if current_time > exp:
                logger.warning(f"Token expired: {current_time} > {exp}")
                return False
            
            return True
        except Exception as e:
            logger.warning(f"Expiration check failed: {e}")
            return False
    
    def _check_replay_protection(self, subject: str, nonce: str) -> bool:
        """Detect and prevent replay attacks using nonce tracking."""
        try:
            if not nonce or not subject:
                logger.warning("Missing nonce or subject for replay check")
                return False
            
            nonce_key = f"{subject}:{nonce}"
            current_time = time.time()
            
            if nonce_key in self._nonce_cache:
                logger.warning(f"Replay attack detected: {nonce_key}")
                return False
            
            # Store nonce with timestamp
            self._nonce_cache[nonce_key] = current_time
            
            # Clean old nonces (older than 1 hour)
            cutoff = current_time - 3600
            self._nonce_cache = {
                k: v for k, v in self._nonce_cache.items() 
                if v > cutoff
            }
            
            logger.debug(f"Nonce validated: {nonce_key}")
            return True
        except Exception as e:
            logger.error(f"Replay protection check failed: {e}")
            return False
    
    def _check_rate_limit(self, client_id: str) -> bool:
        """Check rate limiting for client."""
        try:
            current_time = time.time()
            window_start = current_time - self.rate_limit_window_seconds
            
            if client_id not in self._rate_limit_counters:
                self._rate_limit_counters[client_id] = []
            
            # Remove old timestamps outside window
            self._rate_limit_counters[client_id] = [
                ts for ts in self._rate_limit_counters[client_id]
                if ts > window_start
            ]
            
            # Check if limit exceeded
            request_count = len(self._rate_limit_counters[client_id])
            if request_count >= self.rate_limit_requests:
                logger.warning(
                    f"Rate limit exceeded for {client_id}: "
                    f"{request_count}/{self.rate_limit_requests}"
                )
                return False
            
            # Add current request
            self._rate_limit_counters[client_id].append(current_time)
            return True
        except Exception as e:
            logger.error(f"Rate limit check failed: {e}")
            return False
    
    def acquire_atomicity_lock(self, resource_id: str, duration_seconds: int = 30) -> str:
        """
        Acquire an atomicity lock for exclusive resource access.
        
        Args:
            resource_id: The resource to lock
            duration_seconds: Lock TTL
            
        Returns:
            Lock token (UUID) if successful
            
        Raises:
            BridgeEnforcementError if lock cannot be acquired
        """
        try:
            if resource_id in self._atomicity_locks:
                lock = self._atomicity_locks[resource_id]
                if time.time() < lock["expires_at"]:
                    raise BridgeEnforcementError(
                        RequestValidationStatus.SYSTEM_OFFLINE,
                        f"Cannot acquire lock on {resource_id}: "
                        f"held by {lock['holder_id']}"
                    )
            
            lock_token = str(uuid.uuid4())
            self._atomicity_locks[resource_id] = {
                "holder_id": lock_token,
                "acquired_at": time.time(),
                "expires_at": time.time() + duration_seconds
            }
            
            logger.info(f"Lock acquired | resource={resource_id} | token={lock_token}")
            return lock_token
        except BridgeEnforcementError:
            raise
        except Exception as e:
            raise BridgeEnforcementError(
                RequestValidationStatus.SYSTEM_OFFLINE,
                f"Lock acquisition failed: {str(e)}"
            )
    
    def release_atomicity_lock(self, resource_id: str, lock_token: str) -> bool:
        """
        Release an atomicity lock.
        
        Args:
            resource_id: The resource to unlock
            lock_token: The lock token that acquired it
            
        Returns:
            True if released successfully
        """
        try:
            if resource_id not in self._atomicity_locks:
                logger.warning(f"No lock found for {resource_id}")
                return False
            
            lock = self._atomicity_locks[resource_id]
            if lock["holder_id"] != lock_token:
                logger.warning(
                    f"Invalid lock token for {resource_id}: "
                    f"expected {lock['holder_id']}, got {lock_token}"
                )
                return False
            
            del self._atomicity_locks[resource_id]
            logger.info(f"Lock released | resource={resource_id}")
            return True
        except Exception as e:
            logger.error(f"Lock release failed: {e}")
            return False
    
    def get_enforcement_metrics(self) -> Dict[str, Any]:
        """Return current enforcement metrics for monitoring."""
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "active_nonces": len(self._nonce_cache),
            "rate_limit_clients": len(self._rate_limit_counters),
            "active_locks": len(self._atomicity_locks),
            "configuration": {
                "issuer": self.issuer,
                "audience": self.audience,
                "rate_limit": f"{self.rate_limit_requests}/{self.rate_limit_window_seconds}s"
            }
        }


def create_test_jwt(subject: str, 
                   client_id: str = "test-client",
                   nonce: Optional[str] = None,
                   exp_offset_seconds: int = 3600) -> str:
    """
    Create a test JWT for validation testing.
    
    Args:
        subject: JWT subject (user/service identifier)
        client_id: Client identifier
        nonce: Replay protection nonce
        exp_offset_seconds: Expiration offset from now
        
    Returns:
        Signed JWT token
    """
    import base64
    
    if not nonce:
        nonce = str(uuid.uuid4())
    
    header = {
        "alg": "HS256",
        "typ": "JWT"
    }
    
    now = int(time.time())
    payload = {
        "iss": "https://insight-core.bhiv.net",
        "aud": "https://sovereign-stack.bhiv.net",
        "sub": subject,
        "client_id": client_id,
        "nonce": nonce,
        "iat": now,
        "exp": now + exp_offset_seconds
    }
    
    def b64_encode(data):
        return base64.urlsafe_b64encode(
            json.dumps(data).encode()
        ).decode().rstrip("=")
    
    header_payload = f"{b64_encode(header)}.{b64_encode(payload)}"
    signature = hmac.new(
        b"sovereign-stack-secret",
        header_payload.encode(),
        hashlib.sha256
    ).digest()
    sig_encoded = base64.urlsafe_b64encode(signature).decode().rstrip("=")
    
    return f"{header_payload}.{sig_encoded}"
