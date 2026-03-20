"""
Atomicity Lock - Ensures serialized access to shared resources
==============================================================

Provides distributed lock mechanism for atomic resource updates
in the sovereign stack.

Author: BHIV Sovereign Stack Team
Version: 3.0.0
"""

import logging
import time
import uuid
from typing import Optional, Dict, Any
from dataclasses import dataclass, asdict
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class AtomicityLockState:
    """State of an atomicity lock."""
    resource_id: str
    lock_id: str
    owner: str
    acquired_at: float
    expires_at: float
    operation: str
    
    def is_expired(self) -> bool:
        """Check if lock has expired."""
        return time.time() > self.expires_at
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)


class AtomicityLock:
    """
    Atomic Lock Manager - Ensures exclusive access to resources.
    
    Implements a distributed lock mechanism with TTL, ownership,
    and automatic expiration.
    """
    
    def __init__(self, default_ttl_seconds: int = 30):
        """
        Initialize the atomicity lock manager.
        
        Args:
            default_ttl_seconds: Default lock time-to-live
        """
        self.default_ttl_seconds = default_ttl_seconds
        self._locks: Dict[str, AtomicityLockState] = {}
        logger.info(f"AtomicityLock initialized | default_ttl={default_ttl_seconds}s")
    
    def acquire(self, 
               resource_id: str,
               owner: str,
               operation: str = "unknown",
               ttl_seconds: Optional[int] = None) -> Optional[str]:
        """
        Acquire a lock on a resource.
        
        Args:
            resource_id: The resource to lock
            owner: Owner/requester identifier
            operation: Description of operation
            ttl_seconds: Time-to-live (uses default if not specified)
            
        Returns:
            Lock ID if successful, None if lock held by other owner
        """
        ttl = ttl_seconds or self.default_ttl_seconds
        now = time.time()
        
        # Check if resource is already locked
        if resource_id in self._locks:
            existing = self._locks[resource_id]
            if not existing.is_expired():
                logger.warning(
                    f"Lock denied | resource={resource_id} | "
                    f"held_by={existing.owner} | requester={owner}"
                )
                return None
            else:
                # Cleanup expired lock
                del self._locks[resource_id]
                logger.debug(f"Cleaned expired lock on {resource_id}")
        
        # Create new lock
        lock_id = str(uuid.uuid4())
        lock = AtomicityLockState(
            resource_id=resource_id,
            lock_id=lock_id,
            owner=owner,
            acquired_at=now,
            expires_at=now + ttl,
            operation=operation
        )
        
        self._locks[resource_id] = lock
        logger.info(
            f"Lock acquired | resource={resource_id} | "
            f"owner={owner} | operation={operation} | ttl={ttl}s"
        )
        
        return lock_id
    
    def release(self, resource_id: str, lock_id: str, owner: str) -> bool:
        """
        Release a lock.
        
        Args:
            resource_id: The resource to unlock
            lock_id: The lock ID
            owner: Owner making the release
            
        Returns:
            True if released, False if lock not held or wrong owner
        """
        if resource_id not in self._locks:
            logger.warning(f"Release failed | resource={resource_id} | no lock")
            return False
        
        lock = self._locks[resource_id]
        
        if lock.lock_id != lock_id:
            logger.warning(
                f"Release failed | resource={resource_id} | "
                f"wrong_lock_id (expected {lock.lock_id}, got {lock_id})"
            )
            return False
        
        if lock.owner != owner:
            logger.warning(
                f"Release failed | resource={resource_id} | "
                f"wrong_owner (expected {lock.owner}, got {owner})"
            )
            return False
        
        del self._locks[resource_id]
        logger.info(f"Lock released | resource={resource_id} | owner={owner}")
        return True
    
    def is_locked(self, resource_id: str) -> bool:
        """Check if a resource is currently locked."""
        if resource_id not in self._locks:
            return False
        
        lock = self._locks[resource_id]
        if lock.is_expired():
            del self._locks[resource_id]
            return False
        
        return True
    
    def get_lock_info(self, resource_id: str) -> Optional[Dict[str, Any]]:
        """Get information about a resource's lock."""
        if resource_id not in self._locks:
            return None
        
        lock = self._locks[resource_id]
        if lock.is_expired():
            del self._locks[resource_id]
            return None
        
        return {
            **lock.to_dict(),
            "time_remaining": max(0, lock.expires_at - time.time())
        }
    
    def cleanup_expired(self) -> int:
        """
        Clean up expired locks.
        
        Returns:
            Number of locks cleaned
        """
        now = time.time()
        expired_keys = [
            key for key, lock in self._locks.items()
            if lock.is_expired()
        ]
        
        for key in expired_keys:
            del self._locks[key]
        
        if expired_keys:
            logger.info(f"Cleaned {len(expired_keys)} expired locks")
        
        return len(expired_keys)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get lock statistics."""
        self.cleanup_expired()
        return {
            "active_locks": len(self._locks),
            "locks": [lock.to_dict() for lock in self._locks.values()]
        }
