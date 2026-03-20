"""
Guardian Implementation - Security Authority
=============================================

Guardian provides the security certification and validation layer
for all sovereign stack operations. It maintains the break matrix,
validates system guarantees, and certifies operational readiness.

Author: BHIV Sovereign Stack Team
Version: 3.0.0
"""

import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
from enum import Enum
import json

logger = logging.getLogger(__name__)


class GuaranteeType(Enum):
    """System guarantee types."""
    ATOMICITY = "ATOMICITY"
    AUTHENTICITY = "AUTHENTICITY"
    INTEGRITY = "INTEGRITY"
    CONFIDENTIALITY = "CONFIDENTIALITY"
    NO_REPLAY = "NO_REPLAY"
    RATE_LIMITING = "RATE_LIMITING"
    DETERMINISTIC = "DETERMINISTIC"


class GuardianStatus(Enum):
    """Guardian operational status."""
    CERTIFIED = "CERTIFIED"
    DEGRADED = "DEGRADED"
    CRITICAL = "CRITICAL"
    OFFLINE = "OFFLINE"


class Guardian:
    """
    Security Guardian - Certifies system guarantees and validates
    that all components maintain their security contracts.
    """
    
    def __init__(self):
        """Initialize Guardian with standard guarantees."""
        self.guarantees: Dict[GuaranteeType, bool] = {
            gtype: True for gtype in GuaranteeType
        }
        self.status = GuardianStatus.CERTIFIED
        self.last_check = None
        self.failure_log: List[Dict[str, Any]] = []
        self.certification_version = "3.0.0"
        
        logger.info("Guardian initialized | certified")
    
    def certify_guarantee(self, 
                         guarantee_type: GuaranteeType,
                         is_maintained: bool,
                         detail: str = "") -> bool:
        """
        Certify or revoke a system guarantee.
        
        Args:
            guarantee_type: Type of guarantee
            is_maintained: Whether guarantee is maintained
            detail: Details about the guarantee state
            
        Returns:
            True if all guarantees are maintained
        """
        previously_maintained = self.guarantees[guarantee_type]
        self.guarantees[guarantee_type] = is_maintained
        self.last_check = datetime.utcnow()
        
        if not is_maintained and previously_maintained:
            # Guarantee violation
            self.failure_log.append({
                "timestamp": self.last_check.isoformat(),
                "guarantee": guarantee_type.value,
                "detail": detail
            })
            logger.warning(
                f"Guarantee violation: {guarantee_type.value} | {detail}"
            )
        
        self._update_status()
        return all(self.guarantees.values())
    
    def _update_status(self):
        """Update overall guardian status based on guarantees."""
        all_maintained = all(self.guarantees.values())
        
        if all_maintained:
            self.status = GuardianStatus.CERTIFIED
        else:
            violated_count = sum(1 for v in self.guarantees.values() if not v)
            if violated_count >= 3:
                self.status = GuardianStatus.CRITICAL
            else:
                self.status = GuardianStatus.DEGRADED
        
        logger.info(
            f"Guardian status updated: {self.status.value} | "
            f"maintained={sum(1 for v in self.guarantees.values() if v)}"
            f"/{len(self.guarantees)}"
        )
    
    def validate_break_matrix(self, test_results: Dict[str, bool]) -> bool:
        """
        Validate that all break matrix test cases pass.
        
        Args:
            test_results: Dict mapping test name to pass/fail
            
        Returns:
            True if all critical tests pass
        """
        critical_tests = [
            "VALID_REQUEST",
            "EXPIRED_JWT",
            "TAMPERED_JWT",
            "WRONG_ISSUER",
            "WRONG_AUDIENCE",
            "REPLAY_ATTEMPT",
            "RATE_LIMIT_BREACH",
            "ATOMICITY_VIOLATION",
            "CORE_OFFLINE",
            "FLOW_OFFLINE",
            "BUCKET_OFFLINE"
        ]
        
        failures = [
            test for test in critical_tests
            if not test_results.get(test, False)
        ]
        
        if failures:
            logger.error(f"Break matrix failures: {failures}")
            self.certify_guarantee(
                GuaranteeType.DETERMINISTIC,
                False,
                f"Break matrix tests failed: {', '.join(failures)}"
            )
            return False
        
        logger.info("Break matrix validation passed")
        return True
    
    def get_certification(self) -> Dict[str, Any]:
        """
        Get the current security certification.
        
        Returns:
            Certification document
        """
        return {
            "version": self.certification_version,
            "status": self.status.value,
            "timestamp": self.last_check.isoformat() if self.last_check else None,
            "guarantees": {
                gtype.value: is_maintained
                for gtype, is_maintained in self.guarantees.items()
            },
            "failures": len(self.failure_log),
            "recent_failures": self.failure_log[-5:] if self.failure_log else []
        }
    
    def audit_trail(self) -> List[Dict[str, Any]]:
        """Return audit trail of guarantee changes."""
        return self.failure_log.copy()


