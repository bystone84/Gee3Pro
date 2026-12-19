# HiWiFi 3 Pro (C312B / R33) ImmortalWrt 23.05 + PassWall (sing-box) 云编译仓库

专为 **极路由 3 Pro（型号 `C312B` / 板号 `R33`，MT7620A + 128MB RAM + 128MB NAND + MT7612E + RTL8367RB）** 打造的 GitHub Actions 云编译工程。

## 固件内容（方案 1）
- **基线版本**：ImmortalWrt `openwrt-23.05`（Linux 5.15 LTS，原生匹配 C312B 的 MT7620 NAND 驱动补丁）
- **硬件适配**：集成自 [`zfdx123/HiWiFi-C312B-R33-B52`](https://github.com/zfdx123/HiWiFi-C312B-R33-B52)（`mt7620a_hiwifi_r33.dts`、`rtl8367b.c` 补丁、`0038-mtd-ralink-add-mt7620-nand-driver.patch`、LED/网络/Wi-Fi MAC/升级脚本及内核配置）
- **预装插件**：
  - LuCI Web 管理界面（含 HTTPS `luci-ssl` 与中文语言包）
  - `luci-app-passwall`（中文）
  - `sing-box` 核心（支持 VLESS / VMess / Trojan / SS / Reality / Hysteria2 / TUIC）
  - `chinadns-ng` + `v2ray-geoip` + `v2ray-geosite` + `geoview`
- **精简策略**：显式关闭未选用的其他代理核心，确保首次刷机包 `factory.bin` 严格控制在 32MB 以内（Workflow 内自动校验），并减轻 128MB 内存负担。

## 使用方法（推送到 GitHub 自动云编译）
1. 在 GitHub 上新建一个**空仓库**（公开或私有均可）。
2. 在本目录执行：
   ```sh
   git remote add origin https://github.com/<你的用户名>/<仓库名>.git
   git push -u origin main
   ```
3. 推送后 GitHub Actions 会自动开始编译（约 40–60 分钟），完成后在仓库的 **Releases** 或 **Actions → Artifacts** 中下载：
   - `*-hiwifi_r33-squashfs-factory.bin`（原厂首次刷机用）
   - `*-hiwifi_r33-squashfs-sysupgrade.bin`（日后升级用）
   - `sha256sums.txt`

## 原厂首次刷机说明（高风险操作，务必先备份全部 MTD 分区！）
1. 将 `factory.bin` 上传到路由器 `/tmp/`。
2. 核对 SHA256 后，在路由器 SSH 中执行：
   ```sh
   cd /tmp
   mtd erase firmware_backup
   mtd -r write immortalwrt-ramips-mt7620-hiwifi_r33-squashfs-factory.bin firmware
   ```
3. 等待重启后（约 2–3 分钟），电脑网卡改回 DHCP 或设为 `192.168.1.x`，访问 `http://192.168.1.1` 登录 ImmortalWrt。

> ⚠️ **警告**：切勿给 C312B（NAND 启动）刷入网上通用的 SPI 版 Breed，否则极易变砖。
