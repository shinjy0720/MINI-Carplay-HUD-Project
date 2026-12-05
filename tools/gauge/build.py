#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
iDrive 게이지 릴리스 빌더 (CI용).

원작(inotbarnacle/ID6_apps_prerelease) 릴리스 zip 들을 한 곳에 풀어둔 트리(--src)에서:
  - EN: 설치 가능한 모든 앱(매니페스트 있는 폴더) → MINI-iDrive-ID6Apps-EN.zip (무변경)
  - KO: translations.json 에 있는 앱들만 화면 문자열(XML text=) 한글화 → MINI-iDrive-Gauges-KO.zip
를 만든다(--out). 바이너리(.so)·이미지·모델 ID 는 건드리지 않는다.

표준 라이브러리만 사용.
"""
import argparse
import html
import json
import os
import re
import shutil
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
LICENSE_FALLBACK = ("MIT License\n\nCopyright (c) 2026 ID6 Apps contributors\n\n"
                    "Permission is hereby granted, free of charge, to any person obtaining a copy\n"
                    "of this software and associated documentation files...\n")


def find_apps(src: Path):
    """src 안에서 <App>/<App>.manifest 를 가진 폴더들을 {이름: Path} 로."""
    apps = {}
    for root, _, files in os.walk(src):
        rp = Path(root)
        name = rp.name
        if (name + ".manifest") in files and name not in apps:
            apps[name] = rp
    return dict(sorted(apps.items()))


def localize_xml(text: str, mapping: dict):
    def repl(m):
        val = html.unescape(m.group(1))
        return 'text="%s"' % html.escape(mapping[val], quote=True) if val in mapping else m.group(0)
    return re.sub(r'text="([^"]*)"', repl, text)


def copy_app(appdir: Path, dest_app: Path, mapping=None):
    shutil.copytree(appdir, dest_app)
    if mapping:
        xml = dest_app / (dest_app.name + ".xml")
        if xml.is_file():
            xml.write_text(localize_xml(xml.read_text(encoding="utf-8"), mapping),
                           encoding="utf-8")


def write_sums(root: Path):
    lines = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS":
            rel = p.relative_to(root).as_posix()
            lines.append("%s  %s" % (sha256(p.read_bytes()).hexdigest(), rel))
    (root / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")


def zipdir(root: Path, zip_path: Path):
    with ZipFile(zip_path, "w", ZIP_DEFLATED) as z:
        for p in sorted(root.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(root).as_posix())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="원작 zip 들을 풀어둔 트리")
    ap.add_argument("--out", required=True, help="출력 폴더")
    args = ap.parse_args()
    src, out = Path(args.src), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    trans = json.loads((HERE / "translations.json").read_text(encoding="utf-8"))
    ko_apps = [k for k in trans if not k.startswith("_")]

    apps = find_apps(src)
    if not apps:
        raise SystemExit("원작 트리에서 설치형 앱(매니페스트 폴더)을 찾지 못했습니다: " + str(src))
    print("발견한 앱 %d개: %s" % (len(apps), ", ".join(apps)))

    # LICENSE 원본 찾기
    lic = next((Path(r) / f for r, _, fs in os.walk(src) for f in fs if f == "LICENSE"), None)
    lic_text = Path(lic).read_text(encoding="utf-8") if lic else LICENSE_FALLBACK

    # ---- EN: 전체 ----
    en = out / "_en"
    if en.exists():
        shutil.rmtree(en)
    en.mkdir()
    for name, d in apps.items():
        copy_app(d, en / name)
    (en / "LICENSE").write_text(lic_text, encoding="utf-8")
    (en / "README-EN.md").write_text(
        "# MINI iDrive — ID6 Apps (original full set, unmodified)\n\n"
        "All installable ID6 apps for BMW/MINI NBT Evo, re-hosted unmodified.\n"
        "Included (%d): %s.\n\nSource/license: ID6 Apps (inotbarnacle/ID6_apps_prerelease), MIT.\n"
        % (len(apps), ", ".join(apps)), encoding="utf-8")
    write_sums(en)
    zipdir(en, out / "MINI-iDrive-ID6Apps-EN.zip")

    # ---- KO: translations 에 있는 앱만 한글화 ----
    ko = out / "_ko"
    if ko.exists():
        shutil.rmtree(ko)
    ko.mkdir()
    picked = []
    for name in ko_apps:
        if name in apps:
            copy_app(apps[name], ko / name, mapping=trans[name])
            picked.append(name)
    if not picked:
        raise SystemExit("KO 대상 앱을 원작에서 찾지 못했습니다: " + ", ".join(ko_apps))
    (ko / "LICENSE").write_text(lic_text, encoding="utf-8")
    (ko / "README-KO.md").write_text(
        "# MINI iDrive 게이지 (한글 커스텀)\n\n"
        "ID6 게이지 앱의 화면 문자열(XML text=)만 한글화한 커스텀. 바이너리(.so)·이미지는 원본과 동일.\n"
        "포함(%d): %s.\n\n원작: inotbarnacle/ID6_apps_prerelease (MIT).\n"
        % (len(picked), ", ".join(picked)), encoding="utf-8")
    write_sums(ko)
    zipdir(ko, out / "MINI-iDrive-Gauges-KO.zip")

    for sub in (en, ko):
        shutil.rmtree(sub)
    print("완료: EN %d앱, KO %d앱 → %s" % (len(apps), len(picked), out))


if __name__ == "__main__":
    main()
