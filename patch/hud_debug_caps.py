#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
디버그 로그 상한 해제 패치 (레이아웃/데이터 로그 캡처 전용 빌드).

업스트림 nbtevo-carplay-advanced 는 로그가 끝없이 커지지 않게 두 가지 상한을 둔다:
  - HUD 메시지 로그(dbgLine):     g_dbg >= 600  이면 더 안 적음
  - 순정(다른 클라이언트) 그리기:  g_foreignLogged < 8  까지만 적음

순정 내비 풀 레이아웃(frames 11~13)의 핸들/좌표를 보려면 이 상한 때문에 자료가 모자란다.
이 패치는 두 상한을 크게 올려(50000) 한 번의 주행으로 전부 잡히게 한다.
일반 배포 빌드에는 넣지 말고, 로그 캡처용 디버그 빌드에서만 적용한다.

사용법: python3 hud_debug_caps.py <src_dir>
"""
import sys, os

CAP = 50000

def repl(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"[hud_debug_caps] 앵커 '{label}' {n}회 매칭(1회여야 함)")
    return text.replace(old, new)

def main(src_dir):
    p = os.path.join(src_dir, "src", "hud.h")
    s = open(p, encoding="utf-8").read()
    if "g_dbgCap = 600, g_fgnCap = 8;" in s:  # hud_mini.py 적용 후: 상한이 변수
        s = repl(s, "g_dbgCap = 600, g_fgnCap = 8;", f"g_dbgCap = {CAP}, g_fgnCap = {CAP};", "caps_vars")
    else:
        s = repl(s, "if (g_dbg >= 600 || !g_log)",
                    f"if (g_dbg >= {CAP} || !g_log)", "hud_msg_cap")
        s = repl(s, "if (g_foreignLogged < 8 && g_log) {",
                    f"if (g_foreignLogged < {CAP} && g_log) {{", "foreign_cap")
    open(p, "w", encoding="utf-8").write(s)
    print(f"[hud_debug_caps] hud.h 상한 해제 완료 (600/8 -> {CAP}/{CAP})")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: hud_debug_caps.py <src_dir>")
    main(sys.argv[1])
