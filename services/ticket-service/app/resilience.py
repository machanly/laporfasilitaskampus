"""Circuit breaker sederhana untuk panggilan ticket-service -> facility-service.

Keadaan:
  closed    : normal, semua panggilan diteruskan.
  open      : terlalu banyak kegagalan beruntun; panggilan langsung ditolak (tidak membebani service yang bermasalah).
  half_open : setelah masa tunggu, SATU panggilan percobaan diizinkan. Berhasil -> closed, gagal -> open lagi.
"""
import logging
import os
import threading
import time

log = logging.getLogger("circuit-breaker")

CLOSED, OPEN, HALF_OPEN = "closed", "open", "half_open"


class CircuitBreaker:
    def __init__(self, name: str = "facility-service", failure_threshold: int = 3,
                 reset_timeout: float = 10.0, clock=time.monotonic):
        self.name = name
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self._clock = clock
        self._lock = threading.Lock()
        self._state = CLOSED
        self._failures = 0
        self._opened_at = 0.0
        self._probe_in_flight = False

    @classmethod
    def from_env(cls, name: str = "facility-service") -> "CircuitBreaker":
        return cls(
            name=name,
            failure_threshold=int(os.getenv("BREAKER_FAILURE_THRESHOLD", "3")),
            reset_timeout=float(os.getenv("BREAKER_RESET_SECONDS", "10")),
        )

    @property
    def state(self) -> str:
        with self._lock:
            return self._state

    def allow(self) -> bool:
        """Boleh melakukan panggilan sekarang?"""
        with self._lock:
            if self._state == CLOSED:
                return True
            if self._state == OPEN:
                if self._clock() - self._opened_at >= self.reset_timeout:
                    self._transition(HALF_OPEN)
                    self._probe_in_flight = True
                    return True
                return False
            # half_open: hanya satu panggilan percobaan pada satu waktu
            if self._probe_in_flight:
                return False
            self._probe_in_flight = True
            return True

    def record_success(self) -> None:
        with self._lock:
            self._failures = 0
            self._probe_in_flight = False
            if self._state != CLOSED:
                self._transition(CLOSED)

    def record_failure(self) -> None:
        with self._lock:
            self._probe_in_flight = False
            if self._state == HALF_OPEN:
                self._open()
                return
            self._failures += 1
            if self._state == CLOSED and self._failures >= self.failure_threshold:
                self._open()

    def _open(self) -> None:
        self._opened_at = self._clock()
        self._transition(OPEN)

    def _transition(self, new_state: str) -> None:
        log.warning("circuit breaker %s: %s -> %s", self.name, self._state, new_state)
        self._state = new_state
