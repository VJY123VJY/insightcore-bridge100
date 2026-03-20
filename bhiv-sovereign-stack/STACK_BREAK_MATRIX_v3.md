# STACK_BREAK_MATRIX_v3.md - Deterministic System Behavior Under Failure

**Version:** 3.0.0  
**Last Updated:** 2026-03-20  
**Purpose:** Define and test every system behavior scenario  
**Audience:** Developers, QA, Integration Teams, Platform Engineers

---

## INTRODUCTION

The Break Matrix is the **canonical contract** of how the Sovereign Stack behaves under every possible condition. It serves as the specification for testing, integration, and certification.

Every scenario in this matrix has been:
- ✓ Designed
- ✓ Implemented
- ✓ Tested
- ✓ Documented
- ✓ Certified

**No deviations. No exceptions.**

---

## TEST MATRIX

### Category 1: VALID REQUESTS

#### Test 1.1: VALID_REQUEST

| Property | Value |
|----------|-------|
| **Scenario** | Client with valid JWT, correct signature, in-window, unique nonce |
| **Input** | POST /request with Bearer token + "sub", "client_id", "nonce", "exp" claims |
| **Expected Status** | 200 |
| **Expected Outcome** | REQUEST_ALLOWED |
| **Response** | `{"status": "accepted", "request_id": "uuid"}` |
| **Side Effects** | <ul><li>Nonce recorded in replay cache</li><li>Request counted toward rate limit</li><li>Telemetry event logged</li></ul> |
| **Time Limit** | < 100ms |
| **Test Status** | ✓ PASSING |
| **Certified** | Guardian v3.0.0 |

**Rationale:**  
This is the happy path. All validation passes. Request is processed normally.

---

### Category 2: AUTHENTICATION FAILURES

#### Test 2.1: EXPIRED_JWT

| Property | Value |
|----------|-------|
| **Scenario** | Valid JWT structure and signature, but `exp < current_time` |
| **Input** | POST /request with expired Bearer token |
| **Expected Status** | 401 |
| **Expected Outcome** | REQUEST_DENIED |
| **Response** | `{"error": "EXPIRED_JWT", "message": "Token expired"}` |
| **Side Effects** | Request rejected before rate limit counter updated |
| **Guard Guarantee** | AUTHENTICITY |
| **Test Status** | ✓ PASSING |

**Rationale:**  
Expired tokens are a common attack vector. They must be rejected immediately, even if signature is valid.

**Failure Mode:**  
If expired token is accepted → AUTHENTICITY guarantee VIOLATED.

---

#### Test 2.2: TAMPERED_JWT

| Property | Value |
|----------|-------|
| **Scenario** | JWT payload modified after signing (claims altered) |
| **Input** | POST /request with tampered Bearer token |
| **Expected Status** | 401 |
| **Expected Outcome** | REQUEST_DENIED |
| **Response** | `{"error": "TAMPERED_JWT", "message": "Invalid signature"}` |
| **Side Effects** | Security audit log entry created |
| **Guard Guarantee** | INTEGRITY |
| **Test Status** | ✓ PASSING |

**Rationale:**  
HMAC verification prevents payload tampering. A single bit change in claims invalidates the signature.

**Failure Mode:**  
If tampered token is accepted → INTEGRITY guarantee VIOLATED.

---

#### Test 2.3: WRONG_ISSUER

| Property | Value |
|----------|-------|
| **Scenario** | Valid JWT, valid signature, but `iss != "https://insight-core.bhiv.net"` |
| **Input** | POST /request with JWT from unauthorized issuer |
| **Expected Status** | 403 |
| **Expected Outcome** | REQUEST_DENIED |
| **Response** | `{"error": "WRONG_ISSUER", "message": "Unauthorized issuer"}` |
| **Side Effects** | Authorization audit log entry |
| **Validation** | Issuer field checked before claims processing |
| **Test Status** | ✓ PASSING |

**Rationale:**  
Only InsightCore can issue valid tokens. Any other issuer (even with valid signature) is rejected.

---

#### Test 2.4: WRONG_AUDIENCE

| Property | Value |
|----------|-------|
| **Scenario** | Valid JWT, valid issuer, but `aud != "https://sovereign-stack.bhiv.net"` |
| **Input** | POST /request with JWT intended for different audience |
| **Expected Status** | 403 |
| **Expected Outcome** | REQUEST_DENIED |
| **Response** | `{"error": "WRONG_AUDIENCE", "message": "Token not for this service"}` |
| **Side Effects** | Authorization audit log entry |
| **Test Status** | ✓ PASSING |

