"""Unit tests for coordinator staleness, serial checks and mesh role detection."""
from __future__ import annotations

import time
import unittest
from types import SimpleNamespace

from tests import ha_stubs

ha_stubs.install()

from homeassistant.const import CONF_HOST  # noqa: E402

from custom_components.zte_smart_router import coordinator as coordinator_mod  # noqa: E402
from custom_components.zte_smart_router import switch as switch_mod  # noqa: E402
from custom_components.zte_smart_router.config_flow import _serial_matches  # noqa: E402
from custom_components.zte_smart_router.const import KEY_MUMIMO, KEY_TOPOLOGY  # noqa: E402
from custom_components.zte_smart_router.coordinator import (  # noqa: E402
    STALE_KEY_AFTER,
    ZTEDataUpdateCoordinator,
)
from custom_components.zte_smart_router.switch import (  # noqa: E402
    supported_switch_descriptions,
)


class CoordinatorStalenessTests(unittest.TestCase):
    def setUp(self) -> None:
        self.coord = ZTEDataUpdateCoordinator.__new__(ZTEDataUpdateCoordinator)
        self.coord._key_ts = {}
        self.coord._cycle = 0
        self.coord._slow_every = 6

    def test_fresh_keys_are_merged_and_stamped(self) -> None:
        data = {"wan": {"old": True}, "wifi": {"keep": True}}
        self.coord._merge_fresh(data, {"wan": {"new": True}})
        self.assertEqual(data["wan"], {"new": True})
        self.assertIn("wan", self.coord._key_ts)
        self.assertNotIn("wifi", self.coord._key_ts)
        self.coord._prune_stale(data)
        self.assertEqual(set(data), {"wan", "wifi"})

    def test_expired_keys_are_dropped(self) -> None:
        data = {"wan": {"a": 1}, "led": {"mode": "1"}}
        self.coord._merge_fresh(data, {"wan": {"a": 1}, "led": {"mode": "1"}})
        self.coord._key_ts["led"] = time.monotonic() - STALE_KEY_AFTER - 1
        self.coord._prune_stale(data)
        self.assertIn("wan", data)
        self.assertNotIn("led", data)
        self.assertNotIn("led", self.coord._key_ts)

    def test_slow_cycle_counter(self) -> None:
        self.coord.data = None
        self.assertTrue(self.coord._is_slow_cycle())  # first poll is always full
        self.coord.data = {}
        self.assertEqual(
            [self.coord._is_slow_cycle() for _ in range(6)],
            [False, False, False, False, False, True],
        )


class SerialCheckTests(unittest.TestCase):
    def test_matching_serial_passes(self) -> None:
        entry = SimpleNamespace(unique_id="SN123", data={CONF_HOST: "192.168.2.3"})
        self.assertTrue(_serial_matches(entry, "SN123"))

    def test_different_serial_rejected(self) -> None:
        entry = SimpleNamespace(unique_id="SN123", data={CONF_HOST: "192.168.2.3"})
        self.assertFalse(_serial_matches(entry, "SN999"))

    def test_legacy_host_keyed_entry_skips_check(self) -> None:
        entry = SimpleNamespace(
            unique_id="192.168.2.1", data={CONF_HOST: "192.168.2.1"}
        )
        self.assertTrue(_serial_matches(entry, "SN999"))


class MeshRoleTests(unittest.TestCase):
    """The mesh role lives on the coordinator so it can be re-evaluated."""

    def _coord(self, data: dict, host: str = "192.168.2.3") -> ZTEDataUpdateCoordinator:
        coord = ZTEDataUpdateCoordinator.__new__(ZTEDataUpdateCoordinator)
        coord.data = data
        coord.entry = SimpleNamespace(data={CONF_HOST: host})
        return coord

    def test_missing_topology_is_pending(self) -> None:
        self.assertIsNone(self._coord({}).mesh_role)

    def test_controller_is_true(self) -> None:
        coord = self._coord(
            {KEY_TOPOLOGY: {"controller": {"ip": "192.168.2.3"}, "agents": []}}
        )
        self.assertTrue(coord.mesh_role)

    def test_slave_is_false(self) -> None:
        coord = self._coord(
            {KEY_TOPOLOGY: {"controller": {"ip": "192.168.2.1"}, "agents": []}},
            host="192.168.2.5",
        )
        self.assertFalse(coord.mesh_role)

    def test_standalone_without_controller_ip_is_true(self) -> None:
        coord = self._coord({KEY_TOPOLOGY: {"controller": {}, "agents": []}})
        self.assertTrue(coord.mesh_role)

    def test_hostname_cannot_compare_defaults_to_true(self) -> None:
        coord = self._coord(
            {KEY_TOPOLOGY: {"controller": {"ip": "192.168.2.1"}, "agents": []}},
            host="router.local",
        )
        self.assertTrue(coord.mesh_role)

    def test_slow_every_property(self) -> None:
        coord = ZTEDataUpdateCoordinator.__new__(ZTEDataUpdateCoordinator)
        coord._slow_every = 6
        self.assertEqual(coord.slow_every, 6)


