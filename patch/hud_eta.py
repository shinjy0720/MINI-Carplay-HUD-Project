#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
업스트림 nbtevo-carplay-advanced 소스(src/)에 "남은거리 + 도착시간을 HUD 길안내 줄에 표시"
패치를 적용한다. 아이폰이 보내주는 완성된 문자열(distance_remaining_string "4.3 km",
eta_string "15:07")을 그대로 쓰므로 시간대 계산이 필요 없다. (우리 1.5.x 포크에서 실차 검증된 로직)

- rghook.c: eta_string(0x5201 field6) 파싱 + PPS에 eta/eta_string 발행
- hud.h: Guide 에 remS/etaS, 파싱, g_etaOn(hud_eta_off 로 끔), composeStreet 에서 길 이름 앞에
         "4.3km 15:07" 붙이기

사용법: python3 hud_eta.py <src_dir>
"""
import sys, os

def repl(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"[hud_eta] 앵커 '{label}' {n}회 매칭(1회여야 함)")
    return text.replace(old, new)

def patch_rghook(p):
    s = open(p, encoding="utf-8").read()
    s = repl(s,
        "  char road[128], dest[128], dist_s[32], rem_s[32], src[64];",
        "  char road[128], dest[128], dist_s[32], rem_s[32], src[64], eta_s[32];",
        "rghook.struct")
    s = repl(s,
        "        case 5:\n          st.eta = uint_be(d, dn);\n          break;\n        case 7:",
        "        case 5:\n          st.eta = uint_be(d, dn);\n          break;\n"
        "        case 6: { /* ETA string, iPhone-formatted (pairs with field 5); only if printable */\n"
        "          int ok = dn > 1 && d[dn - 1] == 0;\n"
        "          for (u32 q = 0; ok && q + 1 < dn; q++)\n"
        "            if (d[q] < 0x20)\n"
        "              ok = 0;\n"
        "          if (ok)\n"
        "            cpstr(st.eta_s, sizeof st.eta_s, d, dn);\n"
        "          break;\n"
        "        }\n"
        "        case 7:",
        "rghook.case6")
    s = repl(s,
        '               ":%s\\nsource::%s\\n",\n'
        "               st.route_state, st.maneuver_state, dist, st.dist_units, ds, st.rem, st.rem_s, st.road, st.dest, st.src);",
        '               ":%s\\nsource::%s\\neta:n:%u\\neta_string::%s\\n",\n'
        "               st.route_state, st.maneuver_state, dist, st.dist_units, ds, st.rem, st.rem_s, st.road, st.dest, st.src, st.eta,\n"
        "               st.eta_s);",
        "rghook.publish")
    open(p, "w", encoding="utf-8").write(s)
    print("rghook.c 패치 완료")

def patch_hud(p):
    s = open(p, encoding="utf-8").read()
    s = repl(s,
        "extern bool g_nextOn, g_nextAscii, g_streetRuler;",
        "extern bool g_nextOn, g_nextAscii, g_streetRuler, g_etaOn;\nextern u32 g_etaNear;",
        "hud.extern")
    s = repl(s,
        "\nbool g_nextOn, g_nextAscii, g_streetRuler;",
        "\nbool g_nextOn, g_nextAscii, g_streetRuler, g_etaOn;\nu32 g_etaNear = 1000;",
        "hud.def")
    s = repl(s,
        "void readStreetSwitches() {\n  char w[8];\n",
        "void readStreetSwitches() {\n  char w[8];\n"
        '  g_etaOn = !readSwitch("hud_eta_off", 0, 0);  // 남은거리+도착시간을 길 앞에 표시(기본 on; hud_eta_off 로 끔)\n'
        "  if (g_etaOn && g_log)\n"
        '    g_log("CarPlayMenu: HUD: top line: remaining distance + arrival time, the street near a turn (on; switch hud_eta_off disables)");\n'
        "  {\n"
        "    u32 nm = 0;\n"
        "    g_etaNear = 1000;  // 턴이 이 거리(m) 안이면 길 이름, 밖이면 남은거리+도착시간\n"
        '    if (readNums("hud_eta_near", &nm, 1) == 1 && nm <= 100000) {\n'
        "      g_etaNear = nm;\n"
        '      logf1("CarPlayMenu: HUD: the street within %u m of a turn, else remaining distance + arrival time (switch hud_eta_near)", nm);\n'
        "    }\n"
        "  }\n",
        "hud.readsw")
    s = repl(s,
        "  char nStr[16];\n};",
        "  char nStr[16];\n"
        "  char remS[20], etaS[20];  // iPhone-formatted remaining distance + arrival time\n};",
        "hud.guide")
    s = repl(s,
        '    else if (keyIs(l, "current_road"))\n      copyS(cur, sizeof cur, v);',
        '    else if (keyIs(l, "distance_remaining_string"))  // "4.3 km"\n'
        "      copyS(g.remS, sizeof g.remS, v);\n"
        '    else if (keyIs(l, "eta_string"))  // "15:07"\n'
        "      copyS(g.etaS, sizeof g.etaS, v);\n"
        '    else if (keyIs(l, "current_road"))\n      copyS(cur, sizeof cur, v);',
        "hud.parse")
    s = repl(s, COMPOSE_OLD, COMPOSE_NEW, "hud.composeStreet")
    open(p, "w", encoding="utf-8").write(s)
    print("hud.h 패치 완료")

COMPOSE_OLD = '''void composeStreet(Guide &g) {
  if (g_streetRuler) {
    copyS(g.road, sizeof g.road, kRuler);
    return;
  }
  u32 pre[24], np = 0;
  if (g_nextOn && g.hasNext) {
    u32 arrow = nextArrow(g.nType, g.nAngle, g.nSide == 1, g_nextAscii);
    if (arrow) {
      pre[np++] = arrow;
      pre[np++] = ' ';
      for (const char *q = g.nStr; *q && np < 20; q++)  // "2.0 km" -> "2.0km" (librghook's fmt_dist: ASCII)
        if (*q != ' ' && (u8)*q < 0x80)
          pre[np++] = (u8)*q;
      if (pre[np - 1] != ' ')
        pre[np++] = ' ';
    }
  }
  if (!np && !g_streetMax)
    return;
  u32 cp[48], n = utf8Dec(g.road, cp, 48);
  if (g_streetMax) {
    u32 pw = cpsWidth(pre, np), b = g_streetMax > pw + 4 ? g_streetMax - pw : 4;
    fitStreetCp(cp, n, b);
  }
  u32 all[72], k = 0;
  for (u32 i = 0; i < np; i++)
    all[k++] = pre[i];
  for (u32 i = 0; i < n && k < 72; i++)
    all[k++] = cp[i];
  while (k && all[k - 1] == ' ')  // no street: the prefix alone
    k--;
  utf8Enc(all, k, g.road, sizeof g.road);
}'''

COMPOSE_NEW = '''// MINI 1.6.6: the top line is either the trip (remaining distance + arrival time, with words) or the street. The HUD's line is short:
// both together with the next turn did not fit (2026-12-04, MINI: "25 / 800m 반포대교남단", the remaining distance cut away on the
// left, the street on the right). Far from the next turn (g_etaNear, 1000 m; switch hud_eta_near) the trip, near it the street.
u32 putS(u32 *o, u32 k, u32 cap, const char *s) {  // UTF-8 appended as code points
  u32 t[40], n = utf8Dec(s, t, 40);
  for (u32 i = 0; i < n && k < cap; i++)
    o[k++] = t[i];
  return k;
}
u32 etaLine(const Guide &g, u32 *o, u32 cap, bool words) {
  u32 k = 0, t[40], n;
  if (g.remS[0]) {  // "6.9 km" -> "6.9km"
    n = utf8Dec(g.remS, t, 40);
    for (u32 i = 0; i < n && k < cap; i++)
      if (t[i] != ' ')
        o[k++] = t[i];
    if (words)
      k = putS(o, k, cap, " 남음");
  }
  if (g.etaS[0]) {  // "오후 11:25" / "11:25 PM" -> "11:25": the word with the colon, when there is one
    n = utf8Dec(g.etaS, t, 40);
    u32 a = 0, b = n;
    for (u32 i = 0; i < n; i++)
      if (t[i] == ':') {
        a = i;
        while (a && t[a - 1] != ' ')
          a--;
        b = i;
        while (b < n && t[b] != ' ')
          b++;
        break;
      }
    if (k && k + 3 < cap) {
      o[k++] = ' ';
      if (!words) {
        o[k++] = '/';
        o[k++] = ' ';
      }
    }
    for (u32 i = a; i < b && k < cap; i++)
      o[k++] = t[i];
    if (words)
      k = putS(o, k, cap, " 도착");
  }
  return k;
}
void composeStreet(Guide &g) {
  if (g_streetRuler) {
    copyS(g.road, sizeof g.road, kRuler);
    return;
  }
  if (g_etaOn && (g.remS[0] || g.etaS[0]) && (g.dist >= g_etaNear || !g.road[0])) {
    u32 o[64], k = etaLine(g, o, 64, true);  // "6.9km 남음 11:25 도착"
    if (g_streetMax && cpsWidth(o, k) > g_streetMax)
      k = etaLine(g, o, 64, false);  // "6.9km / 11:25"
    utf8Enc(o, k, g.road, sizeof g.road);
    return;
  }
  u32 pre[24], np = 0;
  if (g_nextOn && g.hasNext) {
    u32 arrow = nextArrow(g.nType, g.nAngle, g.nSide == 1, g_nextAscii);
    if (arrow) {
      pre[np++] = arrow;
      pre[np++] = ' ';
      for (const char *q = g.nStr; *q && np < 20; q++)  // "2.0 km" -> "2.0km" (librghook's fmt_dist: ASCII)
        if (*q != ' ' && (u8)*q < 0x80)
          pre[np++] = (u8)*q;
      if (pre[np - 1] != ' ')
        pre[np++] = ' ';
    }
  }
  if (!np && !g_streetMax)
    return;
  u32 cp[48], n = utf8Dec(g.road, cp, 48);
  if (g_streetMax) {
    u32 pw = cpsWidth(pre, np), b = g_streetMax > pw + 4 ? g_streetMax - pw : 4;
    fitStreetCp(cp, n, b);
  }
  u32 all[72], k = 0;
  for (u32 i = 0; i < np; i++)
    all[k++] = pre[i];
  for (u32 i = 0; i < n && k < 72; i++)
    all[k++] = cp[i];
  while (k && all[k - 1] == ' ')  // no street: the prefix alone
    k--;
  utf8Enc(all, k, g.road, sizeof g.road);
}'''

def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 hud_eta.py <src_dir>")
    d = sys.argv[1]
    patch_rghook(os.path.join(d, "rghook.c"))
    patch_hud(os.path.join(d, "hud.h"))
    print("ETA 패치 완료.")

if __name__ == "__main__":
    main()