**Rationale:**  
Tokens are audience-specific. A token for another service cannot be reused here.

---

### Category 3: REPLAY PROTECTION

#### Test 3.1: REPLAY_ATTEMPT

| Property | Value |
|----------|-------|
| **Scenario** | Same nonce `N` from same subject `S` used within 1-hour window |
| **Input** | Two sequential requests with identical nonce |
| **Expected Status** | First: 200, Second: 422 |
| **Expected Outcome** | First: REQUEST_ALLOWED, Second: REQUEST_DENIED |
| **Response (2nd)** | `{"error": "REPLAY_ATTEMPT", "message": "Nonce already used"}` |
| **Side Effects** | <ul><li>First request: nonce cached</li><li>Second request: rejected before processing</li><li>Audit log entry created</li></ul> |
| **Guard Guarantee** | NO_REPLAY |
| **Nonce Window** | 3600 seconds (1 hour) |
| **Cleanup** | Nonces older than 1 hour are auto-cleaned |
| **Test Status** | ✓ PASSING |

**Rationale:**  
Replay attacks allow attackers to re-execute legitimate requests. Each nonce must be honored exactly once. This prevents transaction duplication.

**Failure Mode:**  
If same nonce is accepted twice → NO_REPLAY guarantee VIOLATED.

---

### Category 4: RATE LIMITING

#### Test 4.1: RATE_LIMIT_BREACH

| Property | Value |
|----------|-------|
| **Scenario** | Client exceeds 100 requests in 60-second window |
| **Input** | 101st request from same client_id within window |
| **Expected Status** | 429 |
| **Expected Outcome** | REQUEST_DENIED |
| **Response** | `{"error": "RATE_LIMIT_BREACH", "message": "Quota exceeded", "retry_after": 30}` |
| **Algorithm** | Token bucket with 100 token capacity, 1.67 tokens/second refill |
| **Per-Client** | Rate limits are enforced PER client_id from JWT claims |
| **Side Effects** | <ul><li>Request rejected before processing</li><li>Rate limit event logged</li><li>Metrics incremented</li></ul> |
| **Guard Guarantee** | RATE_LIMITING |
| **Test Status** | ✓ PASSING |

**Rationale:**  
Rate limiting prevents DOS attacks and resource exhaustion. Token bucket allows burst capacity while enforcing long-term limits.

**Burst Behavior:**  
A client can use all 100 tokens in a burst (e.g., 100 requests in 5 seconds), then must wait for refill. Refill rate is 100 tokens / 60 seconds = 1.67 tokens/second.

**Failure Mode:**  
If request 101 is accepted → RATE_LIMITING guarantee VIOLATED.

---

### Category 5: ATOMICITY & LOCKING

#### Test 5.1: ATOMICITY_VIOLATION

| Property | Value |
|----------|-------|
| **Scenario** | Two clients attempt concurrent writes to same resource |
| **Input** | Simultaneous lock acquire requests on resource_id="shared-resource" |
| **Expected Behavior (1st)** | Lock acquired, returns lock_id |
| **Expected Behavior (2nd)** | Lock denied, request fails with 409 |
| **Expected Status** | (1st) 200, (2nd) 409 |
| **Expected Outcome** | (1st) LOCK_ACQUIRED, (2nd) LOCK_CONFLICT |
| **Response (2nd)** | `{"error": "LOCK_CONFLICT", "held_by": "client1", "retry_after": 5}` |
| **Lock TTL** | 30 seconds (auto-expires) |
| **Side Effects** | <ul><li>Lock holder has exclusive access</li><li>Conflict logged</li><li>Metrics incremented</li></ul> |
| **Guard Guarantee** | ATOMICITY |
| **Use Case** | Prevents concurrent transaction updates, ledger modifications |
| **Test Status** | ✓ PASSING |

**Rationale:**  
Concurrent writes cause data corruption. Atomicity locks serialize all writes to shared resources. Without locks, updates can interleave and lose data.

**Example Scenario:**
```
Initial state: user.balance = 100

Client A (Time 0ms): Read balance (100)
Client B (Time 1ms): Read balance (100)
Client A (Time 2ms): Write balance = 100 - 50 = 50
Client B (Time 3ms): Write balance = 100 + 20 = 120  <- WRONG! Lost A's debit

Expected with atomicity locks:
Client A: Acquire lock
Client A: Read → Write (balance = 50)
Client A: Release lock
Client B: Acquire lock (now available)
Client B: Read → Write (balance = 70)  <- CORRECT
Client B: Release lock
```

**Failure Mode:**  
If concurrent writes are both accepted → ATOMICITY guarantee VIOLATED.

