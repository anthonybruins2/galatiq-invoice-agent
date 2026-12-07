"""Shared request pacing for one application instance.

The defaults do not claim an account's request or token quota. A zero window
limit disables that cap. HTTP 429 still waits, using Retry-After when the
provider supplies a usable value and bounded backoff otherwise. A valid
Retry-After above the supported wait is not replaced by that shorter backoff.
"""
import math, random, time
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
from .contracts import ModelError

_RETRY_AFTER_LIMIT=600

class RequestScheduler:
    def __init__(self, cfg, clock=None, sleep=None, rng=None):
        self.cfg=cfg
        self.clock=clock or time.monotonic
        self.sleep=sleep or time.sleep
        self.rng=rng or random.Random()
        self._next=0.0
        self._starts=[]
        self._tokens=[]
        self._strikes=0
        self.deferred_seconds=0.0

    def wait_outside_deadline(self):
        """Wait out a shared cooldown before a document's own deadline starts.

        A provider wait above the supported budget is not slept and is not
        shortened. The caller holds that document instead.
        """
        delay=self._delay(self.clock())
        if delay>_RETRY_AFTER_LIMIT:
            self.deferred_seconds=delay
            return 0
        self.deferred_seconds=0.0
        return self._wait(None, scope='batch', enforce_deadline=False)

    def wait_for_turn(self, remaining, trace):
        """Wait, then reserve the next request. A wait past the deadline is not sent."""
        self._wait(trace, scope='request', enforce_deadline=True, remaining=remaining)
        now=self.clock()
        self._starts.append(now)
        self._next=max(self._next, now+float(self.cfg.min_request_interval_seconds))

    def note_rate_limit(self, retry_after):
        """Remember a shared cooldown. Returns the wait and whether it came from the provider."""
        if retry_after is None:
            power=min(self._strikes, 4)
            base=min(float(self.cfg.rate_limit_backoff_cap_seconds), float(self.cfg.rate_limit_backoff_seconds)*(2**power))
            wait=min(float(self.cfg.rate_limit_backoff_cap_seconds), base+(base*0.2*self.rng.random()))
            source='backoff'
        else:
            wait=max(0.0, float(retry_after))
            source='retry_after'
        self._strikes+=1
        self._next=max(self._next, self.clock()+wait)
        return wait, source

    def note_success(self, total_tokens):
        self._strikes=0
        if self.cfg.max_tokens_per_window and isinstance(total_tokens,(int,float)):
            self._tokens.append((self.clock(), float(total_tokens)))

    def _wait(self, trace, scope, enforce_deadline, remaining=None):
        delay=self._delay(self.clock())
        if enforce_deadline and delay>remaining:
            if trace: trace('rate_limit_wait', wait_ms=round(delay*1000,1), scope='deadline', sent=False)
            raise ModelError('run deadline exceeded')
        if delay>0:
            self.sleep(delay)
            if trace: trace('rate_limit_wait', wait_ms=round(delay*1000,1), scope=scope, sent=True)
        return round(delay*1000,1)

    def _delay(self, now):
        delay=max(0.0, self._next-now)
        window=float(self.cfg.request_window_seconds)
        if self.cfg.max_requests_per_window:
            self._starts=[item for item in self._starts if now-item<window]
            if len(self._starts)>=self.cfg.max_requests_per_window:
                delay=max(delay, window-(now-self._starts[0]))
        token_window=float(self.cfg.token_window_seconds)
        if self.cfg.max_tokens_per_window:
            self._tokens=[item for item in self._tokens if now-item[0]<token_window]
            if sum(item[1] for item in self._tokens)>=self.cfg.max_tokens_per_window and self._tokens:
                delay=max(delay, token_window-(now-self._tokens[0][0]))
        return delay

def parse_retry_after(value, now_wall):
    """Return seconds from a usable Retry-After. An unusable value returns None.

    A finite value above the supported wait is still returned. The scheduler
    holds instead of replacing it with a shorter backoff.
    """
    if not isinstance(value, str): return None
    text=value.strip()
    if not text: return None
    try:
        seconds=float(text)
    except ValueError:
        seconds=None
    if seconds is not None:
        if not math.isfinite(seconds) or seconds<0: return None
        return seconds
    try:
        when=parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError, OverflowError):
        return None
    if when is None: return None
    if when.tzinfo is None: when=when.replace(tzinfo=timezone.utc)
    delta=(when-datetime.fromtimestamp(now_wall, timezone.utc)).total_seconds()
    if not math.isfinite(delta): return None
    if delta<0: return 0.0
    return delta
