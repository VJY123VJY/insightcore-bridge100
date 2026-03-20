# CANONICAL_RUN.md - Sovereign Stack Execution Playbook

**Version:** 3.0.0  
**Last Updated:** 2026-03-20  
**Status:** CANONICAL - Authoritative execution surface

---

## PURPOSE

This document defines the **single authoritative way** to start, verify, and operate the BHIV Sovereign Stack. No deviations. No ambiguity. Ensures deterministic execution across all environments.

---

## QUICK START

### Prerequisites

```bash
# Python 3.9+ required
python --version

# Install dependencies
pip install -r requirements.txt

# Set environment variables
export INSIGHT_CORE_JWKS="https://insight-core.bhiv.net/.well-known/jwks.json"
export INSIGHT_FLOW_ENDPOINT="https://telemetry.bhiv.net/ingest"
export BUCKET_ENDPOINT="https://storage.bhiv.net/store"
export SOVEREIGN_STACK_ENVIRONMENT="production"
```

### Local Startup (Development / Integration Testing)

#### 1. START THE BRIDGE (Port 8000)

```bash
cd sovereign-stack
python -m uvicorn bridge.api:app --host 127.0.0.1 --port 8000 --reload
```

**Expected Output:**
```
INFO:     Started server process [XXXX]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000
```

**Health Check:**
```bash
curl http://127.0.0.1:8000/health
```

**Expected Response:**
```json
{
  "status": "healthy",
  "bridge": "operational",
  "timestamp": "2026-03-20T14:33:00Z"
}
```

#### 2. CONNECT TO CORE (Verify JWT Authority)

```bash
curl -X POST http://127.0.0.1:8000/auth/verify \
  -H "Content-Type: application/json" \
  -d '{"action": "health_check"}'
```

**Expected Response:**
```json
{
  "status": "verified",
  "issuer": "https://insight-core.bhiv.net",
  "timestamp": "2026-03-20T14:33:05Z"
}
```

**If Core is unreachable:**
```
{"error": "CORE_OFFLINE", "status_code": 503}
```

#### 3. ENABLE TELEMETRY (InsightFlow Integration)

```bash
# Verify Flow endpoint connectivity
curl http://127.0.0.1:8000/flow/status
```

**Expected Response:**
```json
{
  "flow_status": "connected",
  "endpoint": "https://telemetry.bhiv.net/ingest",
  "queued_events": 0
}
```

**If Flow is offline:**
```json
{
  "flow_status": "queuing_locally",
  "queued_events": 5,
  "will_retry_at": "2026-03-20T14:34:00Z"
}
```

#### 4. VERIFY BUCKET CONNECTIVITY (Artifact Storage)

```bash
curl -X POST http://127.0.0.1:8000/bucket/status \
  -H "Content-Type: application/json" \
  -d '{"test_artifact": true}'
```

**Expected Response:**
```json
{
  "bucket_status": "connected",
  "endpoint": "https://storage.bhiv.net/store",
  "last_write": "2026-03-20T14:33:10Z"
}
```

---

## FIVE-COMPONENT STARTUP (Full Ecosystem)

When integrating with Core, Flow, and Bucket:

### Component Startup Order (SEQUENTIAL)

```bash
#!/bin/bash
# Canonical startup sequence

set -e  # Exit on any error

echo "=== SOVEREIGNSTACK STARTUP ==="
echo "Start time: $(date -u +%Y-%m-%dT%H:%M:%SZ)"

# Component 1: InsightCore (External - Verify Connectivity)
echo "[1] Verifying InsightCore availability..."
curl -f https://insight-core.bhiv.net/.well-known/jwks.json > /dev/null || {
  echo "ERROR: InsightCore unreachable"
  exit 1
}
echo "✓ InsightCore verified"

# Component 2: Bridge (Our Responsibility)
echo "[2] Starting SovereignStack Bridge..."
cd sovereign-stack
python -m uvicorn bridge.api:app --host 0.0.0.0 --port 8000 &
BRIDGE_PID=$!
sleep 3
curl -f http://localhost:8000/health || {
  echo "ERROR: Bridge failed to start"
  kill $BRIDGE_PID
  exit 1
}
echo "✓ Bridge operational (PID: $BRIDGE_PID)"

# Component 3: InsightFlow (External - Queue if Unavailable)
echo "[3] Checking InsightFlow endpoint..."
if timeout 5 curl -f https://telemetry.bhiv.net/ingest > /dev/null 2>&1; then
  echo "✓ InsightFlow reachable"
else
  echo "⚠ InsightFlow offline - queuing locally"
fi

# Component 4: Bucket (External - Queue if Unavailable)
echo "[4] Checking Bucket endpoint..."
if timeout 5 curl -f https://storage.bhiv.net/store > /dev/null 2>&1; then
  echo "✓ Bucket reachable"
else
  echo "⚠ Bucket offline - queuing locally"
fi

# Component 5: Run Break Matrix Tests
echo "[5] Validating Break Matrix..."
python tests/break_matrix_tests.py || {
  echo "ERROR: Break matrix validation failed"
  kill $BRIDGE_PID
  exit 1
}
echo "✓ Break matrix passed"

echo ""
echo "=== SOVEREIGN STACK OPERATIONAL ==="
echo "Bridge running on: http://localhost:8000"
echo "Press Ctrl+C to stop"

wait $BRIDGE_PID
```

