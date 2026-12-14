"""Login policy for the ZTE router client.

The router keeps exactly one admin session: every successful login preempts
whatever was logged in before (the web console, the ZTE mobile app). The client
re-authenticates automatically when a request comes back as the login page,
which is correct *once* - but when the session keeps dropping (network flap,
credentials changed in the console, router still booting) logging in on every
poll turns into a ping-pong that kicks the user out of the router UI again and
again.

This wrapper adds a cooldown to those automatic re-logins. It only overrides
the two places where the policy applies; the protocol work stays in
``ZTERouterClient``.
"""
from __future__ import annotations

import logging
import time

from .zte_client import ZTEConnectionError, ZTERouterClient

_LOGGER = logging.getLogger(__name__)

# Minimum seconds between two logins. One minute means a flapping session costs
# at most one preemption per minute instead of one per poll.
LOGIN_COOLDOWN: float = 60.0


class GuardedZTEClient(ZTERouterClient):
    """ZTE client that refuses to preempt the admin session too often."""

    login_cooldown: float = LOGIN_COOLDOWN

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        # monotonic timestamp of the last successful login; 0 means "never
        # logged in", which must never be throttled
        self._last_login_ts = 0.0

    def login(self) -> None:
        """Log in, unless that would preempt a session we just took over."""
        now = time.monotonic()
        if self._last_login_ts and now - self._last_login_ts < self.login_cooldown:
            raise ZTEConnectionError(
                "Session lost, but the admin session was already taken over "
                f"less than {self.login_cooldown:.0f}s ago; skipping the re-login "
                "so the router console and mobile app are not kicked again"
            )
        super().login()
        self._last_login_ts = time.monotonic()
        _LOGGER.debug("Login recorded for cooldown throttling")

    def _reset_session(self) -> None:
        """Forget the session, allowing an immediate login again.

        Reached after a reboot, where a fresh login is the expected next step
        and must not be blocked by the cooldown.
        """
        super()._reset_session()
        self._last_login_ts = 0.0