class BreakMatrix:
    """
    Canonical Break Matrix - Documents system behavior under failure.
    
    Maps test scenarios to expected behaviors for deterministic validation.
    """
    
    MATRIX: Dict[str, Dict[str, Any]] = {
        "VALID_REQUEST": {
            "scenario": "Well-formed JWT, valid signature, in-window, unique nonce",
            "expected_outcome": "REQUEST_ALLOWED",
            "status_code": 200,
            "rationale": "Core responsibility: accept valid requests"
        },
        "EXPIRED_JWT": {
            "scenario": "Valid signature and structure, but exp < current_time",
            "expected_outcome": "REQUEST_DENIED",
            "status_code": 401,
            "rationale": "Token must not be accepted after expiration"
        },
        "TAMPERED_JWT": {
            "scenario": "Payload modified after signing, signature invalid",
            "expected_outcome": "REQUEST_DENIED",
            "status_code": 401,
            "rationale": "AUTHENTICITY guarantee: detect tampering"
        },
        "WRONG_ISSUER": {
            "scenario": "Valid JWT but iss != 'https://insight-core.bhiv.net'",
            "expected_outcome": "REQUEST_DENIED",
            "status_code": 403,
            "rationale": "AUTHENTICITY guarantee: only Core can issue tokens"
        },
        "WRONG_AUDIENCE": {
            "scenario": "Valid JWT but aud != 'https://sovereign-stack.bhiv.net'",
            "expected_outcome": "REQUEST_DENIED",
            "status_code": 403,
            "rationale": "AUTHENTICITY guarantee: token must be for this stack"
        },
        "REPLAY_ATTEMPT": {
            "scenario": "Same nonce used twice within 1-hour window",
            "expected_outcome": "REQUEST_DENIED",
            "status_code": 422,
            "rationale": "NO_REPLAY guarantee: each nonce accepted exactly once"
        },
        "RATE_LIMIT_BREACH": {
            "scenario": "Client exceeds 100 requests in 60-second window",
            "expected_outcome": "REQUEST_DENIED",
            "status_code": 429,
            "rationale": "RATE_LIMITING guarantee: enforce per-client limits"
        },
        "ATOMICITY_VIOLATION": {
            "scenario": "Concurrent writes to same resource without lock coordination",
            "expected_outcome": "LOCK_ACQUISITION_FAILS",
            "status_code": 409,
            "rationale": "ATOMICITY guarantee: serialized updates to shared resources"
        },
        "CORE_OFFLINE": {
            "scenario": "InsightCore JWKS endpoint unreachable",
            "expected_outcome": "REQUEST_DENIED",
            "status_code": 503,
            "rationale": "Cannot verify tokens without Core; fail safe"
        },
        "FLOW_OFFLINE": {
            "scenario": "InsightFlow telemetry endpoint unreachable",
            "expected_outcome": "DEGRADED_OPERATION",
            "status_code": 202,
            "rationale": "Queue telemetry locally; resume on recovery"
        },
        "BUCKET_OFFLINE": {
            "scenario": "Bucket artifact storage endpoint unreachable",
            "expected_outcome": "RETRY_WITH_BACKOFF",
            "status_code": 503,
            "rationale": "Circuit breaker: retry with exponential backoff"
        }
    }
    
    @classmethod
    def get_matrix_markdown(cls) -> str:
        """Get break matrix as Markdown documentation."""
        md = "# Sovereign Stack Break Matrix v3.0.0\n\n"
        md += "| Scenario | Expected Outcome | Status Code | Rationale |\n"
        md += "|----------|------------------|-------------|----------|\n"
        
        for test_name, details in cls.MATRIX.items():
            md += (
                f"| {details['scenario']} | "
                f"{details['expected_outcome']} | "
                f"{details['status_code']} | "
                f"{details['rationale']} |\n"
            )
        
        return md
    
    @classmethod
    def validate_test_result(cls, test_name: str, actual_outcome: str) -> bool:
        """
        Validate test result against expected matrix.
        
        Args:
            test_name: Name of test case
            actual_outcome: Actual outcome received
            
        Returns:
            True if outcome matches matrix expectation
        """
        if test_name not in cls.MATRIX:
            logger.error(f"Unknown test case: {test_name}")
            return False
        
        expected = cls.MATRIX[test_name]["expected_outcome"]
        is_valid = actual_outcome == expected
        
        if not is_valid:
            logger.warning(
                f"Matrix mismatch: {test_name} | "
                f"expected={expected} | actual={actual_outcome}"
            )
        
        return is_valid
