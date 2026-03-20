"""
Replay Protection Lock - Prevents duplicate request execution
=============================================================

Implements nonce-based replay attack detection using sliding window
and cryptographic nonce tracking.

Author: BHIV Sovereign Stack Team
Version: 3.0.0
"""

import logging
import time
from typing import Set, Dict, Tuple, Optional
from collections import defaultdict

logger = logging.getLogger(__name__)


class ReplayProtectionLock:
    """
    Replay Protection - Detects and prevents replay attacks.
    
    Maintains a window of recently-seen nonces to ensure each
    request is processed exactly once.
    """
    
    def __init__(self, window_seconds: int = 3600):
        """
        Initialize replay protection.
        
        Args:
            window_seconds: Time window for nonce tracking (default 1 hour)
        """
        self.window_seconds = window_seconds
        self._nonce_store: Dict[str, float] = {}  # nonce -> timestamp
        self._subject_nonces: Dict[str, Set[str]] = defaultdict(set)  # subject -> set of nonces
        logger.info(f"ReplayProtectionLock initialized | window={window_seconds}s")
    
    def check_nonce(self, subject: str, nonce: str) -> Tuple[bool, str]:
        """
        Check and register a nonce.
        
        Args:
            subject: The subject/entity making the request
            nonce: The cryptographic nonce
            
        Returns:
            Tuple of (is_fresh, message)
                is_fresh=True if nonce is new and valid
                is_fresh=False if nonce is replayed or invalid
        """
        if not subject or not nonce:
            return (False, "Missing subject or nonce")
        
        current_time = time.time()
        
        # Clean expired nonces
        self._cleanup_old_nonces(current_time)
        
        # Check if nonce already seen
        if nonce in self._nonce_store:
            logger.warning(
                f"Replay attempt detected | subject={subject} | nonce={nonce}"
            )
            return (False, "Nonce already used (replay attempt)")
        
        # Register nonce
        self._nonce_store[nonce] = current_time
        self._subject_nonces[subject].add(nonce)
        
        logger.debug(f"Nonce registered | subject={subject} | nonce={nonce}")
        return (True, "Nonce accepted")
    
    def get_nonce_age(self, nonce: str) -> Optional[float]:
        """
        Get the age of a nonce in seconds.
        
        Args:
            nonce: The nonce to check
            
        Returns:
            Age in seconds if nonce exists, None otherwise
        """
        if nonce in self._nonce_store:
            return time.time() - self._nonce_store[nonce]
        return None
    
    def is_nonce_recent(self, nonce: str) -> bool:
        """Check if a nonce is within the acceptance window."""
        age = self.get_nonce_age(nonce)
        if age is None:
            return False
        return age <= self.window_seconds
    
    def _cleanup_old_nonces(self, current_time: float) -> int:
        """
        Remove nonces older than window.
        
        Args:
            current_time: Current timestamp
            
        Returns:
            Number of nonces cleaned
        """
        cutoff = current_time - self.window_seconds
        
        old_nonces = [
            nonce for nonce, timestamp in self._nonce_store.items()
            if timestamp < cutoff
        ]
        
        for nonce in old_nonces:
            del self._nonce_store[nonce]
        
        # Clean subject tracking
        for subject in list(self._subject_nonces.keys()):
            self._subject_nonces[subject] = {
                n for n in self._subject_nonces[subject]
                if n in self._nonce_store
            }
            if not self._subject_nonces[subject]:
                del self._subject_nonces[subject]
        
        if old_nonces:
            logger.debug(f"Cleaned {len(old_nonces)} expired nonces")
        
        return len(old_nonces)
    
    def get_stats(self) -> Dict[str, any]:
        """Get replay protection statistics."""
        return {
            "active_nonces": len(self._nonce_store),
            "tracked_subjects": len(self._subject_nonces),
            "window_seconds": self.window_seconds
        }
    
    def get_subject_history(self, subject: str) -> int:
        """Get count of nonces for a subject."""
        return len(self._subject_nonces.get(subject, set()))