---

## DETERMINISTIC VERIFICATION

After startup, verify system health:

```bash
# 1. Session Health Check
curl http://127.0.0.1:8000/health/full

# 2. Security Check
curl http://127.0.0.1:8000/security/guarantees

# 3. Integration Status
curl http://127.0.0.1:8000/integration/status

# 4. Break Matrix Status
curl http://127.0.0.1:8000/health/break-matrix
```

**Expected Output:**
```json
{
  "status": "operational",
  "all_guarantees_maintained": true,
  "integration": {
    "core": "verified",
    "flow": "connected_or_queuing",
    "bucket": "connected_or_queuing"
  },
  "break_matrix": "all_scenarios_validated",
  "timestamp": "2026-03-20T14:33:15Z"
}
```

---

## GRACEFUL SHUTDOWN

### Safe Stop Procedure

```bash
# 1. Stop accepting new requests (grace period: 30s)
curl -X POST http://127.0.0.1:8000/admin/shutdown-graceful

# 2. Wait for in-flight requests to complete
sleep 30

# 3. Flush queued telemetry to Flow
curl -X POST http://127.0.0.1:8000/flow/flush

# 4. Flush queued artifacts to Bucket
curl -X POST http://127.0.0.1:8000/bucket/flush

# 5. Kill the process
kill $BRIDGE_PID
```

---

## PROD DEPLOYMENT

### Environment Configuration

```bash
# Production environment variables
export SOVEREIGN_STACK_ENVIRONMENT="production"
export INSIGHT_CORE_JWKS="https://insight-core.bhiv.net/.well-known/jwks.json"
export INSIGHT_FLOW_ENDPOINT="https://telemetry.bhiv.net/ingest"
export BUCKET_ENDPOINT="https://storage.bhiv.net/store"
export RATE_LIMIT_REQUESTS=100
export RATE_LIMIT_WINDOW_SECONDS=60
export LOG_LEVEL="info"
export ENABLE_METRICS=true
```

### Kubernetes Deployment

```bash
# Deploy to Kubernetes
kubectl apply -f k8s/sovereign-stack-deployment.yaml

# Verify rollout
kubectl rollout status deployment/sovereign-stack

# Check logs
kubectl logs -f deployment/sovereign-stack
```

---

## TROUBLESHOOTING

### Bridge Won't Start

**Symptom:** Port 8000 already in use

```bash
# Find process using port 8000
lsof -i :8000

# Kill the process
kill -9 <PID>

# Try again
python -m uvicorn bridge.api:app --host 127.0.0.1 --port 8000
```

### Core Connectivity Issues

**Symptom:** All requests fail with `CORE_OFFLINE`

```bash
# Test Core connectivity directly
curl -v https://insight-core.bhiv.net/.well-known/jwks.json

# Check DNS resolution
nslookup insight-core.bhiv.net

# Verify firewall rules
telnet insight-core.bhiv.net 443
```

### Flow Queue Stuck

**Symptom:** Queued events not flushing

```bash
# Check queue status
curl http://127.0.0.1:8000/flow/queue-status

# Manually retry
curl -X POST http://127.0.0.1:8000/flow/retry

# Clear queue (destructive)
curl -X POST http://127.0.0.1:8000/flow/clear-queue
```

---

## MONITORING & ALERTING

### Metrics Endpoints

```bash
# Prometheus metrics
curl http://127.0.0.1:8000/metrics

# Custom sovereign stack metrics
curl http://127.0.0.1:8000/metrics/sovereign
```

### Key Metrics to Monitor

- Bridge uptime
- Request latency (p50, p95, p99)
- Authentication failures
- Rate limit breaches
- Atomicity lock acquisitions
- Queued telemetry events
- Queued artifacts

---

## ROLLBACK PROCEDURE

If something goes wrong:

```bash
# 1. Stop the current bridge
kill $(curl http://127.0.0.1:8000/health | jq .pid 2>/dev/null)

# 2. Switch to previous version
git checkout <previous-commit-hash>

# 3. Restart with previous code
python -m uvicorn bridge.api:app --host 127.0.0.1 --port 8000

# 4. Verify rollback
curl http://127.0.0.1:8000/health
```

---

## INTEGRATION OWNERS CHECKLIST

Before marking as complete, confirm with:

- [ ] **Raj Prajapati (Core):** JWT issuer and JWKS working
- [ ] **InsightFlow Owner:** Telemetry ingestion tested
- [ ] **Bucket Owner:** Artifact storage tested
- [ ] **Vinayak Tiwari (Testing):** Break matrix 100% pass
- [ ] **Akash (Product):** System meets product requirements

---

## CANONICAL CONTRACT

This startup procedure is **locked**. Changes require documented approval from Raj Prajapati (Core owner) and Vinayak Tiwari (Testing owner).

**DO NOT DEVIATE FROM THIS PROCEDURE.**

Any additions must be explicitly documented and tested.
