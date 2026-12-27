# -*- coding: utf-8 -*-
"""macOS (Apple Silicon / Intel / Universal2) 打包脚本：生成 LightFlow.app 与可拖拽安装的 .dmg。"""
import argparse
import importlib.util
import os
import plistlib
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

APP_NAME = "LightFlow"
BUNDLE_ID = "com.petflow.desktop"
DEFAULT_VERSION = "1.5.0"
MIN_MACOS_VERSION = "12.0"
DIST_DIR = ROOT / "dist"
APP_BUNDLE = DIST_DIR / f"{APP_NAME}.app"


def run(command):
    print(">", " ".join(str(part) for part in command), flush=True)
    subprocess.run([str(part) for part in command], cwd=ROOT, check=True)


def ensure_packaging_dependencies():
    if importlib.util.find_spec("PyInstaller") is None:
        run([sys.executable, "-m", "pip", "install", "pyinstaller"])


def backup_database():
    candidates = [
        Path.home() / "Library" / "Application Support" / "PetFlow" / "petflow.db",
    ]
    try:
        from database import get_default_db_path

        default_db = Path(get_default_db_path())
        if default_db.resolve() not in {p.resolve() for p in candidates}:
            candidates.append(default_db)
    except Exception:
        pass

    for source in candidates:
        if not source.is_file():
            continue
        backup_dir = source.parent / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        target = backup_dir / f"petflow_{datetime.now():%Y%m%d_%H%M%S}.db"
        shutil.copy2(source, target)
        print(f"数据库已备份：{target}", flush=True)


def build_app_bundle(arch: str):
    build_dir = ROOT / "build"
    work_dir = build_dir / "pyinstaller-macos"
    icon_path = ROOT / "petflow.icns"
    if not icon_path.is_file():
        raise SystemExit(f"未找到 macOS 图标文件：{icon_path}")

    DIST_DIR.mkdir(parents=True, exist_ok=True)
    build_dir.mkdir(parents=True, exist_ok=True)

    run([
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--onedir",
        "--name",
        APP_NAME,
        "--osx-bundle-identifier",
        BUNDLE_ID,
        "--target-arch",
        arch,
        "--distpath",
        DIST_DIR,
        "--workpath",
        work_dir,
        "--specpath",
        build_dir,
        "--icon",
        icon_path,
        "--add-data",
        str(ROOT / "petflow.png") + ":.",
        ROOT / "main.py",
    ])

    if not APP_BUNDLE.is_dir():
        raise SystemExit(f"未生成应用包：{APP_BUNDLE}")
    print(f"应用包已生成：{APP_BUNDLE}", flush=True)


def update_info_plist(version: str):
    plist_path = APP_BUNDLE / "Contents" / "Info.plist"
    if not plist_path.is_file():
        raise SystemExit(f"未找到 Info.plist：{plist_path}")

    with open(plist_path, "rb") as fp:
        info = plistlib.load(fp)

    info["CFBundleDisplayName"] = APP_NAME
    info["CFBundleName"] = APP_NAME
    info["CFBundleIdentifier"] = BUNDLE_ID
    info["CFBundleShortVersionString"] = version
    info["CFBundleVersion"] = version
    info["NSHighResolutionCapable"] = True
    info["LSMinimumSystemVersion"] = MIN_MACOS_VERSION
    info.setdefault("NSPrincipalClass", "NSApplication")

    with open(plist_path, "wb") as fp:
        plistlib.dump(info, fp, sort_keys=True)
    print(f"Info.plist 已更新：{plist_path}", flush=True)


def codesign_app():
    run(["codesign", "--force", "--deep", "--sign", "-", APP_BUNDLE])
    print(f"Ad-hoc 代码签名完成：{APP_BUNDLE}", flush=True)


def build_dmg(arch: str) -> Path:
    dmg_path = DIST_DIR / f"{APP_NAME}-macOS-{arch}.dmg"
    staging_dir = ROOT / "build" / "dmg_staging"

    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    try:
        staging_app = staging_dir / f"{APP_NAME}.app"
        run(["ditto", APP_BUNDLE, staging_app])
        os.symlink("/Applications", staging_dir / "Applications")

        if dmg_path.exists():
            dmg_path.unlink()

        run([
            "hdiutil",
            "create",
            "-volname",
            APP_NAME,
            "-srcfolder",
            staging_dir,
            "-ov",
            "-format",
            "UDZO",
            dmg_path,
        ])
    finally:
        if staging_dir.exists():
            shutil.rmtree(staging_dir)

    print(f"DMG 安装包已生成：{dmg_path}", flush=True)
    return dmg_path


def main():
    parser = argparse.ArgumentParser(description="打包 LightFlow macOS 应用 (.app) 与 DMG 安装镜像")
    parser.add_argument("--update", action="store_true", help="打包前安装 requirements.txt 依赖")
    parser.add_argument(
        "--arch",
        choices=("arm64", "x86_64", "universal2"),
        default="arm64",
        help="目标架构（默认 arm64 / Apple Silicon）",
    )
    parser.add_argument(
        "--version",
        default=DEFAULT_VERSION,
        help=f"写入 Info.plist 的应用版本号（默认 {DEFAULT_VERSION}）",
    )
    args = parser.parse_args()

    if sys.platform != "darwin":
        raise SystemExit("此打包脚本仅支持 macOS（darwin）")

    backup_database()
    if args.update:
        run([sys.executable, "-m", "pip", "install", "-r", ROOT / "requirements.txt"])
    ensure_packaging_dependencies()
    build_app_bundle(args.arch)
    update_info_plist(args.version)
    codesign_app()
    build_dmg(args.arch)


if __name__ == "__main__":
    main()