class SwitchCapabilityTests(unittest.TestCase):
    def test_mumimo_created_when_router_reports_feature(self) -> None:
        data = {KEY_MUMIMO: {"mumimo": False}}
        keys = [desc.key for desc in supported_switch_descriptions(data)]
        self.assertIn("mumimo", keys)

    def test_mumimo_skipped_when_endpoint_has_no_feature(self) -> None:
        # Wi-Fi 6 router (e.g. ZXHN E2631): endpoint answered with no array.
        keys = [desc.key for desc in supported_switch_descriptions({KEY_MUMIMO: None})]
        self.assertNotIn("mumimo", keys)
        self.assertIn("wifi_5g", keys)
        self.assertEqual(len(keys), 11)

    def test_mumimo_kept_when_endpoint_not_read(self) -> None:
        # Key missing = transient read failure; do not drop the entity.
        keys = [desc.key for desc in supported_switch_descriptions({})]
        self.assertIn("mumimo", keys)

    def test_mumimo_miss_streak_counts_only_conclusive_polls(self) -> None:
        next_miss = coordinator_mod._next_mumimo_miss
        self.assertEqual(next_miss(0, {"fwver": {"v": "1"}}), 1)
        self.assertEqual(next_miss(1, {"fwver": {"v": "1"}}), 2)
        self.assertEqual(next_miss(2, {"fwver": {"v": "1"}, KEY_MUMIMO: {}}), 0)
        # budget abort (no fwver either) is inconclusive: count unchanged
        self.assertEqual(next_miss(1, {"wan": {}}), 1)

    def test_mumimo_dropped_after_conclusive_miss_streak(self) -> None:
        drop = switch_mod._mumimo_should_be_dropped
        self.assertFalse(drop({}, 0))
        self.assertFalse(drop({}, 2))
        self.assertTrue(drop({}, 3))
        self.assertTrue(drop({KEY_MUMIMO: None}, 0))

    def test_mumimo_registry_cleanup_selects_switch_by_entity_id(self) -> None:
        # HA stores the integration domain ("zte_smart_router") in
        # entity.platform, not "switch"; cleanup must not filter on platform.
        removed: list[str] = []
        registry = SimpleNamespace(
            entities={
                "sensor.keep": SimpleNamespace(
                    entity_id="sensor.keep",
                    platform="zte_smart_router",
                    config_entry_id="entry1",
                    unique_id="SN1_mumimo",
                ),
                "switch.zxhn_e2631_mumimo": SimpleNamespace(
                    entity_id="switch.zxhn_e2631_mumimo",
                    platform="zte_smart_router",
                    config_entry_id="entry1",
                    unique_id="SN1_mumimo",
                ),
                "switch.other_entry": SimpleNamespace(
                    entity_id="switch.other_entry",
                    platform="zte_smart_router",
                    config_entry_id="entry2",
                    unique_id="SN1_mumimo",
                ),
            },
            async_remove=removed.append,
        )
        coord = SimpleNamespace(
            data={"device": {"serial_number": "SN1"}},
            entry=SimpleNamespace(entry_id="entry1", data={CONF_HOST: "192.168.5.2"}),
        )
        original = switch_mod.er.async_get
        switch_mod.er.async_get = lambda _hass: registry
        try:
            switch_mod._remove_unsupported_mumimo_entity(None, coord)
        finally:
            switch_mod.er.async_get = original
        self.assertEqual(removed, ["switch.zxhn_e2631_mumimo"])


if __name__ == "__main__":
    unittest.main()
