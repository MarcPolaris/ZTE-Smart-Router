<div align="center">

<a id="中兴智能路由器"></a>
# 中兴智能路由器

**Home Assistant 的中兴路由器深度集成**  
局域网直连 · 无云依赖 · 无 MQTT · 无需改固件

[![Release](https://img.shields.io/github/v/release/MarcPolaris/ZTE-Smart-Router?style=for-the-badge&logo=github&color=41BDF5)](https://github.com/MarcPolaris/ZTE-Smart-Router/releases)
[![License](https://img.shields.io/badge/license-MIT-blue?style=for-the-badge)](LICENSE)
[![Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5?style=for-the-badge)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=MarcPolaris&repository=ZTE-Smart-Router&category=integration)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2025.10%2B-41BDF5.svg?style=for-the-badge)](https://www.home-assistant.io/)
[![Stars](https://img.shields.io/github/stars/MarcPolaris/ZTE-Smart-Router?style=for-the-badge&color=FFD700)](https://github.com/MarcPolaris/ZTE-Smart-Router/stargazers)

[![架构-局域网直连](https://img.shields.io/badge/架构-局域网直连-success?style=flat-square)](#架构)
[![15开关-57传感器](https://img.shields.io/badge/实体-15%20开关%20·%2057%20传感器-41BDF5?style=flat-square)](#实体清单)
[![Mesh-主从机](https://img.shields.io/badge/Mesh-主机%20%2B%20从机-7B68EE?style=flat-square)](#适用范围与支持机型)
[![中/EN](https://img.shields.io/badge/语言-简体中文%20%2F%20English-D29922?style=flat-square)](README.en.md)
[![中国大陆](https://img.shields.io/badge/适用地区-中国大陆-D73A4A?style=flat-square)](#适用范围与支持机型)

[快速开始](#快速开始) · [功能特点](#功能特点) · [工作原理](#工作原理) · [支持机型](#适用范围与支持机型) · [安装](#安装) · [集成选项](#集成选项) · [实体清单](#实体清单) · [自动化示例](#自动化示例) · [日志与排查](#日志与排查) · [反馈](#反馈与交流)

**简体中文** | [English](README.en.md)

</div>

> **适用范围**：本集成面向中兴**家用 Wi-Fi 路由器**，走路由器自带 Web 管理界面，全程只在家庭局域网内通信。已实测机型见下方表格，其他机型需自行测试。

---

<a id="快速开始"></a>
## 🚀 快速开始

三步接入：**添加仓库 → 安装集成 → 添加设备**

1. **添加仓库**：设置 → Marketplace → 右上角「从链接添加」→ 粘贴 `https://github.com/MarcPolaris/ZTE-Smart-Router`，内容类型选「集成」。
2. **安装**：打开仓库页面点 **安装**；若提示重启，从「修复」里重启 Home Assistant。
3. **添加集成**：设置 → 设备与服务 → 添加集成 → 搜索 **ZTE Smart Router** → 填入路由器地址、账号和密码。

[![在 Marketplace 中打开此仓库](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=MarcPolaris&repository=ZTE-Smart-Router&category=integration)

<a id="功能特点"></a>
## ✨ 功能特点

| 能力 | 说明 |
| :-- | :-- |
| 📍 **靠谱的在网状态** | 每个终端一个跟踪实体，显示名优先用你在路由器 / 中兴智慧生活 App 里设置的备注名，离线也不丢；属性含 IP、主机名、接入方式、频段、RSSI、上级 Mesh 节点和实时流量。 |
| 🎛 **完整的 Wi-Fi 控制** | 双频合一、MLO、分频开关、隐藏 SSID、访客网络，以及 Wi-Fi 5 兼容网络（总开关 + 分频）。 |
| 💡 **指示灯与 UPnP** | 指示灯即时点亮 / 熄灭；UPnP 总开关一键启停，都不动路由器上原有的定时和其它设置。 |
| ⚡ **两档轮询** | Wi-Fi / WAN 状态 5 秒一次，设备列表与拓扑 30 秒一次，都可调。 |
| 🔕 **随时零打扰** | *暂停轮询* 是纯本地开关，打开后完全停止访问路由器，不和你自己的浏览器抢管理会话。 |
| 🔄 **IP 变了不用重加** | 换主路由或改了网段后，条目三点菜单里点 *重新配置* 改地址即可，实体、历史记录和自动化都保留。 |
| 🌐 **Mesh 组网** | 接入设备跟踪实体由主路由统一创建，从属路由不重复建；支持识别上级 Mesh 节点。 |
| 🌍 **多语言** | 简体中文、English。 |

**实体平台**：sensor · switch · button · device_tracker

<a id="工作原理"></a>
<a id="架构"></a>
## 🔌 工作原理

| 配置 | 连接 | 运行 |
| :-- | :-- | :-- |
| 1. 填写主机地址、账号、密码<br>2. 设备名留空则自动用型号，也可自填（如「工作室」）让实体 ID 更短 | 1. 登录路由器 Web 界面，处理 CSRF token<br>2. 会话占满时自动抢占最旧会话<br>3. 用序列号绑定设备，IP 只是连接参数 | 1. 状态 5 秒 / 全量 30 秒两档轮询<br>2. 开关写入后回读真实状态校验<br>3. 所有通信只走局域网 |

```mermaid
flowchart LR
    R["中兴路由器<br/>Vue Web 接口"] -->|"登录 · CSRF · 抢占"| C["zte_client.py"]
    C -->|"5 秒状态 · 30 秒全量"| D["DataUpdateCoordinator"]
    D --> S["57 个传感器"]
    D --> W["15 个开关"]
    D --> T["设备跟踪实体"]
    D --> B["1 个按钮"]
    S --> HA["Home Assistant"]
    W --> HA
    T --> HA
    B --> HA
    style R fill:#e8f4fd,stroke:#41BDF5
    style C fill:#e8f4fd,stroke:#41BDF5
    style D fill:#e8f4fd,stroke:#41BDF5
    style HA fill:#e8f4fd,stroke:#41BDF5
```

> 协议逆向自中兴 Vue Web 管理界面的 `?_type=...&_tag=...` 接口——和你的浏览器、中兴 App 用的是同一批接口，不需要上云、不改固件。

**注意事项细节**

| 主题 | 说明 |
| :-- | :-- |
| **管理员会话抢占** | 中兴路由器允许的并发管理会话很少。会话占满时，集成会自动**踢掉最旧的会话**完成登录——这可能导致已登录路由器的浏览器标签页被登出。介意就用*暂停轮询*。 |
| **开关会提交完整表单** | 切换任意主 Wi-Fi 开关都会重新提交整个 Wi-Fi 配置（SSID、加密、功率等）。请勿同时在 Web 界面和 HA 里改 Wi-Fi 设置。 |
| **`-1452`「页面过期」是正常的** | 对射频重启类变更，该固件**先写入新配置、再返回 `-1452`**（射频重启让页面会话失效）。集成因此会回读真实状态，只要生效就判定为成功。 |
| **双频合一的权威数据源** | 双频合一与 MLO 读的是 `dualband_lua`——Web 界面同款接口。`wifi_advancedssid_data` 里同名字段是过期副本，直接忽略。 |
| **MLO 与双频合一互斥** | 固件行为：打开 MLO 会自动关闭双频合一（Web 界面同样如此）。 |
| **兼容网络** | 总开关 `ForceWiFi` 与分频 `Enable`（AP3 / AP7）相互独立，分频开关显示生效状态，详见上方开关表。 |
| **重启** | `POST ?_type=vueData&_tag=vue_derestart_data`，`IF_ACTION=Restart`——与 Web 界面完全同一调用。路由器会立刻重启，HTTP 响应经常被截断或根本收不到，因此集成以「路由器从网络上消失」作为成功判据，只有确认掉线才返回成功。 |
| **隐私** | 所有通信仅发生在局域网内。固件不提供 HTTPS，集成走 HTTP 明文，因此建议只在可信托管的家庭网络里使用。凭据只由 Home Assistant 存储，不会发送到任何其他地方。 |

<a id="适用范围与支持机型"></a>
## 📊 支持机型

**✅ 已实测**（实测角色见下表，未标注的角色暂未验证）

| 机型 | 型号 | Mesh 从机 | Mesh 主机 |
| :-- | :-- | :--: | :--: |
| 问天 BE6800 Pro+ | ZXSLC SR7310 | ✅ | ✅ |
| 晴天 BE5100 Pro+ | ZXSLC SR7115 | ✅ | ✅ |
| 巡天 BE5100 Pro+ | ZXSLC SR7110 | ✅ | ✅ |
| 星云晴天 3000M | ZXSLC SR1001 | 未测 | ✅ |
| 巡天 AX3000 | ZXHN E2631 | ✅ | 未测 |

**🧪 理论支持，待验证**：问天 BE7200 MAX · 问天 BE7200 Pro+ · 晴天 BE5100 · 巡天 BE5100 · 巡天 BE3600 Pro · 巡天 BE3600 Pro 青云版 · AX5400 Pro+ · 巡天 AX3000 Pro+ · 晴天 AX3000

> 判断标准：管理页面是 Vue 架构、接口形如 `?_type=vueData|hiddenData|vuejsonData&_tag=...`，基本都能用（2022 年后的 Wi-Fi 6 / Wi-Fi 7 机型大多如此）。部分功能会按机型自动降级，例如 MU-MIMO 开关只在路由器提供 Wi-Fi 7 高级特性接口时才创建。**测过能用欢迎[提 issue](https://github.com/MarcPolaris/ZTE-Smart-Router/issues) 告诉我型号，我把表补上。**

<a id="安装"></a>
## 📦 安装

**环境要求**：Home Assistant ≥ 2025.10

**Marketplace（推荐，2026.11 及更新）**

Home Assistant 2026.11 起，HACS 已被内置的 **Marketplace（应用市场）** 取代。本仓库不在默认目录中，需要按链接添加：

1. **设置 → Marketplace → 右上角「从链接添加」**。
2. 粘贴 `https://github.com/MarcPolaris/ZTE-Smart-Router`，内容类型选「集成」。
3. 打开仓库页面，点 **安装**。
4. 若提示需要重启，从「修复」里重启，再到 **设置 → 设备与服务** 添加集成。

从 HACS 升级过来的用户无需操作——升级到 2026.11 或更新版本时，已安装内容和自定义仓库会自动迁移。

<details>
<summary>Home Assistant 2026.10 及更早（HACS）</summary>

1. HACS → 右上角 ⋮ → **自定义存储库** → 添加 `https://github.com/MarcPolaris/ZTE-Smart-Router`，类别选**集成**。
2. 搜索 **ZTE Smart Router** 并安装。
3. 重启 Home Assistant。

</details>

**手动安装**：将 `custom_components/zte_smart_router` 复制到 HA 的 `config/custom_components/` 目录并重启。手动安装不会收到更新通知。

> **从旧版升级（破坏性变更）**：集成标识已改为 `zte_smart_router`。从以下版本升级时，旧配置条目和实体**不会自动迁移**，需删除旧集成后重新添加路由器，并把引用旧实体的自动化、区域、设备名重新指向：
> - 已撤销的旧 v2.0.0 / v2.0.1（集成名「ZTE Home Router」，domain `zte_home_router`）：手动安装还要先删 `custom_components/zte_home_router`，避免新旧两套同时轮询抢管理会话
> - v1.x 及更早（domain `zte_router_hass`）：手动安装删 `custom_components/zte_router_hass`
>
> 从本仓库现行 v2.0.x 升级无破坏性变更，重启即可。日志标签统一为 `zte_smart_router`。

<a id="集成选项"></a>
## ⚙️ 集成选项

**添加集成**：设置 → 设备与服务 → 添加集成 → ZTE Smart Router

| 配置项 | 默认值 | 说明 |
| :-- | :-- | :-- |
| 主机地址 | `192.168.2.1` | 路由器 IP |
| 用户名 | `admin` | Web 管理用户名 |
| 密码 | `admin` | Web 管理密码 |
| 设备名称 | *型号* | 留空只显示型号；自定义名称（如「工作室」）可让实体 ID 更短 |

**条目三点菜单 → 重新配置**：路由器 IP 变了（换主路由、调网段）时在这里改地址，需要时连同账号密码一起改。集成会核对新地址上路由器的序列号，确认还是同一台才保存，实体、历史记录和自动化都保留。

进入 **设置 → 设备与服务 → ZTE Smart Router → 配置** 可调整轮询：

| 选项 | 默认值 | 范围 | 刷新内容 |
| :-- | :-- | :-- | :-- |
| 状态刷新间隔 | 5 秒 | 3–600 秒 | Wi-Fi、WAN、MU-MIMO、终端详情（实时速率 / IPv6） |
| 完整刷新间隔 | 30 秒 | — | 设备列表、Mesh 拓扑、指示灯 / 自动重启、Mesh 漫游阈值、DMZ / DDNS / QoS / NTP 状态 |

> 所有实体都挂在同一个设备下（唯一 ID = 路由器序列号），集成自带品牌图标，设备卡片显示 ZTE 标志。

<a id="实体清单"></a>
## 🔍 实体清单

**开关（15 个）**

| 开关 | 说明 |
| :-- | :-- |
| Wi-Fi 双频合一 / 频段聚合 (MLO) | 双频合并或 Wi-Fi 7 多链路聚合，二者**互斥** |
| 2.4GHz / 5GHz Wi-Fi | 主网络射频开关 |
| 隐藏 2.4GHz / 5GHz SSID | |
| 访客 2.4GHz / 5GHz Wi-Fi | |
| Wi-Fi 5 兼容网络（总开关 + 分频） | 总开关与分频相互独立 |
| MU-MIMO | 仅当路由器提供 Wi-Fi 7 高级特性接口时创建 |
| 指示灯 / UPnP | 即时开关，不改路由器上其它设置 |
| 暂停轮询 | 纯本地开关，停止全部轮询，实体保持最后状态 |

**传感器（57 个）**

| 分组 | 实体 |
| :-- | :-- |
| **系统** | 运行时间 · 工作模式 · Mesh 组网 · 指示灯 · 自动重启 · 连接设备数 · 接入设备总数 |
| **WAN** | 连接状态 · 连接类型 · IP / 网关 / MAC / DNS · 连接时长 · 双 WAN · IPv6 状态与地址 · **实时上下行速率** · **协商速率** |
| **主 Wi-Fi** | 2.4 / 5GHz SSID + 状态 + 信道 + 理论速率 · Wi-Fi 频段优选 |
| **访客 Wi-Fi** | 访客 2.4 / 5GHz SSID + 状态 |
| **兼容网络** | Wi-Fi 5 兼容网络 2.4 / 5GHz 名称 |
| **定时** | Wi-Fi 定时关闭 · 定时关闭时段（只读） |
| **流量统计** | 总接收 / 发送流量 |
| **Mesh 漫游** | 漫游阈值 2.4 / 5GHz（dBm）· 老旧设备漫游 |
| **网络服务** | DMZ 主机 · DDNS 状态 · 智能 QoS · 端口转发规则数 · 家长控制设备数 |
| **诊断** | 设备型号 · 软件 / 硬件版本 · 制造商 · 序列号 · 固件发布日期 · NTP 同步 · 路由器本地时间 |

**按钮（1 个）**：重启路由器（以「路由器从网络上消失」作为成功判据）。

**设备跟踪（每个终端一个）**：`在家` / `离家`，属性含 MAC、IP、主机名、接入方式、频段、RSSI、是否访客、上级 Mesh 节点、上下行流量，以及 App 备注名、IPv6、实时速率等。显示名优先级：路由器备注名 > App 备注 > 设备自报主机名，取不到时沿用最近一次有效名称。

<a id="自动化示例"></a>
## 🤖 自动化示例

夜里关访客 Wi-Fi，早上再开：

```yaml
automation:
  - alias: "路由器：夜间关闭访客 Wi-Fi"
    triggers:
      - trigger: time
        at: "23:30:00"
    actions:
      - action: switch.turn_off
        target:
          entity_id: switch.guest_wifi_2g
```

连网设备数异常时提醒（有新设备涌入）：

```yaml
automation:
  - alias: "路由器：连接设备数过多"
    triggers:
      - trigger: numeric_state
        entity_id: sensor.connected_devices
        above: 20
    actions:
      - action: notify.persistent_notification
        data:
          message: >-
            当前有 {{ states('sensor.connected_devices') }}
            台设备连接路由器。
```

打开路由器 Web 界面之前先让出管理会话：

```yaml
script:
  router_maintenance:
    alias: "路由器：暂停轮询 10 分钟"
    sequence:
      - action: switch.turn_on
        target:
          entity_id: switch.pause_tracker
      - delay: "00:10:00"
      - action: switch.turn_off
        target:
          entity_id: switch.pause_tracker
```

> 实体 ID 取决于你的设备名称，请到 **开发者工具 → 状态** 里核对真实值。

<a id="日志与排查"></a>
## 🩺 日志与排查

日志统一带 `custom_components.zte_smart_router` 前缀。排查时开启调试日志：

```yaml
logger:
  logs:
    custom_components.zte_smart_router: debug
```

| 现象 | 原因 | 处理 |
| :-- | :-- | :-- |
| 实体偶尔显示*不可用* | 某一轮轮询失败（会话被 Web 界面或手机 App 占用） | 把状态刷新间隔调到 10–30 秒，或用网页端时打开*暂停轮询* |
| 开关操作报 `-1452` | 会话 / 页面过期，或射频重启让写操作后失效 | 重试一次即可（集成会回读校验）；持续失败先暂停轮询 |
| 浏览器里的管理页面总被登出 | 管理员会话抢占 | 打开路由器界面前先打开*暂停轮询* |
| Wi-Fi 设置会被改回去 | HA 和 Web 界面两个写入方 | 同一时间只在一个地方改 Wi-Fi |
| 没有 MU-MIMO 开关 | 路由器未提供 Wi-Fi 7 高级特性接口 | 属正常情况 |
| 部分离线设备显示 `unknown` | 设备没上报主机名且没设过备注名 | 上线后自动显示；在路由器或 App 里设备注名即可固定 |

<details>
<summary>协议要点（供开发者参考）</summary>

1. `GET /?_type=loginsceneData&_tag=login_token_json` → 获取 `logintoken` + `_sessionToken`。
2. `POST /?_type=loginData&_tag=login_entry`，`Password = sha256(密码 + logintoken)`。
3. 返回 `loginErrType == e_exceed_max_user_preempt` 时执行抢占登录。
4. 每个响应的 `X_XSRF_TOKEN` 头轮换 CSRF token，写操作必须携带最新 token，否则返回 `-1452`。
5. 数据接口：`?_type=vueData|hiddenData|vuejsonData&_tag=<tag>`，返回 XML 或 JSON。
6. Wi-Fi 密码读写走 AES + RSA；配置写入走 UI 提交通道 `wiazrdAuthor_data`（前端拼写如此）。

</details>

<a id="文档与更新"></a>
## 📚 文档与更新

- [更新日志 CHANGELOG](CHANGELOG.md)
- Marketplace / HACS 会为本仓库创建一个 update 实体，新版本出现在 **设置 → 更新** 中并附带发布说明；更新集成后需重启 Home Assistant 生效。
- 卸载：Marketplace 打开仓库页面，右上角三点菜单 → **卸载**；若集成仍在配置中，先在 **设置 → 设备与服务** 删除条目，或直接选「删除并卸载」。

<a id="反馈与交流"></a>
## 💬 反馈与交流

- 🐛 **Bug / 新机型适配**：[提交 Issue](https://github.com/MarcPolaris/ZTE-Smart-Router/issues)
- ⭐ **觉得好用**：点一个 Star，让更多人发现这个项目

<a id="致谢与免责"></a>
## 🙏 致谢与免责

- 灵感来自 [juacas/zte_tracker](https://github.com/juacas/zte_tracker)（中兴路由器设备跟踪）。本项目最初只是想在其基础上补上 Wi-Fi 控制与 WAN 监控。
- 感谢所有在 issue 里反馈实测机型的朋友——支持机型表就是靠大家补起来的。
- 本项目为非官方项目，与中兴通讯无关，也未获其背书；商标归各自所有者所有，不提供官方支持。
- 协议未公开，固件升级后可能失效；管理员会话抢占可能导致其他登录掉线，HA 与 Web 界面同时改设置也可能互相覆盖。请自行备份路由器配置，使用风险自负。

---

<p align="center"><sub>如果这个项目对你有帮助，欢迎点一个 ⭐ Star</sub></p>

<p align="center"><a href="#中兴智能路由器">⬆ 回到顶部</a></p>