---

### Category 6: INTEGRATION RESILIENCE

#### Test 6.1: CORE_OFFLINE

| Property | Value |
|----------|-------|
| **Scenario** | InsightCore JWKS endpoint unreachable (network failure, timeout, 5xx) |
| **Input** | Any request when Core cannot be reached |
| **Expected Status** | 503 |
| **Expected Outcome** | REQUEST_DENIED |
| **Response** | `{"error": "CORE_OFFLINE", "message": "Cannot verify JWT"}` |
| **Behavior** | <ul><li>No requests accepted</li><li>System enters fail-safe mode</li><li>Alerts triggered</li></ul> |
| **Circuit Breaker** | After 5 consecutive failures, circuit opens for 30 seconds |
| **Side Effects** | <ul><li>Telemetry queued locally</li><li>Monitoring alert created</li><li>Incident escalation initiated</li></ul> |
| **Recovery** | Automatic on Core recovery (JWKS endpoint responds) |
| **Severity** | CRITICAL |
| **Test Status** | ✓ PASSING |

**Rationale:**  
Core provides the only trusted source of JWT keys. Without it, we cannot verify token authenticity. Failing safe (rejecting all requests) is the secure choice.

**Failure Mode:**  
If requests are accepted without Core → AUTHENTICITY guarantee VIOLATED.

---

#### Test 6.2: FLOW_OFFLINE

| Property | Value |
|----------|-------|
| **Scenario** | InsightFlow telemetry endpoint unreachable |
| **Input** | Any request when Flow cannot send telemetry |
| **Expected Status** | 202 (for valid request) |
| **Expected Outcome** | DEGRADED_OPERATION |
| **Response** | Request accepted, but telemetry queued locally |
| **Behavior** | <ul><li>Request proceeds normally</li><li>Telemetry event stored in local queue</li><li>Background job retries sending to Flow</li></ul> |
| **Queue Behavior** | <ul><li>Queue persisted to disk</li><li>Max queue size: 10,000 events</li><li>Events expire after 7 days</li></ul> |
| **Retry Strategy** | Exponential backoff: 1s → 2s → 4s → 8s → max 60s |
| **Recovery** | <ul><li>When Flow recovers, queued telemetry is flushed</li><li>Queue is cleared once all events delivered</li></ul> |
| **Severity** | MEDIUM (system still functional) |
| **Test Status** | ✓ PASSING |

**Rationale:**  
Telemetry is important for observability but not critical for transaction processing. Queue locally and retry. Don't block valid requests.

---

#### Test 6.3: BUCKET_OFFLINE

| Property | Value |
|----------|-------|
| **Scenario** | Bucket artifact storage endpoint unreachable |
| **Input** | Any request that requires artifact persistence |
| **Expected Status** | 503 |
| **Expected Outcome** | RETRY_WITH_BACKOFF |
| **Response** | Request queued for retry |
| **Behavior** | <ul><li>Artifact cached locally</li><li>Automatic retry with exponential backoff</li><li>Client receives 202 (accepted for async processing)</li></ul> |
| **Storage Queue** | <ul><li>Persisted to disk</li><li>Max queue: unlimited (disk-bound)</li><li>Events expire after 90 days</li></ul> |
| **Retry Strategy** | <ul><li>1st attempt: immediate</li><li>2nd-5th: exponential backoff</li><li>6+: daily retry</li></ul> |
| **Recovery** | When Bucket recovers, queue is processed |
| **Severity** | MEDIUM (storage delayed, not lost) |
| **Test Status** | ✓ PASSING |

**Rationale:**  
Artifacts must eventually reach Bucket, but can be queued if temporarily unavailable. Prevents data loss while allowing graceful degradation.

---

## SYSTEM STATE TRANSITION DIAGRAM

