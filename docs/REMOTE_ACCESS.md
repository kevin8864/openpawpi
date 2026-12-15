# 🌐 Remote Access Guide: Mobile Web Chat, Tailscale & Custom Private Domain

Control your **OpenPawPi** robot dog by text, snap live photos, and check battery status from **anywhere in the world** — with **zero port forwarding**, **zero cloud relay servers**, and **zero extra API tokens**.

---

## 1. Built-in Mobile PWA Web Chat (`:8090`)

When `openpawpi.service` is running, a lightweight, bilingual (**EN / 中文**) mobile web chat automatically starts on port `8090`:
- **Same Wi-Fi / Hotspot**: `http://raspberrypi.local:8090/`
- **Features**:
  - Direct text chat with your dog's shared AI brain & memory
  - 1-tap quick actions (`📷 Photo`, `📸 Look Up`, `🧍 Stand`, `🪑 Sit`, `😴 Nap`, `🐾 Walk`, `👤 Who am I`, `🔋 Status`)
  - Silent text mode (`🔇 Silent`) or speak-aloud toggle (`🔊 Speak`)
  - Add to iPhone/Android Home Screen (**PWA**) for a native-app feel

---

## 2. Access Anywhere via Tailscale (Recommended — 30 Seconds)

Hotel Wi-Fi and corporate networks often enable **AP Isolation** (blocking `.local` discovery). Installing **Tailscale** on Raspberry Pi 5 (~30 MB RAM, <0.5% CPU) gives you encrypted private access from anywhere on 5G/Wi-Fi.

### Step 1: Install & Join Tailscale on Pi 5
```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up --hostname=puppypi
```
Open the printed authentication URL to join your personal Tailscale tailnet.

### Step 2: Enable Free Automatic HTTPS (No Port Number Needed!)
```bash
sudo tailscale serve --bg 8090
```
Once enabled in your Tailscale Admin Console, you can open your dog's chat UI with automatic HTTPS at:
```text
https://puppypi.<your-tailnet>.ts.net/
```
*(Or via MagicDNS short name: `http://puppypi:8090/`)*

---

## 3. Optional: Map a Memorable Private Subdomain (e.g. `dog.yourdomain.com`)

Want an easy-to-remember custom domain that **ONLY your own Tailscale devices can reach**?

1. Get your Pi 5's private Tailscale IP (`100.x.x.x`):
   ```bash
   tailscale ip -4
   ```
2. In your DNS provider (e.g., **Cloudflare DNS**), add an **A record**:
   - **Name**: `dog` (creates `dog.yourdomain.com`)
   - **IPv4 address**: `100.x.x.x` (your Pi 5's Tailscale IP)
   - **Proxy status**: **DNS Only (Grey Cloud)** — *required because public proxies cannot route to private `100.64.0.0/10` IPs*.
3. **Security Guarantee**: `100.64.0.0/10` is a private CGNAT range that is **completely unroutable on the public internet**. Nobody outside your personal Tailscale account can connect to `dog.yourdomain.com`.
4. **Hotel / Hotspot DNS Tip**: Some mobile hotspots or hotel routers block private IP DNS replies (DNS Rebind Protection). In **Tailscale Admin Console → DNS → Global nameservers**, add **Cloudflare (`1.1.1.1`)** and enable **Override DNS servers** (Tailscale MagicDNS keeps working alongside it!).

---

## 4. Multi-Wi-Fi Auto-Failover on PuppyPi (Home + Hotspot + AP Fallback)

Hiwonder's factory `wifi.service` (`/home/pi/hiwonder-toolbox/wifi.py`) only reads a single SSID from `/etc/wifi/wifi_conf.py` on boot and forces AP mode if it is not found — overriding Linux's built-in multi-network switching.

To make your robot automatically connect to **Home Wi-Fi at home**, **Phone Hotspot when traveling**, and **AP fallback only if neither exists**:

```bash
# 1. Disable single-SSID factory override (reversible anytime with `enable`)
sudo systemctl disable --now wifi.service

# 2. Add Home Wi-Fi (priority 20) & Phone Hotspot (priority 15) to NetworkManager
sudo nmcli connection add type wifi ifname wlan0 con-name "YourHomeWiFi" \
  ssid "YourHomeWiFi" wifi-sec.key-mgmt wpa-psk wifi-sec.psk "YOUR_HOME_PASSWORD" \
  connection.autoconnect yes connection.autoconnect-priority 20

sudo nmcli connection add type wifi ifname wlan0 con-name "YourPhoneHotspot" \
  ssid "YourPhoneHotspot" wifi-sec.key-mgmt wpa-psk wifi-sec.psk "YOUR_HOTSPOT_PASSWORD" \
  connection.autoconnect yes connection.autoconnect-priority 15

# 3. Keep built-in HW-XXXXXXXX hotspot as lowest-priority emergency fallback (priority 1)
sudo nmcli connection modify "HW-XXXXXXXX" connection.autoconnect yes connection.autoconnect-priority 1
```
*(iPhone tip: enable **Settings → Personal Hotspot → Maximize Compatibility** for reliable 2.4GHz discovery on Raspberry Pi.)*

---

# 🌐 远程访问指南：手机网页聊天、Tailscale 与私有自定义域名

无需公网 IP、无需端口转发、零额外 Token，让你在**全球任何地方**都能用手机发文字遥控 OpenPawPi 机器狗、实时拍客厅照片、查电量。

1. **同局域网 / 手机热点直连**：打开 `http://raspberrypi.local:8090/`（支持右上角一键切换 **中 / EN**，可添加到手机主屏幕）。
2. **装 Tailscale 跨网直连（树莓派 5 仅占 ~30MB 内存）**：
   - 运行 `curl -fsSL https://tailscale.com/install.sh | sh && sudo tailscale up --hostname=puppypi`
   - 开启免费 HTTPS 免端口访问：`sudo tailscale serve --bg 8090` → 访问 `https://puppypi.<你的tailnet>.ts.net/`
3. **绑定好记的私有子域名（如 `dog.yourdomain.com`）**：
   - 在 Cloudflare DNS 添加一条 **DNS Only（灰云）** 的 `A` 记录：`dog` → 树莓派的 Tailscale IP（`100.x.x.x`）。
   - 该网段在公网不可路由，**只有登录了你个人 Tailscale 的设备才能访问，外人完全连不上**。
   - 若遇到手机热点/酒店 DNS 拦截，在 Tailscale 后台 `DNS → Global nameservers` 添加 `1.1.1.1` 并开启 `Override DNS servers` 即可秒通（MagicDNS 依然正常可用）。
4. **PuppyPi 多 Wi-Fi 自动切换（家里 Wi-Fi + 手机热点 + 应急 AP 三级容灾）**：
   - 幻尔原厂 `wifi.service` 每次开机只读 1 个 SSID，建议先执行 `sudo systemctl disable --now wifi.service` 交还给系统 `NetworkManager`；
   - 按上方英文命令将 **家里 Wi-Fi（优先级 20）**、**手机热点（优先级 15）**、**自带 `HW-XXXXXXXX` 热点（优先级 1 保底防失联）** 写入 `nmcli`，以后回家和出门住酒店开机全自动无缝连网，再也不用改任何配置文件（iPhone 热点记得开「最大兼容性」）。
