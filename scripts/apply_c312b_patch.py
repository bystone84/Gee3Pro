#!/usr/bin/env python3
"""Apply HiWiFi 3 Pro (C312B / R33) hardware support to ImmortalWrt openwrt-23.05.

Usage:
    python3 scripts/apply_c312b_patch.py <path-to-immortalwrt-source>
"""
from pathlib import Path
import shutil
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
FILES_DIR = REPO_ROOT / "files"


def replace_once(text: str, old: str, new: str, label: str, marker: str) -> str:
    if marker in text:
        print(f"[SKIP] {label} (already applied)")
        return text
    count = text.count(old)
    if count != 1:
        raise RuntimeError(
            f"[FAIL] {label}: expected anchor exactly once, found {count}.\nAnchor:\n{old!r}"
        )
    print(f"[OK]   {label}")
    return text.replace(old, new, 1)


def copy_file(src: Path, dst: Path, label: str) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    print(f"[OK]   {label} -> {dst}")


def patch_rtl8367b(src_root: Path) -> None:
    p = src_root / "target/linux/generic/files/drivers/net/phy/rtl8367b.c"
    text = p.read_text(encoding="utf-8")

    text = replace_once(
        text,
        "#define RTL8367B_MIB_TXB_ID\t\t28\t/* IfOutOctets */\n",
        "#define RTL8367B_MIB_TXB_ID\t\t28\t/* IfOutOctets */\n\nu32 rtl_device_id;\n",
        "rtl8367b.c: declare rtl_device_id",
        "u32 rtl_device_id;",
    )
    text = replace_once(
        text,
        "\tint i;\n\n\tfor (i = 0; i < count; i++)\n\t\tREG_WR(smi, initvals[i].reg, initvals[i].val);\n",
        "\tint i;\n\n\tif (rtl_device_id == 0x0020)\n\t\treturn 0;\n\n\tfor (i = 0; i < count; i++)\n\t\tREG_WR(smi, initvals[i].reg, initvals[i].val);\n",
        "rtl8367b.c: skip initvals for chip_ver 0x0020",
        "if (rtl_device_id == 0x0020)",
    )
    text = replace_once(
        text,
        "\tswitch (chip_ver) {\n\tcase 0x1000:\n\t\tchip_name = \"8367RB\";\n",
        "\trtl_device_id = chip_ver;\n\n\tswitch (chip_ver) {\n\tcase 0x0020:\n\tcase 0x1000:\n\t\tchip_name = \"8367RB\";\n",
        "rtl8367b.c: detect chip_ver 0x0020 as 8367RB",
        "rtl_device_id = chip_ver;",
    )
    p.write_text(text, encoding="utf-8")


def patch_mt7620_mk(src_root: Path) -> None:
    p = src_root / "target/linux/ramips/image/mt7620.mk"
    text = p.read_text(encoding="utf-8")
    if "define Device/hiwifi_r33" in text:
        print("[SKIP] mt7620.mk: Device/hiwifi_r33 (already applied)")
        return
    block = """
define Device/hiwifi_r33
  SOC := mt7620a
  DEVICE_VENDOR := HiWiFi
  DEVICE_MODEL := R33
  DEVICE_PACKAGES := kmod-usb2 kmod-usb-ohci kmod-usb-ledtrig-usbport \\
\tkmod-switch-rtl8366-smi kmod-switch-rtl8367b kmod-mt76x2
  BLOCKSIZE := 128k
  PAGESIZE := 2048
  KERNEL_SIZE := 4096k
  UBINIZE_OPTS := -E 5
  IMAGE_SIZE := 32768k
  IMAGES += kernel.bin rootfs.bin factory.bin
  IMAGE/kernel.bin := append-kernel | check-size $$$$(KERNEL_SIZE)
  IMAGE/rootfs.bin := append-ubi | check-size $$$$(IMAGE_SIZE)
  IMAGE/sysupgrade.bin := sysupgrade-tar | append-metadata
  IMAGE/factory.bin := append-kernel | pad-to $$(KERNEL_SIZE) | append-ubi | \\
\tcheck-size
  SUPPORTED_DEVICES += r33
endef
TARGET_DEVICES += hiwifi_r33
"""
    if not text.endswith("\n"):
        text += "\n"
    text += block
    p.write_text(text, encoding="utf-8")
    print("[OK]   mt7620.mk: add Device/hiwifi_r33")


