"""1.5.0, ghackt/Carplay-advanced-installer issue #16 (follow-up to #12): an F33 LCI with a 6WB cluster and a windscreen HUD,
hud_linewidth 1, hud_box_1 37 0 195 158, hud_box_2 24 0 96 72, 1.4.9: lane arrows with inner outlines and rough edges with small bits
sticking out, on the cluster and the HUD. The shapes themselves are tested in test_hud_shapes.py (test_issue16_*); here what src/hud.h
sends after scaling them into the cluster's and the HUD's boxes (call, cleanMapped), with the DSI stream stubbed:
  * points that a box's scaling puts together, spikes and half-pixel teeth are out of the AddPolygon sent, its count and length fixed,
    the closed outline (type 2) still ending on its first point;
  * an outline of more than 73 points (over 300 bytes) is still mapped into hud_box_1 and still copied to the HUD (1.4.9 sent it
    unmapped and did not copy it)."""
import math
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
static void sCtor(void *, void *, void *, int, unsigned, unsigned, unsigned id, const void *, const void *, int) { g_id = id; }
static void sWrite(void *, const void *pv, unsigned n) {
  const unsigned char *p = (const unsigned char *)pv;
  if (g_id != kReqProcessMessage || n < 36) return;
  unsigned char inst = p[21];
  unsigned short fkt = p[22] | p[23] << 8;
  unsigned dn = p[32] | p[33] << 8 | p[34] << 16 | (unsigned)p[35] << 24;
  printf("%02x %03x", inst, fkt);
  for (unsigned i = 0; i < dn && 36 + i < n; i++) printf(" %02x", p[36 + i]);
  printf("\n");
}
static int sSend(void *, int) { return 0; }
static void sDtor(void *) {}
static void logLine(const char *m) { printf("# %s\n", m); }
int main() {
  g_log = logLine;
  S.streamCtor = sCtor; S.streamWrite = sWrite; S.streamSend = sSend; S.streamDtor = sDtor;
  static char cli[0x400];
  g_cli = cli; g_attached = 1; g_registered = 1; g_client = 7; g_self = 0x205e; g_host = 0x0101; g_hostOf[0] = 0x0101;
  g_hostOf[1] = 0x0102;
  char line[4096];
  while (fgets(line, sizeof line, stdin)) {
    line[strcspn(line, "\n")] = 0;
    char cmd[16] = "";
    sscanf(line, "%15s", cmd);
    const char *rest = strchr(line, ' ') ? strchr(line, ' ') + 1 : "";
    if (!strcmp(cmd, "6wb")) { use6wb("test"); g_inst = 0; g_mirror = 1; }
    else if (!strcmp(cmd, "box1")) { sscanf(rest, "%d %d %d %d", &g_box1.x0, &g_box1.y0, &g_box1.x1, &g_box1.y1); }
    else if (!strcmp(cmd, "box2")) { sscanf(rest, "%d %d %d %d", &g_box2.x0, &g_box2.y0, &g_box2.x1, &g_box2.y1); g_box2Mode = 1; }
    else if (!strcmp(cmd, "poly")) {  // "poly <type> x,y x,y ...": one AddPolygon on the picture buffer, as polygon() builds it
      static unsigned char d[600]; unsigned k = 0; int type = atoi(rest);
      const char *q = strchr(rest, ' ');
      d[0] = (unsigned char)(hBufA >> 8); d[1] = (unsigned char)hBufA; d[2] = 0; d[3] = 1; d[4] = (unsigned char)type;
      while (q && *q) {
        while (*q == ' ') q++;
        if (!*q) break;
        int x, y, used = 0;
        if (sscanf(q, "%d,%d%n", &x, &y, &used) != 2) break;
        d[6 + 4 * k] = (unsigned char)(x >> 8); d[7 + 4 * k] = (unsigned char)x; d[8 + 4 * k] = (unsigned char)(y >> 8);
        d[9 + 4 * k] = (unsigned char)y; k++; q += used;
      }
      d[5] = (unsigned char)k;
      call(kAddPolygon, d, 6 + 4 * k);
    }
    fflush(stdout);
  }
}
'''


class HudIssue16(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which('clang++'):
            raise unittest.SkipTest('clang++ not found')
        cls.tmp = tempfile.TemporaryDirectory(prefix='hud-16-')
        d = Path(cls.tmp.name)
        (d / 'h.cpp').write_text(HARNESS)
        cls.exe = d / 'h'
        subprocess.run(['clang++', '-std=c++11', '-w', '-DHUD_FAKE_CLOCK', '-DHUD_SWITCHES="%s/"' % d, '-DHUD_PPS="%s/rg"' % d,
                        '-I', str(ROOT), '-I', str(ROOT / 'src'), '-o', str(cls.exe), str(d / 'h.cpp')], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def polys(self, *cmds):
        """the AddPolygons sent: (instance, type, [points])"""
        r = subprocess.run([str(self.exe)], input='\n'.join(cmds) + '\n', capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = []
        for l in r.stdout.splitlines():
            p = l.split()
            if len(p) > 7 and p[1] == '21d':
                b = [int(x, 16) for x in p[2:]]
                k = b[5]
                self.assertEqual(len(b), 6 + 4 * k, l)                                 # the count fits the length
                pts = [(b[6 + 4 * i] << 8 | b[7 + 4 * i], b[8 + 4 * i] << 8 | b[9 + 4 * i]) for i in range(k)]
                out.append((int(p[0], 16), b[4], pts))
        return out

    @staticmethod
    def flaws(pts, closed):
        if closed:
            pts = pts[:-1]
        n, out = len(pts), []
        for i in range(n):
            a, b, c = pts[i - 1], pts[i], pts[(i + 1) % n]
            if b == c:
                out.append(('repeated', b))
            cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if abs(cr) <= 1:
                out.append(('flat or half-pixel tooth', b))
        return out

    def test_scaling_leaves_no_bumps(self):
        # an outline with what the HUD's 0.72 px a unit makes of close points (they fall together), and a spike and a tooth outright
        pts = '66,18 67,18 68,18 120,18 121,19 122,18 166,18 166,80 150,80 166,80 166,143 66,143'
        for t in (3, 2):
            closed = t == 2
            q = pts + (' 66,18' if closed else '')
            with self.subTest(type=t):
                sent = self.polys('6wb', 'box1 37 0 195 158', 'box2 24 0 96 72', 'poly %d %s' % (t, q))
                self.assertEqual(sorted(i for i, _, _ in sent), [0, 2])                 # the cluster and the copy for the HUD
                for inst, typ, p in sent:
                    self.assertEqual(typ, t)
                    self.assertEqual(self.flaws(p, closed), [], (inst, p))
                    if closed:
                        self.assertEqual(p[0], p[-1])
                    self.assertGreaterEqual(len(p) - closed, 4)
                    xs, ys = [x for x, _ in p], [y for _, y in p]
                    if inst == 0:                                                       # into hud_box_1: 37..195
                        self.assertEqual((min(xs), max(xs)), (37, 195))
                    else:                                                               # into hud_box_2: 24..96
                        self.assertEqual((min(xs), max(xs)), (24, 96))

    def test_nothing_to_clean_is_sent_as_it_was(self):
        sent = self.polys('6wb', 'box1 37 0 195 158', 'box2 24 0 96 72', 'poly 3 66,18 166,18 166,143 66,143')
        self.assertEqual([p for i, _, p in sent if i == 0], [[(37, 0), (195, 0), (195, 158), (37, 158)]])

    def test_a_long_outline_is_mapped_and_copied(self):
        # 90 points (366 bytes; the closed outline 91): 1.4.9 mapped and copied only up to 300 bytes (73 points)
        pts = ' '.join('%d,%d' % (round(116 + 48 * math.cos(2 * math.pi * i / 90)), round(80 + 60 * math.sin(2 * math.pi * i / 90)))
                       for i in range(90))
        for t in (3, 2):
            with self.subTest(type=t):
                q = pts + (' %s' % pts.split()[0] if t == 2 else '')
                sent = self.polys('6wb', 'box1 37 0 195 158', 'box2 24 0 96 72', 'poly %d %s' % (t, q))
                self.assertEqual(sorted(i for i, _, _ in sent), [0, 2])
                for inst, _, p in sent:
                    xs = [x for x, _ in p]
                    lo, hi = (37, 195) if inst == 0 else (24, 96)
                    self.assertTrue(lo <= min(xs) and max(xs) <= hi, (inst, min(xs), max(xs)))   # mapped, not the plane's 68..164 as is
                    self.assertGreater(len(p), 20)


if __name__ == '__main__':
    unittest.main()
