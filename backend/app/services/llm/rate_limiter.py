import time
from collections import deque
from threading import Lock
from typing import Optional
from app.core.config import get_settings
from app.core.logging import get_logger
settings = get_settings()
logger = get_logger(__name__)

class RateLimiter:
    _instance: Optional['RateLimiter'] = None
    _lock = Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self.max_requests = 18
        self.time_window = 60
        self.request_times: deque = deque()
        self.lock = Lock()
        self._initialized = True
        logger.info('Rate limiter initialized', max_requests=self.max_requests, time_window=self.time_window)

    def wait_if_needed(self) -> None:
        with self.lock:
            now = time.time()
            while self.request_times and self.request_times[0] < now - self.time_window:
                self.request_times.popleft()
            threshold = int(self.max_requests * 0.9)
            if len(self.request_times) >= threshold:
                oldest_request = self.request_times[0]
                wait_time = self.time_window - (now - oldest_request) + 1.0
                if wait_time > 0:
                    logger.info('Approaching rate limit, waiting to prevent 429 errors', wait_seconds=wait_time, current_requests=len(self.request_times), threshold=threshold, max_requests=self.max_requests)
                    time.sleep(wait_time)
                    now = time.time()
                    while self.request_times and self.request_times[0] < now - self.time_window:
                        self.request_times.popleft()
            self.request_times.append(time.time())

    def handle_rate_limit_error(self) -> None:
        with self.lock:
            removed = 0
            while self.request_times and removed < 5:
                self.request_times.pop()
                removed += 1
            if removed > 0:
                logger.warning('Rate limit error detected, cleared recent requests for buffer', removed=removed)

    def get_status(self) -> dict:
        with self.lock:
            now = time.time()
            while self.request_times and self.request_times[0] < now - self.time_window:
                self.request_times.popleft()
            return {'current_requests': len(self.request_times), 'max_requests': self.max_requests, 'time_window': self.time_window, 'available_slots': max(0, self.max_requests - len(self.request_times))}