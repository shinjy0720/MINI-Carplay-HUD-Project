#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MINI용 커스텀 HUD 보정 (업스트림 1.6.4 src/ 기준). hud_eta.py 다음에 적용.

1) 차선 표시 크게 (hudshapes.h)
   - 기본 차선 줄을 업스트림의 "큰 차선"(y 72..119, x 70..170) 크기로, "큰 차선" 스위치(hud_lanes_large)는
     한 단계 더 크게(y 64..119, 화살표 7/16).
   - 차선마다 따로 크기 맞춤: 업스트림은 가장 넓은 화살표(회전 차선) 하나에 모든 차선 크기를 맞춰서 직진 화살표가
     아주 작아졌다. 이제 직진 화살표는 줄 높이를 다 쓰고, 넓은 화살표만 칸 폭에 맞춰 줄어든다(아래쪽 정렬).
2) rghook.log 를 O_APPEND 로 연다 (rghook.c)
   - 앱이 캡처 시작 때 로그를 비우면(: > rghook.log) 이전 위치부터 계속 써서 앞부분이 NUL(0) 바이트로 채워졌다
     (2026-12-04 OEM 로그: 83,693 바이트 중 약 78KB 가 0). 텍스트 편집기가 UTF-16 으로 잘못 열던 원인.
3) HUD 디버그 로그 캡처마다 다시 시작 (hud.h)
   - 로그 한도(HUD 줄 600, 순정 내비 그리기 8)가 mm-ipod 프로세스가 살아 있는 동안(부팅 내내) 한 번뿐이라, 앞선 카플레이
     주행/캡처에서 다 쓰면 순정 내비 캡처에 HUD 줄이 하나도 안 남았다(2026-12-04 OEM 로그).
     앱이 hud_debug 파일에 새 값(시각)을 쓰면 워커(5초마다 확인)가 보고 한도를 0부터, 캡처용으로 5000줄까지 다시 연다.

