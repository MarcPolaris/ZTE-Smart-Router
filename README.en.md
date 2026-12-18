<div align="center">

<a id="zte-smart-router"></a>
# ZTE Smart Router

**A deep Home Assistant integration for ZTE home Wi-Fi routers**  
LAN direct · No cloud · No MQTT · No firmware modification

[![Release](https://img.shields.io/github/v/release/MarcPolaris/ZTE-Smart-Router?style=for-the-badge&logo=github&color=41BDF5)](https://github.com/MarcPolaris/ZTE-Smart-Router/releases)
[![License](https://img.shields.io/badge/license-MIT-blue?style=for-the-badge)](LICENSE)
[![Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5?style=for-the-badge)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=MarcPolaris&repository=ZTE-Smart-Router&category=integration)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2025.10%2B-41BDF5.svg?style=for-the-badge)](https://www.home-assistant.io/)
[![Stars](https://img.shields.io/github/stars/MarcPolaris/ZTE-Smart-Router?style=for-the-badge&color=FFD700)](https://github.com/MarcPolaris/ZTE-Smart-Router/stargazers)

[![LAN-direct architecture](https://img.shields.io/badge/Architecture-LAN%20direct-success?style=flat-square)](#how-it-works)
[![15 switches · 57 sensors](https://img.shields.io/badge/Entities-15%20switches%20%C2%B7%2057%20sensors-41BDF5?style=flat-square)](#entities)
[![Mesh master + slave](https://img.shields.io/badge/Mesh-master%20%2B%20slave-7B68EE?style=flat-square)](#supported-models)
[![EN / 中文](https://img.shields.io/badge/Language-English%20%2F%20%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-D29922?style=flat-square)](README.md)
[![China mainland](https://img.shields.io/badge/Region-China%20mainland-D73A4A?style=flat-square)](#supported-models)

[Quick start](#quick-start) · [Highlights](#highlights) · [How it works](#how-it-works) · [Supported models](#supported-models) · [Installation](#installation) · [Configuration](#configuration) · [Entities](#entities) · [Automation examples](#automation-examples) · [Troubleshooting](#troubleshooting) · [Feedback](#feedback)

**English** | [简体中文](README.md)

</div>

> **Scope**: this integration targets ZTE **home Wi-Fi routers**. It talks to the router's own web management interface, with all traffic staying on your LAN. Verified models are listed below; other models need your own testing.

---

<a id="quick-start"></a>
## 🚀 Quick start

Three steps: **add repository → install integration → add device**

1. **Add repository**: Settings → Marketplace → **Add from link** (top right) → paste `https://github.com/MarcPolaris/ZTE-Smart-Router`, content type **Integration**.
2. **Install**: open the repository page and select **Install**; if prompted to restart, restart from **Repairs**.
3. **Add integration**: Settings → Devices & services → Add integration → search **ZTE Smart Router** → enter the router address, username and password.

[![Open in Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=MarcPolaris&repository=ZTE-Smart-Router&category=integration)

<a id="highlights"></a>
## ✨ Highlights

| Capability | Details |
| :-- | :-- |
| 📍 **Reliable presence** | One tracker per client, named by the alias you set on the router or in the ZTE Smart Life app and kept while offline; attributes include IP, hostname, link type, band, RSSI, upstream Mesh node and live traffic. |
| 🎛 **Complete Wi-Fi control** | Dual-band sync, MLO, per-band switches, SSID hiding, guest networks and the Wi-Fi 5 compatibility network (master + per-band). |
| 💡 **LED and UPnP** | Turn the LED on/off instantly; one master switch for UPnP — neither touches the router's existing schedules or other settings. |
| ⚡ **Two-speed polling** | Wi-Fi / WAN state every 5 s, device list and topology every 30 s; both configurable. |
| 🔕 **Quiet on demand** | *Pause polling* is a local-only switch that stops all access to the router so it never fights your own browser session. |
| 🔄 **IP change needs no re-adding** | After swapping the main router or changing subnet, use *Reconfigure* in the entry's three-dot menu; entities, history and automations are preserved. |
| 🌐 **Mesh networking** | Client trackers are created once by the master router, not duplicated on slave nodes; upstream Mesh nodes are identified. |
| 🌍 **Multilingual** | English, 简体中文. |

**Entity platforms**: sensor · switch · button · device_tracker

<a id="how-it-works"></a>
<a id="architecture"></a>
## 🔌 How it works

| Setup | Connection | Runtime |
| :-- | :-- | :-- |
| 1. Enter host, username and password<br>2. Leave the name empty to use the model, or set a custom name (e.g. "Office") for shorter entity IDs | 1. Log in to the router's web UI and handle the CSRF token<br>2. Preempt the oldest session when the session limit is reached<br>3. Bind the device by serial number — the IP is only a connection parameter | 1. Two polling tiers: 5 s state / 30 s full<br>2. Re-read real state after every switch write to verify<br>3. All traffic stays on the LAN |

```mermaid
flowchart LR
    R["ZTE router<br/>Vue web API"] -->|"login · CSRF · preempt"| C["zte_client.py"]
    C -->|"5 s status · 30 s full"| D["DataUpdateCoordinator"]
    D --> S["57 sensors"]
    D --> W["15 switches"]
    D --> T["device trackers"]
    D --> B["1 button"]
    S --> HA["Home Assistant"]
    W --> HA
    T --> HA
    B --> HA
    style R fill:#e8f4fd,stroke:#41BDF5
    style C fill:#e8f4fd,stroke:#41BDF5
    style D fill:#e8f4fd,stroke:#41BDF5
    style HA fill:#e8f4fd,stroke:#41BDF5
```

> The protocol was reverse-engineered from the ZTE Vue web console's `?_type=...&_tag=...` endpoints — the same ones your browser and the ZTE app use. No cloud, no firmware changes.

**Details and caveats**

| Topic | Behaviour |
| :-- | :-- |
| **Admin session preemption** | ZTE routers allow very few concurrent admin sessions. When all are taken, the integration kicks the oldest session to log in — this may sign out a browser tab that is logged into the router. Use *Pause polling* if that is a problem. |
| **Switches submit the whole form** | Toggling any main Wi-Fi switch re-submits the complete Wi-Fi configuration (SSIDs, security, power, etc.). Do not edit Wi-Fi settings in the web console and in HA at the same time. |
| **`-1452` "page expired" is expected** | For radio-restarting changes this firmware writes the new configuration first and only then answers `-1452`, because restarting the radio invalidates the page session. The integration re-reads the real state and treats the change as successful when it took effect. |
| **Dual-band source of truth** | Dual-band sync and MLO are read from `dualband_lua` — the same endpoint the web console uses. `wifi_advancedssid_data` keeps a stale copy of those two flags, so it is ignored. |
| **MLO vs dual-band sync** | Mutually exclusive in firmware: enabling MLO turns dual-band sync off automatically (the web UI does the same). |
| **Compatibility network** | Master switch `ForceWiFi` and per-band `Enable` (AP3 / AP7) are independent; band switches report the effective state. See the switch table above. |
| **Reboot** | `POST ?_type=vueData&_tag=vue_derestart_data` with `IF_ACTION=Restart` — exactly what the web console sends. The router restarts immediately, so the HTTP reply is often cut off or never arrives; the integration confirms success by watching the router leave the network and only reports success once it is gone. |
| **Privacy** | All traffic stays on your LAN. The firmware offers no HTTPS, so the integration speaks plain HTTP — use it only on a trusted home network. Credentials are stored by Home Assistant only and are never sent anywhere else. |

<a id="supported-models"></a>
## 📊 Supported models

**✅ Verified** (firmware V1.0.0.4B8.8000, both Mesh master and slave)

| Model | Hardware model | Mesh slave | Mesh master |
| :-- | :-- | :--: | :--: |
| 问天 BE6800 Pro+ | ZXSLC SR7310 | ✅ | ✅ |
| 晴天 BE5100 Pro+ | ZXSLC SR7115 | ✅ | ✅ |
| 巡天 BE5100 Pro+ | ZXSLC SR7110 | ✅ | ✅ |

**🧪 Expected to work, unverified**: 问天 BE7200 MAX · 问天 BE7200 Pro+ · 晴天 BE5100 · 巡天 BE5100 · 巡天 BE3600 Pro · 巡天 BE3600 Pro 青云版 · AX5400 Pro+ · 巡天 AX3000 Pro+ · 巡天 AX3000 · 晴天 AX3000

> Rule of thumb: any router whose admin page is Vue-based and whose API looks like `?_type=vueData|hiddenData|vuejsonData&_tag=...` should work (most Wi-Fi 6 / Wi-Fi 7 models from 2022 onward). Some features degrade gracefully — for example the MU-MIMO switch is created only when the router exposes the Wi-Fi 7 special-features endpoint. **Tested a model? Please [open an issue](https://github.com/MarcPolaris/ZTE-Smart-Router/issues) with the model name so the table can grow.**

<a id="installation"></a>
## 📦 Installation

**Requirements**: Home Assistant ≥ 2025.10

**Marketplace (recommended, 2026.11 and newer)**

Home Assistant 2026.11 replaced HACS with the built-in **Marketplace**. This repository is not in the default catalog, so add it by link:

1. **Settings → Marketplace → Add from link** (top right).
2. Paste `https://github.com/MarcPolaris/ZTE-Smart-Router`, content type **Integration**.
3. Open the repository page and select **Install**.
4. If a restart is required, restart from **Repairs**, then add the integration under **Settings → Devices & services**.

Already on HACS? Nothing to do — HACS content and custom repositories migrate automatically when upgrading to 2026.11 or newer.

<details>
<summary>Home Assistant 2026.10 and older (HACS)</summary>

1. HACS → top-right ⋮ → **Custom repositories** → add `https://github.com/MarcPolaris/ZTE-Smart-Router`, category **Integration**.
2. Search for **ZTE Smart Router** and install it.
3. Restart Home Assistant.

</details>

**Manual**: copy `custom_components/zte_smart_router` into your HA `config/custom_components/` directory and restart. A manual install gets no update notifications.

> **Upgrading from an older version (breaking change)**: the integration identifier is now `zte_smart_router`. Existing config entries and entities **do not migrate** — remove the old integration, re-add your routers, and re-point any automations, areas and device names that reference old entities:
> - Withdrawn old v2.0.0 / v2.0.1 (integration "ZTE Home Router", domain `zte_home_router`): manual installs must also delete `custom_components/zte_home_router` first, so the two integrations don't poll at once and preempt the admin session
> - v1.x or earlier (domain `zte_router_hass`): manual installs delete `custom_components/zte_router_hass`
>
> Upgrading within the current v2.0.x needs no changes beyond a restart. Log entries use the `zte_smart_router` tag.

<a id="configuration"></a>
## ⚙️ Configuration

**Add integration**: Settings → Devices & services → Add integration → ZTE Smart Router

| Option | Default | Description |
| :-- | :-- | :-- |
| Host | `192.168.2.1` | Router IP address |
| Username | `admin` | Web console username |
| Password | `admin` | Web console password |
| Name | *model* | Leave empty to show only the model; a custom name (e.g. "Office") keeps entity IDs short |

**Entry three-dot menu → Reconfigure**: if a router's IP changes (a different main router or a new subnet), update the address here — and the credentials too if needed. The serial number of the router at the new address is verified before saving, so entities, history and automations stay attached to the same device.

After setup, open **Configure** on the integration to tune polling:

| Option | Default | Range | What it refreshes |
| :-- | :-- | :-- | :-- |
| Status interval | 5 s | 3–600 s | Wi-Fi, WAN, MU-MIMO, client details (live rate / IPv6) |
| Full interval | 30 s | — | Device list, Mesh topology, LED / auto-restart, Mesh roaming thresholds, DMZ / DDNS / QoS / NTP status |

> All entities hang off one device (unique ID = router serial number). The integration ships its own brand icon, so the device card shows the ZTE logo.

<a id="entities"></a>
## 🔍 Entities

**Switches (15)**

| Switch | Description |
| :-- | :-- |
| Wi-Fi dual-band sync / MLO aggregation | Merge bands or Wi-Fi 7 multi-link operation — mutually exclusive |
| 2.4GHz / 5GHz Wi-Fi | Main radio switches |
| Hide 2.4GHz / 5GHz SSID | |
| Guest 2.4GHz / 5GHz Wi-Fi | |
| Wi-Fi 5 compatibility network (master + per-band) | Master and per-band switches are independent |
| MU-MIMO | Created only when the router exposes the Wi-Fi 7 special-features endpoint |
| LED indicator / UPnP | Instant switches; no other router settings are touched |
| Pause polling | Local-only switch that stops all polling; entities freeze at their last state |

> **How the compatibility network behaves.** The router page has one master switch and two band switches, all independent. A firmware quirk: after the master switch is off, the band switches stay "on" internally (the SSIDs simply aren't broadcast), and turning the master back on restores them. To avoid a misleading "master off, bands still on" state, the two band switches in Home Assistant show the effective state (`master on AND band on`): with the master off they read *off*, and turning a band on automatically turns the master on. Turning the master on while both bands are off turns both bands on.

**Sensors (57)**

| Group | Entities |
| :-- | :-- |
| **System** | Uptime · Working mode · Mesh status · LED indicator · Auto restart · Connected devices · Access devices total |
| **WAN** | Connection status · Connection type · IP / gateway / MAC / DNS · Uptime · Dual WAN · IPv6 status and address · **Live up / down rate** · **Negotiated speed** |
| **Wi-Fi main** | 2.4 / 5GHz SSID + status + channel + max rate · Band preference |
| **Guest Wi-Fi** | Guest 2.4 / 5GHz SSID + status |
| **Compatibility network** | Wi-Fi 5 compat 2.4 / 5GHz SSID |
| **Schedule** | Wi-Fi schedule · Wi-Fi schedule window (read-only) |
| **Traffic totals** | Total received · Total sent |
| **Mesh roaming** | Roaming threshold 2.4 / 5GHz (dBm) · Legacy device roaming |
| **Network services** | DMZ host · DDNS status · Smart QoS · Port forwarding rules · Parental control devices |
| **Diagnostic** | Model · Firmware / hardware version · Manufacturer · Serial number · Firmware release date · NTP sync · Router local time |

> The firmware only provides `vue_internet_advanced_rftimer_data` (hiddenData) for the Wi-Fi schedule, so it is currently a **read-only sensor**. Wi-Fi repeater (`wlan_link_data`) and Preamble Puncturing have no usable write endpoint in the tested firmware, so no switches are created for them.

**Button (1)**: reboot the router (success is confirmed by the router leaving the network).

**Device tracker (one per client)**: `home` / `not_home`, with attributes including MAC, IP, hostname, link type, band, RSSI, guest flag, upstream Mesh node, up/down traffic, app alias, IPv6 and live rate.

- **Display-name priority**: router alias > app alias > self-reported hostname; when a poll returns no name, the last meaningful name is kept instead of degrading to `unknown`.
- **Mesh networks**: trackers are created only by the master router and are not duplicated on slave nodes; upstream Mesh nodes are identified.
- Trackers are enabled by default, so newly connected devices show up immediately.

<a id="automation-examples"></a>
## 🤖 Automation examples

Turn guest Wi-Fi off at night and back on in the morning:

```yaml
automation:
  - alias: "Router: guest Wi-Fi off at night"
    triggers:
      - trigger: time
        at: "23:30:00"
    actions:
      - action: switch.turn_off
        target:
          entity_id: switch.guest_wifi_2g
```

Notify when the number of connected clients jumps:

```yaml
automation:
  - alias: "Router: too many connected clients"
    triggers:
      - trigger: numeric_state
        entity_id: sensor.connected_devices
        above: 20
    actions:
      - action: notify.persistent_notification
        data:
          message: >-
            There are {{ states('sensor.connected_devices') }}
            clients connected to the router.
```

Free the admin session before opening the router web UI:

```yaml
script:
  router_maintenance:
    alias: "Router: pause polling for 10 minutes"
    sequence:
      - action: switch.turn_on
        target:
          entity_id: switch.pause_tracker
      - delay: "00:10:00"
      - action: switch.turn_off
        target:
          entity_id: switch.pause_tracker
```

> Entity IDs depend on your device name — check **Developer Tools → States** for the exact values.

<a id="troubleshooting"></a>
## 🩺 Troubleshooting

Logs use the `custom_components.zte_smart_router` prefix. To enable debug logging:

```yaml
logger:
  logs:
    custom_components.zte_smart_router: debug
```

| Symptom | Cause | Fix |
| :-- | :-- | :-- |
| Entities intermittently show *unavailable* | A poll round failed (session taken by the router UI or the app) | Raise the status interval to 10–30 s, or turn on *Pause polling* while using the web console |
| A switch action fails with `-1452` | Session/page expired, or the radio restart invalidated it after a write | Retry once (the integration verifies by re-reading state); if it persists, pause polling first |
| A browser tab keeps getting logged out of the router | Admin session preemption | Turn on *Pause polling* before opening the router UI |
| Wi-Fi settings revert unexpectedly | Two writers: HA and the web console | Edit Wi-Fi only from one place at a time |
| MU-MIMO switch missing | Router does not expose the Wi-Fi 7 special-features endpoint | Expected; not every model has it |
| Some offline devices show `unknown` | The device never reported a hostname and no alias was set | Shows the name automatically once online; set an alias on the router or in the app to pin it |

<details>
<summary>Protocol notes (for developers)</summary>

1. `GET /?_type=loginsceneData&_tag=login_token_json` → obtain `logintoken` + `_sessionToken`.
2. `POST /?_type=loginData&_tag=login_entry` with `Password = sha256(password + logintoken)`.
3. If `loginErrType == e_exceed_max_user_preempt`, perform preempt login.
4. Each response may rotate the CSRF token via the `X_XSRF_TOKEN` header; writes must carry the latest token or the router answers `-1452`.
5. Data endpoints: `?_type=vueData|hiddenData|vuejsonData&_tag=<tag>`, returning XML or JSON.
6. Wi-Fi passwords use AES + RSA; config writes go through the UI channel `wiazrdAuthor_data` (spelled that way in the frontend).

</details>

<a id="docs-and-updates"></a>
## 📚 Docs and updates

- [CHANGELOG](CHANGELOG.md)
- Marketplace / HACS creates an update entity for this repository: new versions appear under **Settings → Update** with release notes. Restart Home Assistant after updating.
- To uninstall: open the repository page in Marketplace, three-dot menu (top right) → **Uninstall**. If the integration is still configured, delete the entry under **Settings → Devices & services** first, or choose "Delete and uninstall".

<a id="feedback"></a>
## 💬 Feedback

- 🐛 **Bugs / new models**: [open an issue](https://github.com/MarcPolaris/ZTE-Smart-Router/issues)
- ⭐ **Like it**: give it a Star so more people find it

<a id="credits-and-disclaimer"></a>
## 🙏 Credits & disclaimer

- Inspired by [juacas/zte_tracker](https://github.com/juacas/zte_tracker) (device tracking for ZTE routers). This project started when I wanted Wi-Fi control and WAN monitoring on top of tracking.
- Thanks to [jero7me](https://github.com/jero7me) and everyone who reported tested models in [issues](https://github.com/MarcPolaris/ZTE-Smart-Router/issues) — the supported-model table is built from your reports.
- 5G CPE owners: see [Kajkac/ZTE-MC-Home-assistant-repo](https://github.com/Kajkac/ZTE-MC-Home-assistant-repo).
- Unofficial and not affiliated with or endorsed by ZTE; trademarks belong to their respective owners. No official support is provided.
- The protocol is undocumented and may break after a firmware update. Admin session preemption can sign out other sessions, and writing settings from HA and the web console at the same time can overwrite each other — keep a configuration backup and use at your own risk.

---

<p align="center"><sub>If this project helps you, please give it a ⭐ Star</sub></p>

<p align="center"><a href="#zte-smart-router">⬆ Back to top</a></p>
