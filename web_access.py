"""Process-local preview protections, not production identity management."""
from collections import deque
from threading import Lock
from time import monotonic
import hmac

class PreviewAccess:
    def __init__(self, clock=monotonic, max_failures=5, login_window=300,
                 max_requests=60, request_window=3600, idle=1800, lifetime=14400):
        self.clock=clock
        self.max_failures=max_failures
        self.login_window=login_window
        self.max_requests=max_requests
        self.request_window=request_window
        self.idle=idle
        self.lifetime=lifetime
        self.failures=deque()
        self.requests=deque()
        self.lock=Lock()

    @staticmethod
    def prune(queue, now, window):
        while queue and now-queue[0]>=window:
            queue.popleft()

    def login(self, supplied, expected):
        with self.lock:
            now=self.clock()
            self.prune(self.failures,now,self.login_window)
            if len(self.failures)>=self.max_failures:
                return "throttled"
            if not expected or not hmac.compare_digest(supplied.encode(),expected.encode()):
                self.failures.append(now)
                return "denied"
            return "authorized"

    def valid_session(self, issued, touched):
        now=self.clock()
        return issued is not None and touched is not None and 0<=now-issued<self.lifetime and 0<=now-touched<self.idle

    def reserve_request(self):
        with self.lock:
            now=self.clock()
            self.prune(self.requests,now,self.request_window)
            if len(self.requests)>=self.max_requests:
                raise ValueError("Preview AI request limit reached.")
            self.requests.append(now)

ACCESS=PreviewAccess()
