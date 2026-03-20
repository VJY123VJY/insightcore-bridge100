"""
Rate Limit Lock - Enforces per-client request rate limiting
===========================================================

Implements token bucket algorithm for distributed rate limiting.

Author: BHIV Sovereign Stack Team
Version: 3.0.0
"""

import logging
import time
from typing import Dict, Tuple, Any
from collections import defaultdict

logger = logging.getLogger(__name__)


class RateLimitBucket:
    """Token bucket for a single client."""
    
    def __init__(self, capacity: int, refill_rate: float):
        """
        Initialize a bucket.
        
        Args:
            capacity: Max number of tokens (requests)
            refill_rate: Tokens added per second
        """
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.tokens = capacity
        self.last_refill = time.time()
    
    def refill(self) -> None:
        """Refill tokens based on elapsed time."""
        now = time.time()
        elapsed = now - self.last_refill
        self.tokens = min(
            self.capacity,
            self.tokens + elapsed * self.refill_rate
        )
        self.last_refill = now
    
    def try_consume(self, amount: int = 1) -> bool:
        """
        Try to consume tokens.
        
        Args:
            amount: Tokens to consume
            
        Returns:
            True if enough tokens available
        """
        self.refill()
        if self.tokens >= amount:
            self.tokens -= amount
            return True
        return False


class RateLimitLock:
    """
    Rate Limit Lock - Enforces per-client request rate limits.
    
    Uses token bucket algorithm with configurable limits per client.
    """
    
    def __init__(self, requests_per_second: float = 1.67, window_seconds: int = 60):
        """
        Initialize rate limiter.
        
        Args:
            requests_per_second: Refill rate (100 per 60s = 1.67/s)
            window_seconds: Time window for limits
        """
        self.requests_per_second = requests_per_second
        self.window_seconds = window_seconds
        self.capacity = int(requests_per_second * window_seconds)
        
        self._buckets: Dict[str, RateLimitBucket] = {}
        
        logger.info(
            f"RateLimitLock initialized | "
            f"rate={requests_per_second}/s | "
            f"window={window_seconds}s | "
            f"capacity={self.capacity}"
        )
    
    def check_limit(self, client_id: str, tokens: int = 1) -> Tuple[bool, str]:
        """
        Check if client is within rate limit.
        
        Args:
            client_id: Client identifier
            tokens: Tokens to consume (default 1 for single request)
            
        Returns:
            Tuple of (allowed, message)
        """
        if client_id not in self._buckets:
            self._buckets[client_id] = RateLimitBucket(
                capacity=self.capacity,
                refill_rate=self.requests_per_second
            )
        
        bucket = self._buckets[client_id]
        allowed = bucket.try_consume(tokens)
        
        if allowed:
            logger.debug(
                f"Rate limit OK | client={client_id} | "
                f"remaining={bucket.tokens:.1f}"
            )
            return (True, f"Allowed ({bucket.tokens:.1f} remaining)")
        else:
            logger.warning(
                f"Rate limit exceeded | client={client_id} | "
                f"tokens={bucket.tokens:.1f}"
            )
            return (False, "Rate limit exceeded")
    
    def get_client_status(self, client_id: str) -> Dict[str, Any]:
        """Get rate limit status for a client."""
        if client_id not in self._buckets:
            bucket = self._buckets[client_id] = RateLimitBucket(
                capacity=self.capacity,
                refill_rate=self.requests_per_second
            )
        else:
            bucket = self._buckets[client_id]
            bucket.refill()
        
        return {
            "client_id": client_id,
            "available_tokens": bucket.tokens,
            "capacity": bucket.capacity,
            "refill_rate": self.requests_per_second,
            "requests_remaining": int(bucket.tokens)
        }
    
    def reset_client(self, client_id: str) -> None:
        """Reset rate limit for a client."""
        if client_id in self._buckets:
            del self._buckets[client_id]
            logger.info(f"Rate limit reset for {client_id}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get rate limiting statistics."""
        return {
            "active_clients": len(self._buckets),
            "requests_per_second": self.requests_per_second,
            "bucket_capacity": self.capacity,
            "clients": {
                cid: {
                    "tokens": bucket.tokens,
                    "capacity": bucket.capacity
                }
                for cid, bucket in self._buckets.items()
            }
        }