def patch_01_leds(src_root: Path) -> None:
    p = src_root / "target/linux/ramips/mt7620/base-files/etc/board.d/01_leds"
    text = p.read_text(encoding="utf-8")
    old = (
        "hiwifi,hc5861)\n"
        "\tucidef_set_led_switch \"internet\" \"internet\" \"blue:internet\" \"switch0\" \"0x20\"\n"
        "\t;;\n"
    )
    new = (
        old
        + "hiwifi,r33)\n"
        + "\tucidef_set_led_switch \"internet\" \"internet\" \"blue:internet\" \"switch1\" \"0x01\"\n"
        + "\t;;\n"
    )
    p.write_text(replace_once(text, old, new, "01_leds: add hiwifi,r33", "hiwifi,r33)"), encoding="utf-8")


def patch_02_network(src_root: Path) -> None:
    p = src_root / "target/linux/ramips/mt7620/base-files/etc/board.d/02_network"
    text = p.read_text(encoding="utf-8")
    old_if = (
        "\thiwifi,hc5861)\n"
        "\t\tucidef_add_switch \"switch0\" \\\n"
        "\t\t\t\"0:lan\" \"1:lan\" \"5:wan\" \"6@eth0\"\n"
        "\t\t;;\n"
    )
    new_if = (
        old_if
        + "\thiwifi,r33)\n"
        + "\t\tucidef_add_switch \"switch0\" \\\n"
        + "\t\t\t\"1:lan\" \"2:lan\" \"3:lan\" \"4:lan\" \"0:wan\" \"6@eth0\"\n"
        + "\t\tucidef_add_switch_attr \"switch0\" \"enable\" \"false\"\n"
        + "\t\tucidef_add_switch \"switch1\" \\\n"
        + "\t\t\t\"1:lan\" \"2:lan\" \"0:wan\" \"6@eth0\"\n"
        + "\t\t;;\n"
    )
    text = replace_once(text, old_if, new_if, "02_network: add hiwifi,r33 interfaces", "\thiwifi,r33)\n")

    old_mac = "\thiwifi,hc5761|\\\n\thiwifi,hc5861)\n"
    new_mac = "\thiwifi,hc5761|\\\n\thiwifi,r33|\\\n\thiwifi,hc5861)\n"
    text = replace_once(text, old_mac, new_mac, "02_network: add hiwifi,r33 MAC setup", "\thiwifi,r33|\\\n")
    p.write_text(text, encoding="utf-8")


def patch_10_fix_wifi_mac(src_root: Path) -> None:
    p = src_root / "target/linux/ramips/mt7620/base-files/etc/hotplug.d/ieee80211/10_fix_wifi_mac"
    text = p.read_text(encoding="utf-8")
    old = "\thiwifi,hc5761|\\\n\thiwifi,hc5861)\n"
    new = "\thiwifi,hc5761|\\\n\thiwifi,r33|\\\n\thiwifi,hc5861)\n"
    p.write_text(
        replace_once(text, old, new, "10_fix_wifi_mac: add hiwifi,r33", "hiwifi,r33|"),
        encoding="utf-8",
    )


def patch_platform_sh(src_root: Path) -> None:
    p = src_root / "target/linux/ramips/mt7620/base-files/lib/upgrade/platform.sh"
    text = p.read_text(encoding="utf-8")
    old = "\t*)\n\t\tdefault_do_upgrade \"$1\"\n"
    new = "\thiwifi,r33)\n\t\tnand_do_upgrade \"$1\"\n\t\t;;\n" + old
    p.write_text(
        replace_once(text, old, new, "platform.sh: add hiwifi,r33 nand_do_upgrade", "hiwifi,r33)"),
        encoding="utf-8",
    )


def patch_target_mk(src_root: Path) -> None:
    p = src_root / "target/linux/ramips/mt7620/target.mk"
    text = p.read_text(encoding="utf-8")
    p.write_text(
        replace_once(
            text,
            "FEATURES+=usb ramdisk",
            "FEATURES+=usb nand ramdisk",
            "target.mk: enable nand feature",
            "FEATURES+=usb nand ramdisk",
        ),
        encoding="utf-8",
    )


