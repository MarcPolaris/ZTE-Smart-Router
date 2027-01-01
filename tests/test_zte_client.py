"""Unit tests for the ZTE protocol client and polling budget."""
from __future__ import annotations

import json
import time
import unittest
from urllib.parse import parse_qs, urlparse

from tests import ha_stubs

ha_stubs.install()

from custom_components.zte_smart_router import zte_client as zc  # noqa: E402


class FakeCookies:
    def clear(self) -> None:
        pass


class FakeResponse:
    def __init__(self, text: str = "", headers: dict[str, str] | None = None) -> None:
        self.text = text
        self.headers = headers or {}

    def json(self) -> dict:
        return json.loads(self.text)


class FakeSession:
    def __init__(self) -> None:
        self.headers: dict[str, str] = {}
        self.hooks: dict[str, list] = {}
        self.cookies = FakeCookies()
        self.get_calls: list[tuple[str, dict]] = []
        self.post_calls: list[tuple[str, dict, dict]] = []
        self.responder = None

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        self.get_calls.append((url, kwargs))
        resp = self.responder("GET", url, None, kwargs)
        self._run_hooks(resp)
        return resp

    def post(self, url: str, data: dict | None = None, **kwargs: object) -> FakeResponse:
        self.post_calls.append((url, data, kwargs))
        resp = self.responder("POST", url, data, kwargs)
        self._run_hooks(resp)
        return resp

    def _run_hooks(self, resp: FakeResponse) -> None:
        for hook in self.hooks.get("response", []):
            hook(resp)

    def close(self) -> None:
        pass


def make_client(responder) -> zc.ZTERouterClient:
    client = zc.ZTERouterClient("192.168.2.1", "admin", "secret")
    client._session = FakeSession()
    client._session.responder = responder
    client._session.hooks["response"] = [client._capture_token]
    return client


def tag_of(url: str) -> str:
    return parse_qs(urlparse(url).query).get("_tag", [""])[0]


def ok_json(payload: dict | None = None, token: str = "tok1") -> FakeResponse:
    return FakeResponse(
        json.dumps(payload if payload is not None else {"IF_ERRORID": "0"}),
        {"X_XSRF_TOKEN": token},
    )


LOGIN_PAGE = "<!DOCTYPE html><html>login</html>"


class AuthErrorTests(unittest.TestCase):
    def test_credentials_error_is_distinct(self) -> None:
        def responder(method, url, data, kwargs):
            if tag_of(url) == zc.TAG_LOGIN_TOKEN:
                return ok_json({"logintoken": "lt", "_sessionToken": "st"})
            return ok_json({"login_need_refresh": False})

        with self.assertRaises(zc.ZTECredentialsError) as ctx:
            make_client(responder).login()
        self.assertIsInstance(ctx.exception, zc.ZTEAuthError)

    def test_preempt_failure_is_transient_auth_error(self) -> None:
        def responder(method, url, data, kwargs):
            if tag_of(url) == zc.TAG_LOGIN_TOKEN:
                return ok_json({"logintoken": "lt", "_sessionToken": "st"})
            if tag_of(url) == zc.TAG_LOGIN_ENTRY:
                return ok_json(
                    {
                        "loginErrType": "e_exceed_max_user_preempt",
                        "sess_token": "sess1",
                        "login_need_refresh": False,
                    }
                )
            return ok_json({"login_need_refresh": False})

        with self.assertRaises(zc.ZTEAuthError) as ctx:
            make_client(responder).login()
        self.assertNotIsInstance(ctx.exception, zc.ZTECredentialsError)

    def test_get_relogs_in_once(self) -> None:
        seen = {"data": 0}

        def responder(method, url, data, kwargs):
            tag = tag_of(url)
            if tag == zc.TAG_LOGIN_TOKEN:
                return ok_json({"logintoken": "lt", "_sessionToken": "st"})
            if tag == zc.TAG_LOGIN_ENTRY:
                return ok_json({"login_need_refresh": True, "sess_token": "sess1"})
            seen["data"] += 1
            if seen["data"] == 1:
                return FakeResponse(LOGIN_PAGE)
            return ok_json({"IF_ERRORID": "0", "answer": 42})

        client = make_client(responder)
        result = client._get(zc.TAG_HEARTBEAT)
        self.assertEqual(result["answer"], 42)
        self.assertEqual(seen["data"], 2)

    def test_page_expired_does_not_resubmit_form(self) -> None:
        def responder(method, url, data, kwargs):
            tag = tag_of(url)
            if tag == zc.TAG_LOGIN_TOKEN:
                return ok_json({"logintoken": "lt", "_sessionToken": "st"})
            if tag == zc.TAG_LOGIN_ENTRY:
                return ok_json({"login_need_refresh": True, "sess_token": "sess1"})
            if tag == zc.TAG_LED:
                return ok_json({"IF_ERRORID": "-1452", "IF_ERRORSTR": "页面过期"})
            return ok_json()

        client = make_client(responder)
        with self.assertRaises(zc.ZTECommandError):
            client._post(zc.TAG_LED, {"IF_ACTION": "Apply"})
        led_posts = [1 for url, *_ in client._session.post_calls if tag_of(url) == zc.TAG_LED]
        self.assertEqual(len(led_posts), 1)


