"""1.5.2 (st1ng issue #41): src/hud.h on a MINI F56 (NBT Evo ID6, HMI ID5_2111-540, factory digital cluster, no windscreen HUD)
whose HUDTerminal 82/00 refuses every call sent with DSI transmission type 0 with ErrorAck code 41 ("not available"; the issue's
hud-probe: "fkt c04 op 9 len 3: 00 05 41" for all 128 size questions) and draws what is sent with 4 (the reporter's build, photos).
Built for the computer with the DSI stream stubbed and fake clusters answering:
  * the F56: refuses 0 with code 41, takes 4 (and answers the size question with 4, or not at all: the reporter's run had no answer);
  * an F54 (car-verified with 0): takes 0, and refuses 4 with code 41 here, the worst case for it: it must never switch;
  * a terminal refusing both with code 41.
What is checked:
  * measureBox: the size refused with code 41 is asked again with 4; answered, or not answered at all, the drawing goes with 4;
  * txRule: 3 calls refused with code 41 and none taken -> the other type, at most twice a session (0 -> 4 -> 0);
  * the switch file hud_tx "0" / "4" fixes the type; hud_tx_found keeps a 4 the terminal took, a 0 it took removes it;
  * the copies to 82/02 and the test channel ("tx 0" / "tx 4" lines) go with the type; AudioMaster keeps 0;
  * refusedSwitch (a 6WB taken for its refused 6WA handles) waits while code 41 points at the type;
  * the error code is read from ErrorAck [handle][code] and Error [code]."""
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
// 1 the F56: tx 0 refused with code 41; tx 4: sizes answered in the [h] form (120 x 72 for 5..8, 0 x 0 else), the [h][01] form
//   refused with 05, drawing taken
// 2 the F56 without any answer to the size question with 4 (drawing with 4 taken)
// 3 an F54: tx 0 as the car (sizes in the [h] form, [h][01] refused with 05, drawing taken); tx 4 refused with code 41
// 4 a terminal refusing both types with code 41
static int g_model;
static int g_echoTx;  // the answers carry the request's transmission type (else 0, as in the other tests)
static void inject(unsigned tx, unsigned char fb, unsigned char inst, unsigned short src, unsigned short dst, unsigned short fkt,
                   unsigned char op, const unsigned char *d, unsigned n) {
  static unsigned char m[400];
  memset(m, 0, sizeof m);
  m[0] = (unsigned char)tx;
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
static void sWrite(void *, const void *pv, unsigned n) {
  const unsigned char *p = (const unsigned char *)pv;
  if (g_id != kReqProcessMessage || n < 36) return;
  unsigned tx = p[4] | p[5] << 8;
  unsigned short dst = p[16] | p[17] << 8;
  unsigned char fb = p[20], inst = p[21];
  unsigned short fkt = p[22] | p[23] << 8;
  unsigned dn = p[32] | p[33] << 8 | p[34] << 16 | (unsigned)p[35] << 24;
  const unsigned char *d = p + 36;
  printf("%u %02x %02x %03x", tx, fb, inst, fkt);
  for (unsigned i = 0; i < dn && 36 + i < n; i++) printf(" %02x", d[i]);
  printf("\n");
  if (fb != 0x82) return;
  unsigned rtx = g_echoTx ? tx : 0;
  inject(0, 0x82, inst, 0x2000, dst, fkt, 6, d, dn);  // the call itself, back to every subscriber with the head unit's address
  unsigned h = dn >= 2 ? (unsigned)(d[0] << 8 | d[1]) : 0;
  bool refuse41 = (g_model == 1 || g_model == 2) ? tx == 0 : g_model == 3 ? tx == 4 : g_model == 4;
  if (refuse41) {
    const unsigned char e[3] = { d[0], d[1], 0x41 };
    inject(rtx, 0x82, inst, dst, g_self, fkt, 9, e, 3);
    return;
  }
  if (fkt == 0xC04) {
    if (g_model == 2) return;  // no answer to the size question
    if (dn == 3) {
      const unsigned char e[3] = { d[0], d[1], 0x05 };  // the [h][01] form: invalid length, as the F54
      inject(rtx, 0x82, inst, dst, g_self, fkt, 9, e, 3);
      return;
    }
    unsigned w = h >= 5 && h <= 8 ? 120 : 0, ht = h >= 5 && h <= 8 ? 72 : 0;
    const unsigned char a[6] = { d[0], d[1], (unsigned char)(w >> 8), (unsigned char)w, (unsigned char)(ht >> 8), (unsigned char)ht };
    inject(rtx, 0x82, inst, dst, g_self, fkt, 0xD, a, 6);
    return;
  }
  inject(rtx, 0x82, inst, dst, g_self, fkt, 0xD, d, dn < 8 ? dn : 8);
}
static int sSend(void *, int) { return 0; }
static void sDtor(void *) {}
static void logLine(const char *m) { printf("# %s\n", m); }
static void state() {
  printf("STATE tx %u fixed %d switches %u kept %u t41 %u taken %u box %d guess %d 6wb %d\n", g_tx, g_txFixed, g_txSwitches, g_txKept,
         g_tx41, g_txTaken, g_boxMode, g_layoutGuess, g_6wb);
}
int main() {
  g_log = logLine;
  S.streamCtor = sCtor; S.streamWrite = sWrite; S.streamSend = sSend; S.streamDtor = sDtor;
  static char cli[0x400];
  g_cli = cli; g_attached = 1; g_registered = 1; g_client = 7; g_self = 0x205b; g_host = 0x0101; g_hostOf[0] = 0x0101;
  g_amHost = 0x0100;
  g_concave = true;
  char line[256];
  while (fgets(line, sizeof line, stdin)) {
    line[strcspn(line, "\n")] = 0;
    char cmd[16] = ""; unsigned a = 0;
    sscanf(line, "%15s %x", cmd, &a);
    if (!strcmp(cmd, "clock")) g_fakeMs = (unsigned)strtoul(line + 6, 0, 10);
    else if (!strcmp(cmd, "model")) g_model = (int)a;
    else if (!strcmp(cmd, "echotx")) g_echoTx = (int)a;
    else if (!strcmp(cmd, "debug")) g_hudDebug = 1;
    else if (!strcmp(cmd, "switches")) { chooseBox(); state(); }
    else if (!strcmp(cmd, "readtx")) { readTx(); state(); }
    else if (!strcmp(cmd, "detect")) { detectLayout(); state(); }
    else if (!strcmp(cmd, "measure")) { measureBox(); state(); }
    else if (!strcmp(cmd, "rule")) { printf("SWITCHED %d\n", txRule()); state(); }
    else if (!strcmp(cmd, "keep")) { txKeep(); state(); }
    else if (!strcmp(cmd, "guess")) g_layoutGuess = 1;
    else if (!strcmp(cmd, "refused")) { printf("SWITCHED %d\n", refusedSwitch()); state(); }
    else if (!strcmp(cmd, "two")) { g_hostOf[1] = 0x0102; g_mirror = 1; }
    else if (!strcmp(cmd, "vol")) volume(1);
    else if (!strcmp(cmd, "clear")) drawClear();
    else if (!strcmp(cmd, "run")) runCmds();
    else if (!strcmp(cmd, "err")) {  // err <op> <bytes...>: the error code read from a refusal
      unsigned op = 0, b[8], k = 0; char *q = line + 4;
      op = (unsigned)strtoul(q, &q, 16);
      while (k < 8) { char *e; unsigned v = (unsigned)strtoul(q, &e, 16); if (e == q) break; b[k++] = v; q = e; }
      unsigned char d[8]; for (unsigned i = 0; i < k; i++) d[i] = (unsigned char)b[i];
      printf("CODE %02x\n", errCode((unsigned char)op, d, k));
    } else if (!strcmp(cmd, "draw")) {
      static Guide g; memset(&g, 0, sizeof g); g.active = true; g.type = 3;
      copyS(g.road, sizeof g.road, "Main St");
      drawManeuver(g, "170", "m");
      state();
    }
    fflush(stdout);
  }
}
'''


class HudIssue41(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which('clang++'):
            raise unittest.SkipTest('clang++ not found')
        cls.tmp = tempfile.TemporaryDirectory(prefix='hud-41-')
        cls.dir = Path(cls.tmp.name)
        (cls.dir / 'h.cpp').write_text(HARNESS)
        cls.exe = cls.dir / 'h'
        subprocess.run(['clang++', '-std=c++11', '-w', '-DHUD_FAKE_CLOCK', '-DHUD_SWITCHES="%s/"' % cls.dir,
                        '-DHUD_PPS="%s/routeguidance"' % cls.dir, '-DHUD_CMD="%s/hudcmd"' % cls.dir, '-I', str(ROOT), '-I',
                        str(ROOT / 'src'), '-o', str(cls.exe), str(cls.dir / 'h.cpp')], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        for f in ('hud_tx', 'hud_handles', 'hud_handles_2', 'hudcmd'):
            (self.dir / f).unlink(missing_ok=True)
        # hud.h opens with the head unit's QNX flags (0x301: O_CREAT is 0x100 there, not on Linux), so on the computer the file must
        # exist to be written; an empty one reads as nothing kept
        (self.dir / 'hud_tx_found').write_text('')

    def run_h(self, *cmds):
        r = subprocess.run([str(self.exe)], input='\n'.join(cmds) + '\n', capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.splitlines()

    @staticmethod
    def calls(out, start=0):
        """the calls sent after line start: (transmission, fblock, instance, function, bytes)"""
        res = []
        for l in out[start:]:
            p = l.split()
            if len(p) >= 4 and p[0].isdigit() and len(p[1]) == 2 and len(p[2]) == 2 and len(p[3]) == 3:
                res.append((int(p[0]), int(p[1], 16), int(p[2], 16), int(p[3], 16), bytes(int(x, 16) for x in p[4:])))
        return res

    @staticmethod
    def states(out):
        res = []
        for l in out:
            if l.startswith('STATE '):
                p = l.split()
                res.append({p[i]: int(p[i + 1]) for i in range(1, len(p) - 1, 2)})
        return res

    @staticmethod
    def index(out, head):
        return [i for i, l in enumerate(out) if l.startswith(head)]

    def found(self):
        return (self.dir / 'hud_tx_found').read_text()

    # ---- the F56 ----
    def test_f56_size_refused_with_41_asked_with_4_and_drawn_with_4(self):
        out = self.run_h('model 1', 'switches', 'measure', 'draw', 'keep')
        st = self.states(out)
        self.assertEqual((st[0]['tx'], st[0]['fixed'], st[0]['switches']), (0, 0, 0))
        self.assertEqual((st[1]['tx'], st[1]['switches']), (4, 1))
        c04 = [(tx, d) for tx, fb, _, f, d in self.calls(out) if f == 0xC04]
        self.assertEqual(c04, [(0, b'\x00\x05'), (0, b'\x00\x05\x01'), (4, b'\x00\x05'), (4, b'\x00\x05\x01')])
        self.assertTrue(any('refused with code 41 (not available) with transmission type 0: asked with 4' in l for l in out), out)
        self.assertTrue(any('transmission type 4 instead of 0 on HUDTerminal 82/00' in l for l in out), out)
        self.assertTrue(any('picture buffer 5 is 120 x 72' in l for l in out), out)
        self.assertEqual(st[1]['box'], 1)  # fitted: the MINI box (35,15)-(85,65)
        drawn = self.calls(out, self.index(out, 'STATE ')[1])
        self.assertTrue(drawn)
        self.assertEqual({tx for tx, _, _, _, _ in drawn}, {4})
        self.assertGreater(st[2]['taken'], 0)
        self.assertEqual(st[2]['t41'], 0)
        self.assertEqual(st[3]['kept'], 4)
        self.assertEqual(self.found(), '4\n')
        self.assertTrue(any('takes transmission type 4: kept in hud_tx_found' in l for l in out), out)

    def test_f56_no_size_answer_with_4_still_draws_with_4(self):
        """the reporter's run: no answer for the picture buffer's size with 4, and the guidance showed"""
        out = self.run_h('model 2', 'switches', 'measure', 'draw', 'rule', 'keep')
        st = self.states(out)
        self.assertEqual((st[1]['tx'], st[1]['switches']), (4, 1))
        self.assertTrue(any('the other type had no answer' in l for l in out), out)
        self.assertTrue(any('no answer for the picture buffer 5' in l for l in out), out)
        self.assertEqual(st[1]['box'], 0)  # the box stays (no HMI_BRAND here: the 6WA box; a MINI keeps the MINI box)
        self.assertEqual({tx for tx, _, _, _, _ in self.calls(out, self.index(out, 'STATE ')[1])}, {4})
        self.assertEqual(st[3]['switches'], 1)  # taken: no switch back
        self.assertEqual(self.found(), '4\n')

    def test_f56_drawing_refused_switches_without_the_size_question(self):
        """the backstop: the size question not asked (or its answers mixed up), the picture refused with code 41 and none taken"""
        out = self.run_h('model 1', 'switches', 'draw', 'rule', 'draw', 'rule', 'keep')
        st = self.states(out)
        self.assertEqual(st[1]['tx'], 0)
        self.assertGreaterEqual(st[1]['t41'], 3)
        self.assertEqual(st[1]['taken'], 0)
        self.assertEqual((st[2]['tx'], st[2]['switches'], st[2]['t41']), (4, 1, 0))
        self.assertTrue(any('refused' in l and 'calls with code 41, not available, and took none' in l for l in out), out)
        second = self.calls(out, self.index(out, 'SWITCHED 1')[0])
        self.assertTrue(second)
        self.assertEqual({tx for tx, _, _, _, _ in second}, {4})
        self.assertEqual(self.states(out)[4]['switches'], 1)
        self.assertEqual(self.found(), '4\n')
        # the next picture gets its own summary line (re-armed by the switch)
        self.assertGreater(self.states(out)[3]['taken'], 0)

    def test_kept_4_used_at_the_next_start(self):
        (self.dir / 'hud_tx_found').write_text('4\n')
        out = self.run_h('model 1', 'switches', 'measure', 'draw')
        st = self.states(out)
        self.assertEqual((st[0]['tx'], st[0]['kept'], st[0]['fixed']), (4, 4, 0))
        self.assertTrue(any('transmission type 4 (automatic, kept in hud_tx_found' in l for l in out), out)
        self.assertEqual({tx for tx, _, _, _, _ in self.calls(out)}, {4})
        self.assertEqual(st[2]['switches'], 0)

    def test_copies_go_with_the_same_type_and_audiomaster_keeps_0(self):
        out = self.run_h('model 1', 'switches', 'two', 'measure', 'draw', 'vol')
        drawn = self.calls(out, self.index(out, 'STATE ')[1])
        copies = [c for c in drawn if c[1] == 0x82 and c[2] == 2]
        self.assertTrue(copies)
        self.assertEqual({tx for tx, _, _, _, _ in copies}, {4})
        vol = [c for c in self.calls(out) if c[1] == 0x20]
        self.assertEqual([(tx, f) for tx, _, _, f, _ in vol], [(0, 0x200)])

    def test_echoed_answer_type_is_logged(self):
        out = self.run_h('model 1', 'echotx 1', 'debug', 'switches', 'measure')
        self.assertTrue(any('>205b tx 4 fkt c04 op d' in l for l in out), out)
        self.assertTrue(any('0101>205b fkt c04 op 9 len 3: 00 05 41' in l for l in out), out)  # the refusals of 0, always logged
        self.assertEqual(self.states(out)[1]['tx'], 4)

    # ---- cars that take 0 ----
    def test_f54_never_switches(self):
        """an F54 (0 car-verified), refusing 4 with code 41 here: the layout probe's size questions with 4 are refused, nothing changes"""
        out = self.run_h('model 3', 'switches', 'detect', 'measure', 'draw', 'rule', 'keep', 'clear', 'rule')
        st = self.states(out)
        for s in st:
            self.assertEqual((s['tx'], s['switches']), (0, 0), out)
        detect = [(tx, f) for tx, _, _, f, _ in self.calls(out, 0)[:8]]
        self.assertIn((4, 0xC04), detect)  # askSizes still asks with both
        after = self.calls(out, self.index(out, 'STATE ')[1])
        self.assertTrue(after)
        self.assertEqual({tx for tx, _, _, _, _ in after}, {0})
        self.assertTrue(any('picture buffer 5 is 120 x 72' in l for l in out), out)
        self.assertEqual(self.found(), '')
        self.assertFalse(any('instead of' in l for l in out), out)

    def test_kept_4_on_a_terminal_that_takes_0_goes_back_and_is_removed(self):
        (self.dir / 'hud_tx_found').write_text('4\n')
        out = self.run_h('model 3', 'switches', 'measure', 'draw', 'keep')
        st = self.states(out)
        self.assertEqual(st[0]['tx'], 4)
        self.assertEqual((st[1]['tx'], st[1]['switches']), (0, 1))
        self.assertTrue(any('transmission type 0 instead of 4' in l for l in out), out)
        self.assertEqual({tx for tx, _, _, _, _ in self.calls(out, self.index(out, 'STATE ')[1])}, {0})
        self.assertFalse((self.dir / 'hud_tx_found').exists())
        self.assertEqual(st[3]['kept'], 0)
        self.assertTrue(any('takes transmission type 0: hud_tx_found removed' in l for l in out), out)

    # ---- neither type ----
    def test_both_refused_switches_twice_at_most(self):
        out = self.run_h('model 4', 'switches', 'measure', 'draw', 'rule', 'draw', 'rule', 'draw', 'rule', 'keep')
        st = self.states(out)
        self.assertEqual((st[1]['tx'], st[1]['switches']), (0, 0))  # the size refused with 41 with both: no switch
        self.assertTrue(any('refused with code 41 with transmission type 4 too: type 0 stays' in l for l in out), out)
        self.assertEqual([s['tx'] for s in st[3::2]], [4, 0, 0])
        self.assertEqual([s['switches'] for s in st[3::2]], [1, 2, 2])
        self.assertEqual([l for l in out if l.startswith('SWITCHED')], ['SWITCHED 1', 'SWITCHED 1', 'SWITCHED 0'])
        self.assertEqual(self.found(), '')

    # ---- the switch file ----
    def test_hud_tx_0_fixes_0(self):
        (self.dir / 'hud_tx').write_text('0\n')
        out = self.run_h('model 1', 'switches', 'measure', 'draw', 'rule', 'keep')
        st = self.states(out)
        self.assertEqual((st[0]['tx'], st[0]['fixed']), (0, 1))
        self.assertTrue(any('transmission type 0 (switch hud_tx)' in l for l in out), out)
        self.assertEqual({tx for tx, _, _, _, _ in self.calls(out)}, {0})
        self.assertEqual([l for l in out if l.startswith('SWITCHED')], ['SWITCHED 0'])
        self.assertEqual(self.found(), '')

    def test_hud_tx_4_fixes_4(self):
        (self.dir / 'hud_tx').write_text('4')
        out = self.run_h('model 3', 'switches', 'measure', 'draw', 'rule', 'keep')
        st = self.states(out)
        self.assertEqual((st[0]['tx'], st[0]['fixed']), (4, 1))
        self.assertEqual({tx for tx, _, _, _, _ in self.calls(out)}, {4})
        self.assertEqual(st[-1]['switches'], 0)
        self.assertEqual(self.found(), '')  # nothing kept: the switch decides

    def test_hud_tx_auto_and_unknown_words(self):
        (self.dir / 'hud_tx').write_text('auto\n')
        out = self.run_h('readtx')
        self.assertEqual((self.states(out)[0]['tx'], self.states(out)[0]['fixed']), (0, 0))
        self.assertFalse(any('ignored' in l for l in out), out)
        (self.dir / 'hud_tx').write_text('2\n')
        out = self.run_h('readtx')
        self.assertEqual((self.states(out)[0]['tx'], self.states(out)[0]['fixed']), (0, 0))
        self.assertTrue(any('hud_tx: only 0, 4 or auto are known, ignored' in l for l in out), out)
        (self.dir / 'hud_tx').write_text('40\n')
        out = self.run_h('readtx')
        self.assertEqual(self.states(out)[0]['fixed'], 0)

    # ---- the test channel ----
    def test_test_channel_tx_lines(self):
        (self.dir / 'hudcmd').write_text('c04 0005\ntx 4\nc04 0005\n204 000101\ntx 0\n204 000100\ntx 7\nc04 0006\n')
        out = self.run_h('model 3', 'switches', 'run')
        got = [(tx, f, d) for tx, fb, _, f, d in self.calls(out)]
        self.assertEqual(got, [(0, 0xC04, b'\x00\x05'), (4, 0xC04, b'\x00\x05'), (4, 0x204, b'\x00\x01\x01'),
                               (0, 0x204, b'\x00\x01\x00'), (0, 0xC04, b'\x00\x06')])
        self.assertTrue(any('test channel: transmission type 4 for the calls below' in l for l in out), out)
        self.assertTrue(any('"tx" takes 0 or 4, line skipped' in l for l in out), out)
        # the F54 refused the 204 sent with 4 with code 41: a test batch with another type is not counted
        st = self.states(out)
        self.assertEqual(st[0]['tx'], 0)
        out = self.run_h('model 3', 'switches', 'run', 'rule')
        self.assertEqual(self.states(out)[-1]['t41'], 0)

    def test_test_channel_uses_the_type_in_use(self):
        out = self.run_h('model 1', 'switches', 'measure')
        self.assertEqual(self.states(out)[-1]['tx'], 4)
        (self.dir / 'hudcmd').write_text('204 000101\n')
        (self.dir / 'hud_tx').write_text('4\n')
        out = self.run_h('model 1', 'switches', 'run')
        self.assertEqual([(tx, f) for tx, _, _, f, _ in self.calls(out)], [(4, 0x204)])

    # ---- the layout checks wait ----
    def test_refused_switch_waits_while_code_41_points_at_the_type(self):
        out = self.run_h('model 1', 'switches', 'guess', 'draw', 'refused', 'rule', 'refused')
        self.assertEqual([l for l in out if l.startswith('SWITCHED')], ['SWITCHED 0', 'SWITCHED 1', 'SWITCHED 0'])
        st = self.states(out)
        self.assertEqual(st[-1]['6wb'], 0)
        self.assertEqual(st[-1]['guess'], 1)  # still the 6WA guess: the picture is drawn again with 4
        self.assertFalse(any('the 6WB layout' in l for l in out), out)

    def test_error_codes(self):
        out = self.run_h('err 9 00 05 41', 'err f 41 01', 'err 9 06 01', 'err 9 00 05 05', 'err f')
        self.assertEqual([l for l in out if l.startswith('CODE')], ['CODE 41', 'CODE 41', 'CODE 06', 'CODE 05', 'CODE 00'])


if __name__ == '__main__':
    unittest.main()