def patch_config_515(src_root: Path) -> None:
    p = src_root / "target/linux/ramips/mt7620/config-5.15"
    text = p.read_text(encoding="utf-8")
    lines = text.splitlines()
    existing_keys = set()
    for line in lines:
        s = line.strip()
        if s.startswith("CONFIG_") and "=" in s:
            existing_keys.add(s.split("=", 1)[0])
        elif s.startswith("# CONFIG_") and s.endswith(" is not set"):
            existing_keys.add(s[2:].split(" ", 1)[0])

    entries = [
        ("CONFIG_CRC16", "CONFIG_CRC16=y"),
        ("CONFIG_CRYPTO_DEFLATE", "CONFIG_CRYPTO_DEFLATE=y"),
        ("CONFIG_CRYPTO_HASH_INFO", "CONFIG_CRYPTO_HASH_INFO=y"),
        ("CONFIG_CRYPTO_LZO", "CONFIG_CRYPTO_LZO=y"),
        ("CONFIG_LZO_COMPRESS", "CONFIG_LZO_COMPRESS=y"),
        ("CONFIG_LZO_DECOMPRESS", "CONFIG_LZO_DECOMPRESS=y"),
        ("CONFIG_MTD_NAND_MT7620", "CONFIG_MTD_NAND_MT7620=y"),
        ("CONFIG_MTD_UBI", "CONFIG_MTD_UBI=y"),
        ("CONFIG_MTD_UBI_BEB_LIMIT", "CONFIG_MTD_UBI_BEB_LIMIT=20"),
        ("CONFIG_MTD_UBI_BLOCK", "CONFIG_MTD_UBI_BLOCK=y"),
        ("CONFIG_MTD_UBI_WL_THRESHOLD", "CONFIG_MTD_UBI_WL_THRESHOLD=4096"),
        ("CONFIG_REED_SOLOMON", "CONFIG_REED_SOLOMON=y"),
        ("CONFIG_REED_SOLOMON_DEC8", "CONFIG_REED_SOLOMON_DEC8=y"),
        ("CONFIG_REED_SOLOMON_ENC8", "CONFIG_REED_SOLOMON_ENC8=y"),
        ("CONFIG_SGL_ALLOC", "CONFIG_SGL_ALLOC=y"),
        ("CONFIG_UBIFS_FS", "CONFIG_UBIFS_FS=y"),
        ("CONFIG_UBIFS_FS_ADVANCED_COMPR", "CONFIG_UBIFS_FS_ADVANCED_COMPR=y"),
        ("CONFIG_UBIFS_FS_ZSTD", "# CONFIG_UBIFS_FS_ZSTD is not set"),
        ("CONFIG_ZLIB_DEFLATE", "CONFIG_ZLIB_DEFLATE=y"),
        ("CONFIG_ZLIB_INFLATE", "CONFIG_ZLIB_INFLATE=y"),
    ]
    to_add = [full for key, full in entries if key not in existing_keys]
    if not to_add:
        print("[SKIP] config-5.15: all symbols already present")
        return

    if not text.endswith("\n"):
        text += "\n"
    text += "\n".join(to_add) + "\n"
    p.write_text(text, encoding="utf-8")
    print(f"[OK]   config-5.15: added {len(to_add)} NAND/UBI kernel symbols")


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(f"Usage: {sys.argv[0]} <immortalwrt-source-dir>")
    src_root = Path(sys.argv[1]).resolve()
    if not src_root.is_dir():
        raise SystemExit(f"Directory does not exist: {src_root}")

    copy_file(
        FILES_DIR / "mt7620a_hiwifi_r33.dts",
        src_root / "target/linux/ramips/dts/mt7620a_hiwifi_r33.dts",
        "DTS",
    )
    copy_file(
        FILES_DIR / "0038-mtd-ralink-add-mt7620-nand-driver.patch",
        src_root / "target/linux/ramips/patches-5.15/0038-mtd-ralink-add-mt7620-nand-driver.patch",
        "NAND driver patch",
    )
    patch_rtl8367b(src_root)
    patch_mt7620_mk(src_root)
    patch_01_leds(src_root)
    patch_02_network(src_root)
    patch_10_fix_wifi_mac(src_root)
    patch_platform_sh(src_root)
    patch_target_mk(src_root)
    patch_config_515(src_root)
    print("\nAll C312B (hiwifi,r33) patches applied successfully.")


if __name__ == "__main__":
    main()