class PollBudgetTests(unittest.TestCase):
    def test_request_timeout_respects_deadline(self) -> None:
        client = make_client(lambda *a: ok_json())
        self.assertEqual(client._request_timeout(), 15)
        with client._poll_budget(0.01):
            time.sleep(0.02)
            with self.assertRaises(zc.ZTEPollBudgetExhausted):
                client._request_timeout()
        # deadline is restored on exit
        self.assertEqual(client._request_timeout(), 15)

    def test_fast_poll_avoids_slow_endpoints(self) -> None:
        tags: list[str] = []

        def responder(method, url, data, kwargs):
            tag = tag_of(url)
            tags.append(tag)
            if tag == zc.TAG_LOGIN_TOKEN:
                return ok_json({"logintoken": "lt", "_sessionToken": "st"})
            if tag == zc.TAG_LOGIN_ENTRY:
                return ok_json({"login_need_refresh": True, "sess_token": "sess1"})
            return ok_json({"IF_ERRORID": "0", "instances": []})

        state = make_client(responder).poll_fast()
        self.assertEqual(
            set(state), {"wan", "wifi", "guest_wifi", "summary"}
        )
        for slow_tag in (
            zc.TAG_LED,
            zc.TAG_UPNP,
            zc.TAG_WIFI_COMPAT,
            zc.TAG_WIFI7_SPECIAL,
            zc.TAG_DEVICE_INFO,
        ):
            self.assertNotIn(slow_tag, tags)

    def test_full_poll_stops_when_budget_exhausted(self) -> None:
        data_calls = {"n": 0}

        def responder(method, url, data, kwargs):
            tag = tag_of(url)
            if tag == zc.TAG_LOGIN_TOKEN:
                return ok_json({"logintoken": "lt", "_sessionToken": "st"})
            if tag == zc.TAG_LOGIN_ENTRY:
                return ok_json({"login_need_refresh": True, "sess_token": "sess1"})
            data_calls["n"] += 1
            return ok_json({"IF_ERRORID": "0", "instances": []})

        client = make_client(responder)
        client.FULL_POLL_BUDGET = 0.0
        self.assertEqual(client.poll_all(), {})
        # Aborts at login or the first reader; no cascade of 20 failing readers.
        self.assertLessEqual(data_calls["n"], 1)

    def test_mumimo_rejected_by_firmware_records_none(self) -> None:
        # Wi-Fi 6 firmware (e.g. ZXHN E2631) answers the Wi-Fi 7 endpoint
        # with an error code, not an empty array; poll_all must still record
        # None so the switch platform can drop the unavailable entity.
        def responder(method, url, data, kwargs):
            tag = tag_of(url)
            if tag == zc.TAG_LOGIN_TOKEN:
                return ok_json({"logintoken": "lt", "_sessionToken": "st"})
            if tag == zc.TAG_LOGIN_ENTRY:
                return ok_json({"login_need_refresh": True, "sess_token": "sess1"})
            if tag == zc.TAG_WIFI7_SPECIAL:
                return ok_json({"IF_ERRORID": "-8001", "IF_ERRORSTR": "no such page"})
            return ok_json({"IF_ERRORID": "0", "instances": []})

        state = make_client(responder).poll_all()
        self.assertIsNone(state["mumimo"])

    def test_fast_poll_tolerates_one_bad_endpoint(self) -> None:
        def responder(method, url, data, kwargs):
            tag = tag_of(url)
            if tag == zc.TAG_LOGIN_TOKEN:
                return ok_json({"logintoken": "lt", "_sessionToken": "st"})
            if tag == zc.TAG_LOGIN_ENTRY:
                return ok_json({"login_need_refresh": True, "sess_token": "sess1"})
            if tag == zc.TAG_WAN_INTERNET:
                return FakeResponse("not xml or json")
            return ok_json({"IF_ERRORID": "0", "instances": []})

        state = make_client(responder).poll_fast()
        self.assertIn("wan", state)
        self.assertIn("summary", state)


