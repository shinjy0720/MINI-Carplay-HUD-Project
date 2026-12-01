"""1.5.3 (ghackt/Carplay-advanced-installer issue #45): src/hud.h on a MINI F56 with the factory HUD (HMI ID5_2103-520-2051A Build 37,
HUD-only from the phone app, MOST HUDTerminal, no Ethernet KOMBI). With 1.5.2 and "Car and HUD type > MINI" the HUD stayed dark; the
issue has the install log only (no HUD log). What 1.5.3 adds, built for the computer with the DSI stream stubbed and fake terminals:
  * car type "MINI + HUD" (hud_car mini_hud): the MINI box and the 6WA layout as "MINI", and every drawing call also on the other
    HUDTerminal whenever the registry has one (82/00 drawn on, 82/02 if it is the only one); hud_inst still decides over it;
    "MINI" alone keeps 1.5.2's behaviour (copies only from a set-up);
  * the transmission type when the terminal answers nothing: with 0, after the first picture's summary, no answer of any kind
    while our calls are seen going out on MOST -> 4, once (never from 4, never a second switch; not without the echoes, not when
    the size question with 0 was answered, not with hud_tx fixed);
  * the debug line shows the DSI variant tag / value when they are not the plain 2 / 0."""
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
// 1 an F54-like terminal: answers with 0 (sizes in the [h] form: 120 x 72 for 5..8), refuses 4 with code 41
// 5 silent with 0 (the call comes back on MOST, no answer at all), answers with 4 (as model 1)
// 6 silent with 0 and with 4 (the F56 of issue #41 drew with 4 and answered nothing)
// 7 answers the size question with 0, silent for the drawing calls with 0; answers 4
static int g_model = 1;
static int g_noEcho;  // our calls do not come back (no proof that they went out)
static void inject(unsigned tx, unsigned char fb, unsigned char inst, unsigned short src, unsigned short dst, unsigned short fkt,
                   unsigned char op, const unsigned char *d, unsigned n, unsigned vt = 2, unsigned vv = 0) {
  static unsigned char m[400];
  memset(m, 0, sizeof m);
  m[0] = (unsigned char)tx;
  m[4] = (unsigned char)vt;
  m[8] = (unsigned char)vv;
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
// the MOST registry: HUDTerminal 82/00 and 82/02 at the devices given (0: not there)
static void registry(unsigned short d0, unsigned short d2) {
  static unsigned char m[64];
  memset(m, 0, sizeof m);
  unsigned cnt = 0;
  unsigned char *e = m + 4;
  if (d0) { e[0] = (unsigned char)d0; e[1] = (unsigned char)(d0 >> 8); e[2] = 0x00; e[3] = 0x82; e += 4; cnt++; }
  if (d2) { e[0] = (unsigned char)d2; e[1] = (unsigned char)(d2 >> 8); e[2] = 0x02; e[3] = 0x82; e += 4; cnt++; }
  m[0] = (unsigned char)cnt;
  static char is[0x50];
  memset(is, 0, sizeof is);
  *(unsigned *)(is + 0x48) = kAttrRegistry;
  *(unsigned *)(is + 0x08) = (unsigned)(e - m);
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
  if (!g_noEcho)
    inject(0, 0x82, inst, 0x2000, dst, fkt, 6, d, dn);  // the call itself, back to every subscriber with the head unit's address
  unsigned h = dn >= 2 ? (unsigned)(d[0] << 8 | d[1]) : 0;
  bool silent = (g_model == 5 && tx == 0) || g_model == 6 || (g_model == 7 && tx == 0 && fkt != 0xC04);
  if (silent) return;
  if (g_model == 1 && tx == 4) {
    const unsigned char e[3] = { d[0], d[1], 0x41 };
    inject(0, 0x82, inst, dst, g_self, fkt, 9, e, 3);
    return;
  }
  if (fkt == 0xC04) {
    if (dn == 3) {
      const unsigned char e[3] = { d[0], d[1], 0x05 };  // the [h][01] form: invalid length, as the F54
      inject(0, 0x82, inst, dst, g_self, fkt, 9, e, 3);
      return;
    }
    unsigned w = h >= 5 && h <= 8 ? 120 : 0, ht = h >= 5 && h <= 8 ? 72 : 0;
    const unsigned char a[6] = { d[0], d[1], (unsigned char)(w >> 8), (unsigned char)w, (unsigned char)(ht >> 8), (unsigned char)ht };
    inject(0, 0x82, inst, dst, g_self, fkt, 0xD, a, 6);
    return;
  }
  inject(0, 0x82, inst, dst, g_self, fkt, 0xD, d, dn < 8 ? dn : 8);
}
static int sSend(void *, int) { return 0; }
static void sDtor(void *) {}
static void logLine(const char *m) { printf("# %s\n", m); }
static void state() {
  printf("STATE tx %u fixed %d switches %u taken %u t41 %u other %u echoes %u car %d box %d inst %u host %u mirror %d mfixed %d "
         "ifixed %d mhost %u\n", g_tx, g_txFixed, g_txSwitches, g_txTaken, g_tx41, g_txOther, g_echoes, g_car, g_boxMode, g_inst,
         g_host, g_mirror, g_mirrorFixed, g_instFixed, mirrorHost());
}
int main() {
  g_log = logLine;
  S.streamCtor = sCtor; S.streamWrite = sWrite; S.streamSend = sSend; S.streamDtor = sDtor;
  static char cli[0x400];
  g_cli = cli; g_attached = 1; g_registered = 1; g_client = 7; g_self = 0x205b;
  g_amHost = 0x0100;
  g_concave = true;
  char line[256];
  while (fgets(line, sizeof line, stdin)) {
    line[strcspn(line, "\n")] = 0;
    char cmd[16] = ""; unsigned a = 0, b = 0;
    sscanf(line, "%15s %x %x", cmd, &a, &b);
    if (!strcmp(cmd, "clock")) g_fakeMs = (unsigned)strtoul(line + 6, 0, 10);
    else if (!strcmp(cmd, "model")) g_model = (int)a;
    else if (!strcmp(cmd, "noecho")) g_noEcho = 1;
    else if (!strcmp(cmd, "debug")) g_hudDebug = 1;
    else if (!strcmp(cmd, "registry")) { registry((unsigned short)a, (unsigned short)b); state(); }
    else if (!strcmp(cmd, "switches")) { chooseBox(); state(); }
    else if (!strcmp(cmd, "probeclear")) { readCar(); readInst(); readTx(); loadKept(); state(); }  // probe.cpp clearMost's steps
    else if (!strcmp(cmd, "clear")) { drawClear(); state(); }
    else if (!strcmp(cmd, "detect")) { detectLayout(); state(); }
    else if (!strcmp(cmd, "measure")) { measureBox(); state(); }
    else if (!strcmp(cmd, "first")) g_firstDone = true;
    else if (!strcmp(cmd, "silence")) { printf("SWITCHED %d\n", txSilence()); state(); }
    else if (!strcmp(cmd, "rule")) { printf("SWITCHED %d\n", txRule()); state(); }
    else if (!strcmp(cmd, "keep")) { txKeep(); state(); }
    else if (!strcmp(cmd, "status")) {  // a message of ours with a send status (variant value 5), seen with HUD debug log
      const unsigned char d[2] = { 0, 5 };
      inject(0, 0x82, 0, 0x2000, 0x0101, 0x220, 6, d, 2, 2, 5);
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


class HudIssue45(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which('clang++'):
            raise unittest.SkipTest('clang++ not found')
        cls.tmp = tempfile.TemporaryDirectory(prefix='hud-45-')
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
        for f in ('hud_tx', 'hud_car', 'hud_inst', 'hud_handles', 'hud_handles_2', 'hudcmd'):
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

    def car(self, word):
        (self.dir / 'hud_car').write_text(word + '\n')

    # ---- car type MINI + HUD ----
    def test_mini_hud_words(self):
        for word in ('mini_hud', 'MINI_HUD', 'mini-hud', 'minihud'):
            self.car(word)
            out = self.run_h('switches')
            st = self.states(out)[0]
            self.assertEqual((st['car'], st['box'], st['mirror'], st['mfixed'], st['ifixed']), (5, 1, 1, 1, 0), (word, out))
            self.assertTrue(any('car type MINI + HUD (menu: Car and HUD type' in l for l in out), out)
            self.assertTrue(any('picture box MINI (35,15)-(85,65) (car type MINI + HUD)' in l for l in out), out)
            self.assertTrue(any('copies to the other one whenever the registry has it (car type MINI + HUD)' in l for l in out), out)
        self.car('mini')  # MINI alone: 1.5.2's behaviour (no forced copies), not taken for mini_hud by the prefix match
        st = self.states(self.run_h('switches'))[0]
        self.assertEqual((st['car'], st['box'], st['mirror'], st['mfixed']), (4, 1, 0, 0))

    def test_mini_hud_both_terminals_get_the_picture(self):
        self.car('mini_hud')
        out = self.run_h('switches', 'registry 0101 0101', 'draw')
        st = self.states(out)
        self.assertEqual((st[1]['inst'], st[1]['host'], st[1]['mhost']), (0, 0x101, 0x101))
        drawn = self.calls(out, self.index(out, 'STATE ')[1])
        on0 = [(f, d) for _, fb, i, f, d in drawn if fb == 0x82 and i == 0]
        on2 = [(f, d) for _, fb, i, f, d in drawn if fb == 0x82 and i == 2]
        self.assertTrue(on0)
        self.assertEqual(on2, on0)  # no set-up of 82/02 seen: the same handles
        self.assertIn(0x21D, {f for f, _ in on2})

    def test_mini_hud_with_82_02_only_draws_there_without_copies(self):
        self.car('mini_hud')
        out = self.run_h('switches', 'registry 0 0101', 'draw')
        st = self.states(out)
        self.assertEqual((st[1]['inst'], st[1]['host'], st[1]['mhost']), (2, 0x101, 0))
        drawn = self.calls(out, self.index(out, 'STATE ')[1])
        self.assertTrue(drawn)
        self.assertEqual({i for _, fb, i, _, _ in drawn if fb == 0x82}, {2})

    def test_mini_hud_with_82_00_only(self):
        self.car('mini_hud')
        out = self.run_h('switches', 'registry 0101 0', 'draw')
        self.assertEqual(self.states(out)[1]['mhost'], 0)
        self.assertEqual({i for _, fb, i, _, _ in self.calls(out, self.index(out, 'STATE ')[1]) if fb == 0x82}, {0})

    def test_mini_alone_makes_no_copies_without_a_set_up(self):
        self.car('mini')
        out = self.run_h('switches', 'registry 0101 0101', 'draw')
        self.assertEqual({i for _, fb, i, _, _ in self.calls(out, self.index(out, 'STATE ')[1]) if fb == 0x82}, {0})

    def test_mini_hud_layout_6wa_without_the_size_question(self):
        self.car('mini_hud')
        out = self.run_h('switches', 'registry 0101 0101', 'detect')
        self.assertTrue(any('cluster layout 6WA (car type MINI + HUD)' in l for l in out), out)
        self.assertEqual([c for c in self.calls(out) if c[3] == 0xC04], [])

    def test_hud_inst_still_decides(self):
        self.car('mini_hud')
        (self.dir / 'hud_inst').write_text('0\n')
        out = self.run_h('switches', 'registry 0101 0101', 'draw')
        st = self.states(out)
        self.assertEqual((st[0]['mirror'], st[0]['ifixed']), (0, 1))
        self.assertEqual({i for _, fb, i, _, _ in self.calls(out, self.index(out, 'STATE ')[1]) if fb == 0x82}, {0})
        self.assertTrue(any('(switch hud_inst)' in l for l in out), out)

    def test_left_over_clear_reaches_both_terminals(self):
        """libcpprobe.so's clear of an arrow a finished mm-ipod left (probe.cpp clearMost) reads the car type first, so with MINI + HUD
        the copy on the second terminal is cleared too"""
        probe = (ROOT / 'src' / 'probe.cpp').read_text()
        body = probe[probe.index('void clearMost('):]
        self.assertLess(body.index('hud::readCar();'), body.index('hud::readInst();'))
        self.car('mini_hud')
        out = self.run_h('probeclear', 'registry 0101 0101', 'clear')
        cleared = self.calls(out, self.index(out, 'STATE ')[1])
        self.assertTrue([c for c in cleared if c[2] == 0])
        self.assertEqual({f for _, _, i, f, _ in cleared if i == 2}, {f for _, _, i, f, _ in cleared if i == 0})

    # ---- the transmission type: a terminal that answers nothing with 0 ----
    def test_silent_with_0_tries_4_after_the_first_picture(self):
        out = self.run_h('model 5', 'switches', 'registry 0101 0', 'measure', 'draw', 'silence', 'first', 'silence', 'draw', 'keep')
        sw = [l for l in out if l.startswith('SWITCHED')]
        self.assertEqual(sw, ['SWITCHED 0', 'SWITCHED 1'])  # not before the first picture's summary
        st = self.states(out)  # switches, registry, measure, draw, silence, silence, draw, keep
        self.assertEqual(st[2]['echoes'], 0)  # the size question is not counted (detectLayout asks it with both types)
        self.assertEqual((st[3]['taken'], st[3]['t41'], st[3]['other']), (0, 0, 0))
        self.assertGreaterEqual(st[3]['echoes'], 4)
        self.assertEqual((st[4]['tx'], st[4]['switches']), (0, 0))
        self.assertEqual((st[5]['tx'], st[5]['switches']), (4, 1))
        self.assertTrue(any('transmission type 4 instead of 0 on HUDTerminal 82/00 (it answered none of our calls' in l for l in out),
                        out)
        after = self.calls(out, self.index(out, 'SWITCHED 1')[0])
        self.assertTrue(after)
        self.assertEqual({tx for tx, fb, _, _, _ in after if fb == 0x82}, {4})
        self.assertGreater(st[6]['taken'], 0)
        self.assertEqual(st[7]['switches'], 1)
        self.assertEqual((self.dir / 'hud_tx_found').read_text(), '4\n')  # taken with 4: kept for the next start

    def test_silent_with_both_switches_once_and_stays(self):
        out = self.run_h('model 6', 'switches', 'registry 0101 0', 'draw', 'first', 'silence', 'draw', 'first', 'silence', 'rule')
        self.assertEqual([l for l in out if l.startswith('SWITCHED')], ['SWITCHED 1', 'SWITCHED 0', 'SWITCHED 0'])
        st = self.states(out)
        self.assertEqual((st[-1]['tx'], st[-1]['switches']), (4, 1))
        self.assertEqual((self.dir / 'hud_tx_found').read_text(), '')  # nothing taken: nothing kept

    def test_no_echo_no_switch(self):
        out = self.run_h('model 5', 'noecho', 'switches', 'registry 0101 0', 'draw', 'first', 'silence')
        self.assertEqual([l for l in out if l.startswith('SWITCHED')], ['SWITCHED 0'])
        self.assertEqual(self.states(out)[-1]['tx'], 0)

    def test_answering_terminal_never_switches(self):
        """an F54-like terminal (car-verified with 0) answers: the silence rule never applies"""
        out = self.run_h('model 1', 'switches', 'registry 0101 0', 'measure', 'draw', 'first', 'silence', 'draw', 'silence', 'keep')
        self.assertEqual([l for l in out if l.startswith('SWITCHED')], ['SWITCHED 0', 'SWITCHED 0'])
        for s in self.states(out):
            self.assertEqual((s['tx'], s['switches']), (0, 0))
        self.assertEqual({tx for tx, fb, _, _, _ in self.calls(out) if fb == 0x82}, {0})
        self.assertFalse(any('instead of' in l for l in out), out)

    def test_size_answered_with_0_blocks_the_rule(self):
        out = self.run_h('model 7', 'switches', 'registry 0101 0', 'measure', 'draw', 'first', 'silence')
        self.assertTrue(any('picture buffer 5 is 120 x 72' in l for l in out), out)
        self.assertEqual([l for l in out if l.startswith('SWITCHED')], ['SWITCHED 0'])
        self.assertEqual(self.states(out)[-1]['tx'], 0)

    def test_hud_tx_fixed_no_switch(self):
        (self.dir / 'hud_tx').write_text('0\n')
        out = self.run_h('model 5', 'switches', 'registry 0101 0', 'draw', 'first', 'silence')
        self.assertEqual([l for l in out if l.startswith('SWITCHED')], ['SWITCHED 0'])
        self.assertEqual((self.states(out)[-1]['tx'], self.states(out)[-1]['fixed']), (0, 1))

    def test_never_from_4(self):
        (self.dir / 'hud_tx_found').write_text('4\n')  # the F56 of issue #41: 4 kept, and it answers nothing with 4
        out = self.run_h('model 6', 'switches', 'registry 0101 0', 'draw', 'first', 'silence', 'rule')
        self.assertEqual([l for l in out if l.startswith('SWITCHED')], ['SWITCHED 0', 'SWITCHED 0'])
        self.assertEqual((self.states(out)[-1]['tx'], self.states(out)[-1]['switches']), (4, 0))

    def test_mini_hud_silent_terminal_switches_with_its_copies(self):
        """the whole case of the issue as far as it is known: MINI + HUD, two terminals, a 2021 MINI terminal that answers nothing with
        0: after the first picture both terminals get 4"""
        self.car('mini_hud')
        out = self.run_h('model 5', 'switches', 'registry 0101 0101', 'measure', 'draw', 'first', 'silence', 'draw')
        self.assertIn('SWITCHED 1', out)
        after = self.calls(out, self.index(out, 'SWITCHED 1')[0])
        self.assertEqual({(tx, i) for tx, fb, i, _, _ in after if fb == 0x82}, {(4, 0), (4, 2)})

    # ---- the debug line ----
    def test_debug_line_shows_a_send_status(self):
        out = self.run_h('debug', 'switches', 'registry 0101 0', 'status')
        self.assertTrue(any('2000>0101 var 2/5 fkt 220 op 6' in l for l in out), out)
        out = self.run_h('debug', 'switches', 'registry 0101 0', 'draw')
        self.assertFalse(any(' var ' in l for l in out), out)  # the plain 2 / 0 is not shown

    def test_first_picture_line_has_the_echoes(self):
        hud = (ROOT / 'src' / 'hud.h').read_text()
        self.assertIn('seen going out %u, copies %d', hud)


if __name__ == '__main__':
    unittest.main()
