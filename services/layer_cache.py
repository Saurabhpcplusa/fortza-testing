"""
Layer result caching to reduce redundant processing.
Caches layer results based on input data hash for configurable TTL.
"""
import hashlib
import json
import time
from typing import Dict, Any, Optional, Tuple
from collections import OrderedDict
import threading

from env import ENABLE_LAYER_CACHE, LAYER_CACHE_TTL


class LayerCache:
    """
    Thread-safe LRU cache for layer execution results.
    Reduces redundant processing for identical inputs.
    """
    
    def __init__(self, max_size: int = 1000, ttl_seconds: int = LAYER_CACHE_TTL):
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self._cache: OrderedDict[str, Tuple[float, Any]] = OrderedDict()
        self._lock = threading.RLock()
        self._hits = 0
        self._misses = 0
    
    def _generate_key(self, layer_value: str, input_data: Dict[str, Any]) -> str:
        """Generate cache key from layer name and input data."""
        # Sort keys for consistent hashing
        sorted_input = json.dumps(input_data, sort_keys=True, default=str)
        combined = f"{layer_value}:{sorted_input}"
        return hashlib.md5(combined.encode()).hexdigest()
    
    def get(self, layer_value: str, input_data: Dict[str, Any]) -> Optional[Any]:
        """Get cached result if exists and not expired."""
        if not ENABLE_LAYER_CACHE:
            return None
            
        key = self._generate_key(layer_value, input_data)
        
        with self._lock:
            if key in self._cache:
                timestamp, result = self._cache[key]
                
                # Check if expired
                if time.time() - timestamp > self.ttl_seconds:
                    del self._cache[key]
                    self._misses += 1
                    return None
                
                # Move to end (LRU)
                self._cache.move_to_end(key)
                self._hits += 1
                return result
            
            self._misses += 1
            return None
    
    def set(self, layer_value: str, input_data: Dict[str, Any], result: Any) -> None:
        """Cache a layer result."""
        if not ENABLE_LAYER_CACHE:
            return
            
        key = self._generate_key(layer_value, input_data)
        
        with self._lock:
            # Remove oldest if at capacity
            while len(self._cache) >= self.max_size:
                self._cache.popitem(last=False)
            
            self._cache[key] = (time.time(), result)
    
    def clear(self) -> None:
        """Clear all cached entries."""
        with self._lock:
            self._cache.clear()
            self._hits = 0
            self._misses = 0
    
    def stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with self._lock:
            total = self._hits + self._misses
            hit_rate = (self._hits / total * 100) if total > 0 else 0
            return {
                "size": len(self._cache),
                "max_size": self.max_size,
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": f"{hit_rate:.1f}%",
                "ttl_seconds": self.ttl_seconds,
                "enabled": ENABLE_LAYER_CACHE
            }


# Global cache instance
layer_cache = LayerCache()


def get_cached_or_execute(layer_value: str, input_data: Dict[str, Any], executor_func) -> Any:
    """
    Get cached result or execute and cache.
    
    Args:
        layer_value: Layer controller name
        input_data: Input data for the layer
        executor_func: Function to execute if cache miss (should return result)
    
    Returns:
        Layer execution result (from cache or fresh execution)
    """
    # Try cache first
    cached = layer_cache.get(layer_value, input_data)
    if cached is not None:
        return cached
    
    # Execute and cache
    result = executor_func()
    layer_cache.set(layer_value, input_data, result)
    return result