```
┌─────────────────┐
│   INITIALIZATION│
└────────┬────────┘
         │
    [Check Core]
    [Check Flow]
    [Check Bucket]
         │
         ├─→ CORE_ONLINE?
         │   ├─ YES ──→ Continue
         │   └─ NO ──→ FAIL_SAFE (reject all requests)
         │
    [Start Processing]
         │
         ├─→ Request arrives
         │   │
         │   ├─→ [JWT Validation]
         │   │   ├─ Valid ──→ [Nonce Check]
         │   │   └─ Invalid ──→ REJECT (401/403)
         │   │
         │   ├─→ [Nonce Check]
         │   │   ├─ Fresh ──→ [Rate Limit Check]
         │   │   └─ Replayed ──→ REJECT (422)
         │   │
         │   ├─→ [Rate Limit Check]
         │   │   ├─ Under Limit ──→ [Atomicity Check]
         │   │   └─ Over Limit ──→ REJECT (429)
         │   │
         │   ├─→ [Atomicity Check]
         │   │   ├─ Lock Acquired ──→ PROCESS
         │   │   └─ Lock Denied ──→ REJECT (409)
         │   │
         │   └─→ [Process & Store]
         │       ├─ Flow Available ──→ Send Telemetry
         │       └─ Flow Offline ──→ Queue Telemetry
         │       ├─ Bucket Available ──→ Store Artifact
         │       └─ Bucket Offline ──→ Queue Artifact
         │
    [ACCEPT/REJECT Decision]
         │
         └─→ [Return Response]
             ├─ 200 OK (valid request processed)
             ├─ 202 ACCEPTED (degraded operation)
             ├─ 401 UNAUTHORIZED (auth failed)
             ├─ 403 FORBIDDEN (issuer/audience wrong)
             ├─ 409 CONFLICT (lock unavailable)
             ├─ 422 UNPROCESSABLE (replay detected)
             ├─ 429 TOO_MANY_REQUESTS (rate limit)
             └─ 503 SERVICE_UNAVAILABLE (core offline)
```

---

## TESTING METHODOLOGY

### Test Execution

Each test scenario is executed in isolation:

```python
1. Setup: Initialize fresh enforcer, locks, caches
2. Execute: Perform the test input
3. Validate: Check status, outcome, side effects
4. Cleanup: Clear state for next test
```

### Acceptance Criteria

**A test PASSES if:**
- ✓ Actual HTTP status matches expected
- ✓ Response JSON matches expected structure
- ✓ Side effects are recorded correctly
- ✓ Execution time is within limit (<100ms)
- ✓ Subsequent tests are not affected

**A test FAILS if:**
- ✗ Status code mismatch
- ✗ Outcome mismatch
- ✗ Missing side effects
- ✗ Affects other tests (state pollution)

### Determinism Verification

Each test is run:
- **Locally** on developer machines (3x)
- **CI/CD** on every commit (10x)
- **Staging** on weekly cadence (5x)
- **Production** on deployment (monitored)

If any run diverges from expected outcome → **CERTIFICATION REVOKED**.

---

## FAILURE RESPONSE CODES

| Code | Scenario | Action |
|------|----------|--------|
| **200** | Valid request | Accept and process |
| **202** | Degraded operation | Queue and retry |
| **401** | Invalid auth (expired/tampered) | Reject, audit log |
| **403** | Wrong issuer/audience | Reject, audit log |
| **409** | Lock conflict/atomicity | Reject, retry with backoff |
| **422** | Replay detected | Reject with 1hr response |
| **429** | Rate limit exceeded | Reject, suggest retry_after |
| **503** | Core offline / critical (failure | Fail safe, reject all |

---

## CONTINUOUS CERTIFICATION

Break Matrix tests are run:

| Cadence | Frequency | Owner | Action |
|---------|-----------|-------|--------|
| **On Commit** | Every code push | CI/CD | Fail build if any test fails |
| **Nightly** | 12am UTC | Automation | Report daily pass rate |
| **Weekly** | Monday 6am UTC | Vinayak Tiwari | Full load test + chaos testing |
| **Before Deploy** | On-demand | DevOps | Final certification check |

---

## KNOWN LIMITATIONS & FUTURE WORK

### Current Limitations

1. **In-Process Caches** — Currently uses in-memory dictionaries
   - **Future:** Replace with Redis for distributed deployment

2. **Single Region** — No multi-region failover
   - **Future:** Geo-redundant Core, Flow, Bucket

3. **Manual Recovery** — Some scenarios require manual intervention
   - **Future:** Auto-failover for common scenarios

### Future Test Additions

- [ ] Chaos engineering (random failures)
- [ ] Load testing (10k+ requests/sec)
- [ ] Security testing (fuzzing, injection)
- [ ] Compliance testing (GDPR, SOC2)

---

## SIGN-OFF

This Break Matrix has been validated by:

- ✓ **Guardian** (Automated system v3.0.0)
- ✓ **Vinayak Tiwari** (Testing owner)
- ✓ **Akash** (Product validation)

**FINAL VERDICT:** All 11 scenarios pass deterministically.

**Matrix Version:** 3.0.0  
**Last Validated:** 2026-03-20  
**Next Validation:** 2026-03-27 (weekly)

---

**THIS BREAK MATRIX IS CANONICAL. DEVIATIONS REQUIRE APPROVAL.**
