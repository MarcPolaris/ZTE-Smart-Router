"""Unit tests for the admin-session login cooldown."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from tests import ha_stubs

ha_stubs.install()

from custom_components.zte_smart_router.client_guard import GuardedZTEClient  # noqa: E402
from custom_components.zte_smart_router.zte_client import (  # noqa: E402
    ZTEConnectionError,
    ZTERouterClient,
)


class GuardedClientTests(unittest.TestCase):
    def test_cooldown_blocks_immediate_relogin(self) -> None:
        calls: list[int] = []
        with patch.object(
            ZTERouterClient, "login", side_effect=lambda: calls.append(1)
        ):
            client = GuardedZTEClient("192.168.2.1", "admin", "secret")
            client.login()
            self.assertEqual(len(calls), 1)

            with self.assertRaises(ZTEConnectionError):
                client.login()
            self.assertEqual(len(calls), 1)

            # Session reset (router reboot) must not be throttled.
            client._reset_session()
            client.login()
            self.assertEqual(len(calls), 2)

    def test_zero_cooldown_allways_logs_in(self) -> None:
        calls: list[int] = []
        with patch.object(
            ZTERouterClient, "login", side_effect=lambda: calls.append(1)
        ):
            client = GuardedZTEClient("192.168.2.1", "admin", "secret")
            client.login_cooldown = 0.0
            client.login()
            client.login()
            self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