사용법: python3 hud_mini.py <src_dir>
"""
import sys, os


def repl(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"[hud_mini] 앵커 '{label}' {n}회 매칭(1회여야 함)")
    return text.replace(old, new)


LANES_OLD = """  LaneLook look[8];
  int sc = udiv(h * 1024, kLaneGh);  // box units per 1024 frame units: the full strip height ...
  for (u32 i = 0; i < n; i++) {
    look[i] = laneLook(lanes[i], lht);
    for (u32 j = 0; j < look[i].nd; j++) {
      int a, b;
      laneSpan(look[i].d[j], a, b);
      int m = b > a ? udiv((w - 2) * 1024, b - a) : sc;  // ... unless a drawing is then wider than its lane
      if (m < sc)
        sc = m;
    }
  }
  int top = G.top + ((h - ((kLaneGh * sc) >> 10)) >> 1);
  for (u32 pass = 1; pass <= 1; pass--)  // the context tone first (1, then 0): the route tone is drawn over it
    for (u32 i = 0; i < n; i++) {
      int cx = x0 + w * (int)i + (w >> 1);
      for (u32 j = look[i].nd; j-- > 0;)  // a second way dim under the first
        addLaneGlyph(s, look[i].d[j], cx, top, sc, look[i].dim0 || j > 0, pass);
    }"""

LANES_NEW = """  LaneLook look[8];
  // MINI: each lane its own size. Upstream scaled all lanes to the widest drawing, so with one turn lane among five the straight
  // arrows came out tiny (2026-12-04, MINI photo). Now a lane uses the full strip height unless its own drawing is then wider than
  // its cell; the drawings stand on the strip's bottom line.
  const int full = udiv(h * 1024, kLaneGh);  // box units per 1024 frame units: the full strip height
  int lsc[8];
  for (u32 i = 0; i < n; i++) {
    look[i] = laneLook(lanes[i], lht);
    lsc[i] = full;
    for (u32 j = 0; j < look[i].nd; j++) {
      int a, b;
      laneSpan(look[i].d[j], a, b);
      int m = b > a ? udiv((w - 2) * 1024, b - a) : full;
      if (m < lsc[i])
        lsc[i] = m;
    }
  }
  for (u32 pass = 1; pass <= 1; pass--)  // the context tone first (1, then 0): the route tone is drawn over it
    for (u32 i = 0; i < n; i++) {
      int cx = x0 + w * (int)i + (w >> 1);
      int top = G.bottom - ((kLaneGh * lsc[i]) >> 10);
      for (u32 j = look[i].nd; j-- > 0;)  // a second way dim under the first
        addLaneGlyph(s, look[i].d[j], cx, top, lsc[i], look[i].dim0 || j > 0, pass, lanes[i].status == 2 && lanePref());
    }"""


GLYPH_OLD = """inline void addLaneGlyph(Shape &s, const LaneG &d, int cx, int top, int sc, bool force1, u32 pass) {"""
GLYPH_NEW = """// MINI: the iPhone's preferred lanes (status 2) in their own tone 3 (hud.h toneColour: hud_lane_colour, green by day on the F54);
// lanes that are only good (status 1) stay in the route tone. Switch hud_lane_pref_off: all good lanes white as upstream.
inline bool &lanePref() {
  static bool on = true;
  return on;
}
inline void addLaneGlyph(Shape &s, const LaneG &d, int cx, int top, int sc, bool force1, u32 pass, bool pref = false) {"""
GLYPH_TONE_OLD = """    s.tone = tone;
    add(s, q, d.g[i].n);"""
GLYPH_TONE_NEW = """    s.tone = pref && tone == 0 ? 3 : tone;
    add(s, q, d.g[i].n);"""


def patch_shapes(p):
    s = open(p, encoding="utf-8").read()
    s = repl(s, GLYPH_OLD, GLYPH_NEW, "shapes.glyphSig")
    s = repl(s, GLYPH_TONE_OLD, GLYPH_TONE_NEW, "shapes.glyphTone")
    s = repl(s,
             "const LaneGeom kLanesNormal = { 84, 119, 74, 166, 30, 10 };",
             "const LaneGeom kLanesNormal = { 72, 119, 70, 170, 36, 8 };  // MINI: upstream's large strip as the default",
             "shapes.normal")
    s = repl(s,
             "const LaneGeom kLanesLarge = { 72, 119, 70, 170, 36, 8 };",
             "const LaneGeom kLanesLarge = { 64, 119, 70, 170, 40, 7 };  // MINI: one step larger (the maneuver at 7/16, y 20..64)",
             "shapes.large")
    s = repl(s,
             "  static LaneGeom g = { 84, 119, 74, 166, 30, 10 };",
             "  static LaneGeom g = { 72, 119, 70, 170, 36, 8 };",
             "shapes.static")
    s = repl(s, LANES_OLD, LANES_NEW, "shapes.addLanes")
    open(p, "w", encoding="utf-8").write(s)
    print("hudshapes.h 패치 완료 (차선 크게)")


def patch_rghook(p):
    s = open(p, encoding="utf-8").read()
    s = repl(s,
             'logfd = r_open(p ? p : "/var/iap/rghook.log", 0x301, 0644);',
             'logfd = r_open(p ? p : "/var/iap/rghook.log", 0x309 /* O_WRONLY|O_CREAT|O_TRUNC|O_APPEND: no NUL hole when emptied */, 0644);',
             "rghook.open")
    open(p, "w", encoding="utf-8").write(s)
    print("rghook.c 패치 완료 (O_APPEND)")


DBG_OLD = """      int f = open("/var/opt/hmi/data/rw/carplaymenu/hud_debug", 0);
      int on = f >= 0;
      if (f >= 0)
        close(f);
      if (on && !g_hudDebug) {"""

DBG_NEW = """      int f = open("/var/opt/hmi/data/rw/carplaymenu/hud_debug", 0);
      int on = f >= 0;
      static char dbgTok[16];
      char tok[16];
      for (int q = 0; q < 16; q++)
        tok[q] = 0;
      if (f >= 0) {
        read(f, tok, 15);
        close(f);
      }
      bool tokNew = false;  // MINI: the installer writes a new token into hud_debug for each capture: the 600 lines again
      for (int q = 0; q < 16; q++)
        if (tok[q] != dbgTok[q])
          tokNew = true;
      if (on)
        for (int q = 0; q < 16; q++)
          dbgTok[q] = tok[q];
      if (on && tokNew && tok[0]) {  // a capture from the installer: a large budget, the BMW navigation's drawing included
        g_dbg = 0;
        g_foreignLogged = 0;
        if (g_dbgCap < kCaptureCap)
          g_dbgCap = kCaptureCap;
        if (g_fgnCap < kCaptureCap)
          g_fgnCap = kCaptureCap;
        if (g_log && g_hudDebug)
          g_log("CarPlayMenu: HUD: debug log restarted (new capture from the installer): up to 5000 HUDTerminal lines");
      }
      if (on && !g_hudDebug) {"""


def patch_hud(p):
    s = open(p, encoding="utf-8").read()
    # 다음 턴 작은 화살표: 좌·우회전의 ↰ ↱ (U+21B0/21B1)와 유턴 ↶ ↷ 는 MINI HUD 글꼴에 없어 빈칸이 됐다(2026-12-05 실차: 대각선 ↖ ↗ 만 보임).
    # 글꼴에 있는 ← → (대각선 ↖ ↗ 직진 ↑ 과 같은 KS X 1001 기호)와 유턴은 'U' 로.
    s = repl(s,
             "  return k == kL ? 0x21B0 : k == kR ? 0x21B1 : k == kSL ? 0x2196 : k == kSR ? 0x2197 : k == kS ? 0x2191 : lht ? 0x21B7 : 0x21B6;",
             "  // MINI: the HUD font has no U+21B0/21B1 (and no U+21B6/21B7): left/right as U+2190/2192, the U-turn as 'U' (2026-12-05, car)\n"
             "  return k == kL ? 0x2190 : k == kR ? 0x2192 : k == kSL ? 0x2196 : k == kSR ? 0x2197 : k == kS ? 0x2191 : 'U';",
             "hud.nextArrow")
    # 추천 차선(status 2) 색: tone 3
    s = repl(s, """u8 toneColour(u32 t) {
  return t == 2 ? fxColour() : t == 1 ? g_fillDim : (u8)kFill;""",
             """u8 toneColour(u32 t) {
  if (t == 3)  // MINI: preferred lanes; hud_mono (context tone white) draws them white too
    return g_fillDim == (u8)kFill ? (u8)kFill : g_night == 0 && g_laneColDay >= 0 ? (u8)g_laneColDay : g_laneCol;
  return t == 2 ? fxColour() : t == 1 ? g_fillDim : (u8)kFill;""", "hud.toneColour")
    s = repl(s, "u8 g_fxColour = 5;  // orange (F54), as the BMW navigation uses",
             "u8 g_fxColour = 5;  // orange (F54), as the BMW navigation uses\n"
             "// MINI: the preferred lanes' colour (switch hud_lane_colour; hud_lane_colour_day by day). F54: 5 is green by day, orange at night\n"
             "u8 g_laneCol = 5;\nint g_laneColDay = -1;", "hud.laneColDecl")
    s = repl(s, '  logf1("CarPlayMenu: HUD: test switches concave %u fill %u blink %u", g_concave, g_fillOn, g_blinkOn);',
             '  {\n'
             '    u32 lc = 5, ld = 0;\n'
             '    lanePref() = !readSwitch("hud_lane_pref_off", 0, 0);\n'
             '    readNums("hud_lane_colour", &lc, 1);\n'
             '    g_laneCol = lc < 32 ? (u8)lc : 5;\n'
             '    g_laneColDay = readNums("hud_lane_colour_day", &ld, 1) == 1 && ld < 32 ? (int)ld : -1;\n'
             '    logf1("CarPlayMenu: HUD: preferred lanes %u, colour %u, by day %d (hud_lane_pref_off, hud_lane_colour, hud_lane_colour_day)",\n'
             '          lanePref(), g_laneCol, (u32)g_laneColDay);\n'
             '  }\n'
             '  logf1("CarPlayMenu: HUD: test switches concave %u fill %u blink %u", g_concave, g_fillOn, g_blinkOn);',
             "hud.laneSwitches")
    # 그림 줄에 차선 상태(0 불가, 1 가능, 2 추천)를 함께: 앱이 추천 차선을 보내는지 로그로 확인
    s = repl(s, """      char m[200];
      snprintf(m, sizeof m,
               "CarPlayMenu: HUD: picture %u polygons, %u calls, %u bytes, %u ms, %u answers late (maneuver %u type %u, %u lanes)",
               g_picPolys, g_picCalls, g_picBytes, took, g_picLate, g.index, g.type, g.nl);""",
             """      char m[220], ls[12];
      u32 lk = 0;
      for (u32 i = 0; i < g.nl && lk < 9; i++)
        ls[lk++] = (char)('0' + (g.lanes[i].status < 10 ? g.lanes[i].status : 9));
      ls[lk] = 0;
      snprintf(m, sizeof m,
               "CarPlayMenu: HUD: picture %u polygons, %u calls, %u bytes, %u ms, %u answers late (maneuver %u type %u, %u lanes%s%s)",
               g_picPolys, g_picCalls, g_picBytes, took, g_picLate, g.index, g.type, g.nl, lk ? " status " : "", ls);""",
             "hud.picLine")
    # 로그 상한을 변수로: 평소 600/8, 앱의 캡처(hud_debug 에 새 값)마다 5000/5000 로 다시 시작
    s = repl(s, "volatile u32 g_dbg, g_probeMs;",
             "volatile u32 g_dbg, g_probeMs;\n"
             "volatile u32 g_dbgCap = 600, g_fgnCap = 8;  // MINI: the debug lines' budgets (hud_debug_caps.py raises them)\n"
             "const u32 kCaptureCap = 5000;  // MINI: per capture from the installer (hud_debug with a new token)",
             "hud.capDecl")
    s = repl(s, "if (g_dbg >= 600 || !g_log)", "if (g_dbg >= g_dbgCap || !g_log)", "hud.capUse")
    s = repl(s, "if (g_foreignLogged < 8 && g_log) {", "if (g_foreignLogged < g_fgnCap && g_log) {", "hud.fgnUse")
    s = repl(s, DBG_OLD, DBG_NEW, "hud.debugToken")
    s = repl(s,
             "large lane arrows: the strip y 72..119, the maneuver at 8/16 above it (switch hud_lanes_large)",
             "large lane arrows: the strip y 64..119, the maneuver at 7/16 above it (switch hud_lanes_large; MINI)",
             "hud.largeLog")
    open(p, "w", encoding="utf-8").write(s)
    print("hud.h 패치 완료 (디버그 로그 재시작)")


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 hud_mini.py <src_dir>")
    d = sys.argv[1]
    patch_shapes(os.path.join(d, "hudshapes.h"))
    patch_rghook(os.path.join(d, "rghook.c"))
    patch_hud(os.path.join(d, "hud.h"))
    print("MINI 보정 패치 완료.")


if __name__ == "__main__":
    main()
