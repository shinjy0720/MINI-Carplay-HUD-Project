"""1.4.9, ghackt/Carplay-advanced-installer issue #13: a 2018 BMW F30 320i with a 6WB cluster and a windscreen HUD, HUD-only 1.4.7,
"BMW 6WB cluster + HUD" chosen in the menu: nothing on the cluster or the HUD with either map app, the guidance fine on the centre
screen. src/hud.h built for the computer with the DSI stream stubbed and a fake cluster:
  * the HUD-only menu (in the HMI from its start, when the BMW navigation sets up its instances) learns that set-up with a client that
    only listens, keeps it in hud_handles / hud_handles_2 for mm-ipod, and never sends a MOST message;
  * a 6WB layout only assumed (car type, profile) on a cluster without the 221 x 158 plane (an F30 6WB drew on a 126 x 77 picture in the
    6WA layout, PR #13) goes to the 6WA layout with the box fitted: by the picture sizes, or by the plane's picture calls refused;
  * a 6WB with the plane (issue #2's F10), one answering nothing, and the hud_layout switch are left as they were."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HARNESS = r'''
#include <cstdio>
#include <cstdlib>
#include <cstring>
extern "C" {
int open(const char *, int, ...);
long read(int, void *, unsigned long);
long write(int, const void *, unsigned long);
int close(int);
int unlink(const char *);
int usleep(unsigned) { return 0; }
}
#include "src/hud.h"
using namespace hud;
static unsigned g_id;
// the fake cluster: 0 silent; 1 "plane": 0x1F answers 221 x 158 and 5 126 x 126 ([h] form), all picture calls taken (issue #2's F10);
// 2 "F30": 5 answers 126 x 77, 0x1F 0 x 0 ([h] form; the [h][01] form refused), picture calls on handles >= 0x17 refused, others
// taken (PR #13's F30 6WB); 3 "F30, silent 0x1F": as 2 but no answer at all for 0x1F
static int g_model;
static void inject(unsigned char fb, unsigned char inst, unsigned short src, unsigned short dst, unsigned short fkt, unsigned char op,
                   const unsigned char *d, unsigned n) {
  static unsigned char m[400];
  memset(m, 0, sizeof m);
  m[4] = 2;
  m[12] = (unsigned char)dst; m[13] = (unsigned char)(dst >> 8);
  m[14] = (unsigned char)src; m[15] = (unsigned char)(src >> 8);
  m[16] = fb; m[17] = inst; m[18] = (unsigned char)fkt; m[19] = (unsigned char)(fkt >> 8); m[20] = op;
  m[28] = (unsigned char)n; m[29] = (unsigned char)(n >> 8);
  memcpy(m + 32, d, n);
  static char is[0x50];
  memset(is, 0, sizeof is);
  *(unsigned *)(is + 0x48) = kInfoMessage;
  *(unsigned *)(is + 0x08) = 32 + n;
  *(const unsigned char **)(is + 0x10) = m;
  onData(0, is);
}
static void sCtor(void *, void *, void *, int, unsigned, unsigned, unsigned id, const void *, const void *, int) { g_id = id; }
static void answerSize(unsigned char inst, const unsigned char *d, unsigned w, unsigned h) {
  const unsigned char a[6] = { d[0], d[1], (unsigned char)(w >> 8), (unsigned char)w, (unsigned char)(h >> 8), (unsigned char)h };
  inject(0x82, inst, g_host, g_self, 0xC04, 0xD, a, 6);
}
static void sWrite(void *, const void *pv, unsigned n) {
  const unsigned char *p = (const unsigned char *)pv;
  if (g_id != kReqProcessMessage || n < 36) return;
  unsigned char inst = p[21];
  unsigned short fkt = p[22] | p[23] << 8;
  unsigned dn = p[32] | p[33] << 8 | p[34] << 16 | (unsigned)p[35] << 24;
  const unsigned char *d = p + 36;
  printf("%02x %03x", inst, fkt);
  for (unsigned i = 0; i < dn && 36 + i < n; i++) printf(" %02x", d[i]);
  printf("\n");
  unsigned h = dn >= 2 ? (unsigned)(d[0] << 8 | d[1]) : 0;
  inject(0x82, inst, 0x2000, g_host, fkt, 6, d, dn);  // every call comes back with the head unit's address, as in the car
  if (inst != 0) return;                             // the copies' terminal answers nothing here
  if (fkt == 0xC04 && dn == 2) {
    if (g_model == 1 && (h == 0x1f || h == 5)) answerSize(inst, d, h == 0x1f ? 221 : 126, h == 0x1f ? 158 : 126);
    if ((g_model == 2 || g_model == 3) && h == 5) answerSize(inst, d, 126, 77);
    if (g_model == 2 && h == 0x1f) answerSize(inst, d, 0, 0);
  }
  if (fkt == 0xC04 && dn == 3 && (g_model == 2 || g_model == 3)) {
    const unsigned char e[4] = { d[0], d[1], 5, 0 };
    inject(0x82, inst, g_host, g_self, fkt, 0xF, e, 4);
  }
  if ((fkt == 0x21D || fkt == 0x220 || fkt == 0x20E) && g_model) {
    if ((g_model == 2 || g_model == 3) && h >= 0x17) {
      const unsigned char e[2] = { 6, 1 };
      inject(0x82, inst, g_host, g_self, fkt, 0xF, e, 2);
    } else
      inject(0x82, inst, g_host, g_self, fkt, 0xD, d, dn < 8 ? dn : 8);
  }
}
static int sSend(void *, int) { return 0; }
static void sDtor(void *) {}
static void logLine(const char *m) { printf("# %s\n", m); }
static void hex(const char *s, unsigned char *d, unsigned *n) {
  *n = 0;
  for (const char *q = s; *q;) { while (*q == ' ') q++; if (!*q) break; char *e; d[(*n)++] = (unsigned char)strtoul(q, &e, 16); q = e; }
}
static void state() {
  printf("LAYOUT %s FELL %d HANDLES %u %u %u %u %u %u MIRROR %d BOX ", g_6wb ? "6wb" : "6wa", g_fell6wa, hFrame, hStreet, hDist, hUnit,
         hBufA, hBufB, g_mirror);
  if (g_boxMode == kBoxFit) printf("fit %d %d %d %d\n", g_box.x0, g_box.y0, g_box.x1, g_box.y1);
  else printf("%s\n", g_boxMode == kBoxMini ? "mini" : "6wa");
}
int main() {
  g_log = logLine;
  S.streamCtor = sCtor; S.streamWrite = sWrite; S.streamSend = sSend; S.streamDtor = sDtor;
  static char cli[0x400];
  g_cli = cli; g_attached = 1; g_registered = 1; g_client = 7; g_self = 0x205e; g_host = 0x0101; g_hostOf[0] = 0x0101;
  g_hostOf[1] = 0x0102;
  g_concave = true;
  char line[512];
  while (fgets(line, sizeof line, stdin)) {
    line[strcspn(line, "\n")] = 0;
    char cmd[16] = ""; int a = 0;
    sscanf(line, "%15s %d", cmd, &a);
    const char *rest = strchr(line, ' ') ? strchr(line, ' ') + 1 : "";
    if (!strcmp(cmd, "model")) g_model = a;
    else if (!strcmp(cmd, "car")) { g_car = a; readInst(); }        // 3 = BMW 6WB cluster + HUD, 2 = BMW 6WB cluster
    else if (!strcmp(cmd, "layoutsw")) { g_layoutSwitch = true; use6wb("switch file hud_layout"); }
    else if (!strcmp(cmd, "detect")) detectLayout();
    else if (!strcmp(cmd, "load")) loadKept();
    else if (!strcmp(cmd, "measure")) measureBox();
    else if (!strcmp(cmd, "draw")) {
      static Guide g; memset(&g, 0, sizeof g); g.active = true; g.type = 3; copyS(g.road, sizeof g.road, "Main St");
      drawManeuver(g, "1.5", "km");
      printf("TAKEN %u REFUSED %u\n", g_picTaken, g_picRefused);
    } else if (!strcmp(cmd, "first")) g_firstDone = true;
    else if (!strcmp(cmd, "planeref")) printf("SWITCHED %d\n", planeRefused());
    else if (!strcmp(cmd, "state")) state();
    else if (!strcmp(cmd, "setup")) {  // the cluster's answer to the BMW navigation's set-up: "<inst> <fkt> <bytes>"
      unsigned inst = 0, fkt = 0; int k = 0;
      sscanf(rest, "%x %x %n", &inst, &fkt, &k);
      unsigned char d[32]; unsigned n; hex(rest + k, d, &n);
      inject(0x82, (unsigned char)inst, 0x0101, 0x201f, (unsigned short)fkt, 0xD, d, n);
    } else if (!strcmp(cmd, "listen")) { g_listenOnly = true; g_setupSince = nowMs(); }
    else if (!strcmp(cmd, "step")) { g_fakeMs = (unsigned)strtoul(rest, 0, 10); setupStep(nowMs()); }
    else if (!strcmp(cmd, "try")) { askSizes(); measureBox(); drawClear(); printf("TRIED\n"); }   // what would send, if anything did
    else if (!strcmp(cmd, "learnt")) printf("LEARNT %d %d\n", g_learnt[0], g_learnt[1]);
    fflush(stdout);
  }
}
'''
# a 6WB-like set-up on 82/00 with its own numbering: frame 0x30, pictures 0x31/0x32, street 0x33, unit 0x34, distance 0x35
SETUP_00 = ['200 00 01 00 30', '22b 00 30 00 31 01 00 04', '22b 00 30 00 32 01 00 04', '22b 00 30 00 33 01 00 03',
            '22b 00 30 00 34 01 00 02', '22b 00 30 00 35 01 00 05']
# 82/02 (the windscreen HUD) with the F54's numbering
SETUP_02 = ['200 00 01 00 01', '22b 00 01 00 05 01 00 04', '22b 00 01 00 06 01 00 04', '22b 00 01 00 02 01 00 03',
            '22b 00 01 00 04 01 00 02', '22b 00 01 00 03 01 00 05']


class HudIssue13(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which('clang++'):
            raise unittest.SkipTest('clang++ not found')
        cls.tmp = tempfile.TemporaryDirectory(prefix='hud-13-')
        cls.dir = Path(cls.tmp.name)
        (cls.dir / 'h.cpp').write_text(HARNESS)
        cls.exe = cls.dir / 'h'
        subprocess.run(['clang++', '-std=c++11', '-w', '-DHUD_FAKE_CLOCK', '-DHUD_SWITCHES="%s/"' % cls.dir,
                        '-DHUD_PPS="%s/routeguidance"' % cls.dir, '-I', str(ROOT), '-I', str(ROOT / 'src'), '-o', str(cls.exe),
                        str(cls.dir / 'h.cpp')], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        # empty, as if never written: hud.h opens with the head unit's QNX flags (0x301: O_CREAT is 0x100 there, not on Linux), so
        # on the computer the files must exist to be written; an empty one reads as no map
        for f in ('hud_handles', 'hud_handles_2'):
            (self.dir / f).write_text('')

    def run_h(self, *cmds):
        r = subprocess.run([str(self.exe)], input='\n'.join(cmds) + '\n', capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.splitlines()

    @staticmethod
    def calls(out):
        res = []
        for l in out:
            p = l.split()
            if len(p) >= 2 and len(p[0]) == 2 and len(p[1]) == 3 and not l.startswith('#'):
                try:
                    res.append((int(p[0], 16), int(p[1], 16), bytes(int(x, 16) for x in p[2:])))
                except ValueError:
                    pass
        return res

    @staticmethod
    def line(out, head):
        return [l for l in out if l.startswith(head)]

    # ---- the HUD-only menu learns the set-up for mm-ipod ------------------------------------------------------------------------------
    def test_the_listener_keeps_the_navigations_set_up_for_mm_ipod(self):
        out = self.run_h('listen', *['setup 0 ' + s for s in SETUP_00], *['setup 2 ' + s for s in SETUP_02], 'learnt', 'step 1000',
                         'learnt')
        self.assertEqual(self.line(out, 'LEARNT'), ['LEARNT 1 1', 'LEARNT 0 0'])
        self.assertEqual((self.dir / 'hud_handles').read_text().split()[:6], ['48', '51', '53', '52', '49', '50'])
        self.assertEqual((self.dir / 'hud_handles_2').read_text().split()[:6], ['1', '2', '3', '4', '5', '6'])
        kept = [l for l in out if 'HUD-only: handles on 82/' in l and 'kept for mm-ipod' in l]
        self.assertEqual(len(kept), 2, out)
        self.assertFalse(self.calls(out), 'the listener sent something')

    def test_the_listener_never_sends(self):
        out = self.run_h('listen', 'model 1', 'try')
        self.assertIn('TRIED', out)
        self.assertEqual(self.calls(out), [])

    def test_no_set_up_in_two_minutes_is_said_once(self):
        out = self.run_h('listen', 'step 60000', 'step 121000', 'step 200000')
        said = [l for l in out if 'no set-up of the BMW navigation seen in 2 min' in l]
        self.assertEqual(len(said), 1, out)

    def test_mm_ipod_draws_on_the_kept_handles(self):
        self.run_h('listen', *['setup 0 ' + s for s in SETUP_00], *['setup 2 ' + s for s in SETUP_02], 'step 1000')
        out = self.run_h('model 1', 'car 3', 'load', 'detect', 'state', 'draw')         # mm-ipod's start: the kept maps
        self.assertIn('LAYOUT 6wb FELL 0 HANDLES 48 51 53 52 49 50 MIRROR 1 BOX 6wa', out)
        pics = {d[:2] for i, f, d in self.calls(out) if f == 0x21D and i == 0}
        self.assertEqual(pics, {bytes([0, 0x31])})                                    # the set-up's picture, not the profile's 0x1f
        copies = {d[:2] for i, f, d in self.calls(out) if f == 0x21D and i == 2}
        self.assertEqual(copies, {bytes([0, 5])})                                     # 82/02 with its own set-up's handles

    # ---- a 6WB only assumed, without the plane --------------------------------------------------------------------------------------
    def test_f30_6wb_without_the_plane_goes_to_the_6wa_layout(self):
        out = self.run_h('model 2', 'car 3', 'detect', 'state', 'measure', 'state', 'draw')
        st = self.line(out, 'LAYOUT')
        self.assertTrue(st[0].startswith('LAYOUT 6wb FELL 0 HANDLES 23 26 27 28 31 32'), st)   # the car type's 6WB profile first
        self.assertEqual(st[1], 'LAYOUT 6wa FELL 1 HANDLES 1 2 3 4 5 6 MIRROR 1 BOX fit 36 16 89 69')   # 126 x 77: as PR #13's box
        self.assertTrue([l for l in out if 'cluster layout 6WA after all' in l and '0x1f is 0 x 0' in l and '126 x 77' in l], out)
        taken = self.line(out, 'TAKEN')[0].split()
        self.assertGreater(int(taken[1]), 0)
        self.assertEqual(taken[3], '0')                                               # nothing refused on the 6WA picture
        pics = {d[:2] for i, f, d in self.calls(out) if f == 0x21D and i == 0}
        self.assertEqual(pics, {bytes([0, 5])})

    def test_plane_refused_goes_to_the_6wa_layout(self):
        out = self.run_h('model 3', 'car 2', 'detect', 'measure', 'state', 'draw', 'planeref', 'first', 'planeref', 'state',
                         'planeref', 'draw')
        st = self.line(out, 'LAYOUT')
        self.assertTrue(st[0].startswith('LAYOUT 6wb FELL 0'), st)                   # 0x1f unanswered: as before, the plane
        self.assertEqual(self.line(out, 'SWITCHED'), ['SWITCHED 0', 'SWITCHED 1', 'SWITCHED 0'])   # judged after the first picture, once
        self.assertEqual(st[1], 'LAYOUT 6wa FELL 1 HANDLES 1 2 3 4 5 6 MIRROR 0 BOX fit 36 16 89 69')
        self.assertEqual(self.line(out, 'TAKEN')[-1].split()[3], '0')
        self.assertTrue([l for l in out if 'refused' in l and 'took none' in l and 'picture 5 is 126 x 77' in l], out)

    def test_a_6wb_with_the_plane_is_left_alone(self):
        out = self.run_h('model 1', 'car 3', 'detect', 'measure', 'draw', 'first', 'planeref', 'state')
        self.assertTrue(self.line(out, 'LAYOUT')[0].startswith('LAYOUT 6wb FELL 0 HANDLES 23 26 27 28 31 32'), out)
        self.assertEqual(self.line(out, 'SWITCHED'), ['SWITCHED 0'])
        self.assertFalse([l for l in out if 'after all' in l])

    def test_a_silent_cluster_is_left_alone(self):
        out = self.run_h('model 0', 'car 3', 'detect', 'measure', 'draw', 'first', 'planeref', 'state')
        self.assertTrue(self.line(out, 'LAYOUT')[0].startswith('LAYOUT 6wb FELL 0'), out)

    def test_the_hud_layout_switch_is_left_alone(self):
        out = self.run_h('model 2', 'layoutsw', 'measure', 'draw', 'first', 'planeref', 'state')
        self.assertTrue(self.line(out, 'LAYOUT')[0].startswith('LAYOUT 6wb FELL 0'), out)

    def test_a_set_up_picture_that_is_not_the_plane(self):
        # the kept set-up says the picture is 5/6 and it answers 126 x 77: the 6WA geometry on the set-up's handles
        (self.dir / 'hud_handles').write_text('1 2 3 4 5 6 22\n')
        out = self.run_h('model 2', 'car 3', 'load', 'detect', 'measure', 'state')
        self.assertEqual(self.line(out, 'LAYOUT')[0], 'LAYOUT 6wa FELL 1 HANDLES 1 2 3 4 5 6 MIRROR 1 BOX fit 36 16 89 69')


if __name__ == '__main__':
    unittest.main()
