"""Testing and validation contracts for the sovereign stack."""

from typing import Dict, List, Any
from enum import Enum


class TestScenarioType(Enum):
    """Types of test scenarios in break matrix."""
    VALID_REQUEST = "VALID_REQUEST"
    AUTHENTICATION = "AUTHENTICATION"
    REPLAY_PROTECTION = "REPLAY_PROTECTION"
    RATE_LIMITING = "RATE_LIMITING"
    ATOMICITY = "ATOMICITY"
    INTEGRATION = "INTEGRATION"
    CHAOS = "CHAOS"


class TestCase:
    """Represents a single test case in the break matrix."""
    
    def __init__(self, 
                 name: str,
                 scenario_type: TestScenarioType,
                 description: str,
                 expected_status: int,
                 expected_outcome: str,
                 preconditions: List[str] = None,
                 postconditions: List[str] = None):
        self.name = name
        self.scenario_type = scenario_type
        self.description = description
        self.expected_status = expected_status
        self.expected_outcome = expected_outcome
        self.preconditions = preconditions or []
        self.postconditions = postconditions or []
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "type": self.scenario_type.value,
            "description": self.description,
            "expected_status": self.expected_status,
            "expected_outcome": self.expected_outcome,
            "preconditions": self.preconditions,
            "postconditions": self.postconditions
        }


# Define canonical test cases
CANONICAL_TEST_CASES = {
    "VALID_REQUEST": TestCase(
        name="VALID_REQUEST",
        scenario_type=TestScenarioType.VALID_REQUEST,
        description="Well-formed JWT, valid signature, in-window, unique nonce",
        expected_status=200,
        expected_outcome="REQUEST_ALLOWED",
        postconditions=["Request processed", "Telemetry logged", "Nonce recorded"]
    ),
    "EXPIRED_JWT": TestCase(
        name="EXPIRED_JWT",
        scenario_type=TestScenarioType.AUTHENTICATION,
        description="Valid signature and structure, but exp < current_time",
        expected_status=401,
        expected_outcome="REQUEST_DENIED",
        postconditions=["Request rejected", "Audit logged"]
    ),
    "TAMPERED_JWT": TestCase(
        name="TAMPERED_JWT",
        scenario_type=TestScenarioType.AUTHENTICATION,
        description="Payload modified after signing, signature invalid",
        expected_status=401,
        expected_outcome="REQUEST_DENIED",
        postconditions=["Request rejected", "Security alert logged"]
    ),
    "WRONG_ISSUER": TestCase(
        name="WRONG_ISSUER",
        scenario_type=TestScenarioType.AUTHENTICATION,
        description="Valid JWT but iss != 'https://insight-core.bhiv.net'",
        expected_status=403,
        expected_outcome="REQUEST_DENIED",
        postconditions=["Request rejected", "Unauthorized issuer logged"]
    ),
    "WRONG_AUDIENCE": TestCase(
        name="WRONG_AUDIENCE",
        scenario_type=TestScenarioType.AUTHENTICATION,
        description="Valid JWT but aud != 'https://sovereign-stack.bhiv.net'",
        expected_status=403,
        expected_outcome="REQUEST_DENIED",
        postconditions=["Request rejected", "Wrong audience logged"]
    ),
    "REPLAY_ATTEMPT": TestCase(
        name="REPLAY_ATTEMPT",
        scenario_type=TestScenarioType.REPLAY_PROTECTION,
        description="Same nonce used twice within 1-hour window",
        expected_status=422,
        expected_outcome="REQUEST_DENIED",
        postconditions=["Request rejected", "Replay attack logged"]
    ),
    "RATE_LIMIT_BREACH": TestCase(
        name="RATE_LIMIT_BREACH",
        scenario_type=TestScenarioType.RATE_LIMITING,
        description="Client exceeds 100 requests in 60-second window",
        expected_status=429,
        expected_outcome="REQUEST_DENIED",
        postconditions=["Request rejected", "Rate limit event logged"]
    ),
    "ATOMICITY_VIOLATION": TestCase(
        name="ATOMICITY_VIOLATION",
        scenario_type=TestScenarioType.ATOMICITY,
        description="Concurrent writes to same resource without lock coordination",
        expected_status=409,
        expected_outcome="LOCK_ACQUISITION_FAILS",
        postconditions=["Request rejected", "Atomicity violation logged"]
    ),
    "CORE_OFFLINE": TestCase(
        name="CORE_OFFLINE",
        scenario_type=TestScenarioType.INTEGRATION,
        description="InsightCore JWKS endpoint unreachable",
        expected_status=503,
        expected_outcome="REQUEST_DENIED",
        postconditions=["Circuit breaker activated", "Degradation logged"]
    ),
    "FLOW_OFFLINE": TestCase(
        name="FLOW_OFFLINE",
        scenario_type=TestScenarioType.INTEGRATION,
        description="InsightFlow telemetry endpoint unreachable",
        expected_status=202,
        expected_outcome="DEGRADED_OPERATION",
        postconditions=["Request accepted", "Telemetry queued locally"]
    ),
    "BUCKET_OFFLINE": TestCase(
        name="BUCKET_OFFLINE",
        scenario_type=TestScenarioType.INTEGRATION,
        description="Bucket artifact storage endpoint unreachable",
        expected_status=503,
        expected_outcome="RETRY_WITH_BACKOFF",
        postconditions=["Retry scheduled", "Backoff policy applied"]
    )
}


class TestValidationResult:
    """Result of a single test validation."""
    
    def __init__(self, 
                 test_case: TestCase,
                 passed: bool,
                 actual_status: int,
                 actual_outcome: str,
                 errors: List[str] = None,
                 duration_seconds: float = 0):
        self.test_case = test_case
        self.passed = passed
        self.actual_status = actual_status
        self.actual_outcome = actual_outcome
        self.errors = errors or []
        self.duration_seconds = duration_seconds
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "test_name": self.test_case.name,
            "passed": self.passed,
            "expected_status": self.test_case.expected_status,
            "actual_status": self.actual_status,
            "expected_outcome": self.test_case.expected_outcome,
            "actual_outcome": self.actual_outcome,
            "errors": self.errors,
            "duration_seconds": self.duration_seconds
        }


class BreakMatrixValidator:
    """Validates test results against break matrix contracts."""
    
    @staticmethod
    def validate_result(result: TestValidationResult) -> bool:
        """
        Validate a single test result.
        
        Returns:
            True if actual outcome matches expected
        """
        test_case = result.test_case
        
        status_match = result.actual_status == test_case.expected_status
        outcome_match = result.actual_outcome == test_case.expected_outcome
        
        return status_match and outcome_match
    
    @staticmethod
    def validate_all_results(results: List[TestValidationResult]) -> Dict[str, Any]:
        """
        Validate all test results.
        
        Returns:
            Summary of validation results
        """
        passed = sum(1 for r in results if BreakMatrixValidator.validate_result(r))
        total = len(results)
        
        return {
            "passed": passed,
            "total": total,
            "pass_percentage": (passed / total * 100) if total > 0 else 0,
            "results": [r.to_dict() for r in results]
        }