class ParserTests(unittest.TestCase):
    def test_to_int_handles_firmware_junk(self) -> None:
        self.assertEqual(zc.ZTERouterClient._to_int(" 12 "), 12)
        self.assertEqual(zc.ZTERouterClient._to_int("1.5e2"), 150)
        self.assertEqual(zc.ZTERouterClient._to_int("N/A", 7), 7)

    def test_parse_xml_instances(self) -> None:
        xml = (
            "<ajax_response_xml_root><IF_ERRORID>0</IF_ERRORID>"
            "<Instance><ParaName>Foo</ParaName><ParaValue>a%20b</ParaValue></Instance>"
            "</ajax_response_xml_root>"
        )
        parsed = zc.ZTERouterClient._parse_xml(xml)
        self.assertEqual(parsed["instances"], [{"Foo": "a b"}])


class WanMacTests(unittest.TestCase):
    def _wan_client(self, instances: list[dict]) -> zc.ZTERouterClient:
        def responder(method, url, data, kwargs):
            if tag_of(url) == zc.TAG_WAN_INTERNET:
                return ok_json({"IF_ERRORID": "0", "instances": instances})
            return ok_json({"IF_ERRORID": "0", "instances": []})

        client = make_client(responder)
        client._logged_in = True
        return client

    def test_mac_from_eui64_lla(self) -> None:
        self.assertEqual(
            zc.ZTERouterClient._mac_from_ipv6_lla("fe80::fa73:1aff:fe93:25e2"),
            "f8:73:1a:93:25:e2",
        )

    def test_mac_from_lla_rejects_non_eui64(self) -> None:
        self.assertEqual(zc.ZTERouterClient._mac_from_ipv6_lla("fe80::1"), "")
        self.assertEqual(zc.ZTERouterClient._mac_from_ipv6_lla("not-an-address"), "")
        self.assertEqual(zc.ZTERouterClient._mac_from_ipv6_lla(""), "")

    def test_pppoe_empty_mac_and_workifmac_falls_back_to_lla(self) -> None:
        # Older firmware without WorkIFMac: EUI-64 LLA is the last resort.
        instances = [
            {
                "IpMode": "Both",
                "IPAddress": "36.32.178.188",
                "MacAddr": "",
                "WorkIFMac": "",
                "LLA": "fe80::fa73:1aff:fe93:25e2",
                "ConnStatus": "Connected",
            }
        ]
        wan = self._wan_client(instances).get_wan_status()
        self.assertEqual(wan["wan1"]["mac_address"], "f8:73:1a:93:25:e2")

    def test_workifmac_used_when_macaddr_empty(self) -> None:
        # SR1001 shape: PPPoE WAN, MacAddr empty, WorkIFMac filled in.
        instances = [
            {
                "IpMode": "Both",
                "IPAddress": "36.32.178.188",
                "MacAddr": "",
                "WorkIFMac": "f8:73:1a:93:25:e2",
                "LLA": "fe80::fa73:1aff:fe93:25e2",
                "ConnStatus": "Connected",
            }
        ]
        wan = self._wan_client(instances).get_wan_status()
        self.assertEqual(wan["wan1"]["mac_address"], "f8:73:1a:93:25:e2")

    def test_reported_mac_wins_over_lla(self) -> None:
        instances = [
            {
                "IpMode": "Both",
                "IPAddress": "192.168.2.3",
                "MacAddr": "58:ed:99:a6:a0:32",
                "LLA": "fe80::fa73:1aff:fe93:25e2",
                "ConnStatus": "Connected",
            }
        ]
        wan = self._wan_client(instances).get_wan_status()
        self.assertEqual(wan["wan1"]["mac_address"], "58:ed:99:a6:a0:32")


if __name__ == "__main__":
    unittest.main()
