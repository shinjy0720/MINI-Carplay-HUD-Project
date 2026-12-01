"""1.5.5 (ghackt/Carplay-advanced-installer issue #49: BMW G30, Ethernet KOMBI with the HUD, Naver Map): an app that sends a junction's
lanes once and empty ones on the updates after it. librghook (rghook.c lanes_shown) keeps the last lanes shown for a maneuver while the
iPhone shows none, for the MOST HUD's file (publish) and the KOMBI's view (rg_view_get) alike, until another maneuver (index, type,
step length or road: a reroute's maneuver with the same index), driving away (the distance 50 m past the least seen), arrival, or new
lanes from the iPhone. Switch lanes_no_hold: as before.
1.5.7 (the same issue, a video: the row still went within seconds): the same turn is the same maneuver type. A new name for it (Korean
apps rotate a junction's sign names), a new step length, a new number (an app that hands iOS its maneuvers again) or a maneuver named
before its data keep the hold; another type, driving away, arrival and new lanes still end it."""
import os
import shutil
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

try:
    from test_rghook_lanes import HARNESS as LANES_HARNESS, ROOT, tlv, lane, lanes_msg
    from test_rghook_reroute import maneuver
except ImportError:
    from tests.test_rghook_lanes import HARNESS as LANES_HARNESS, ROOT, tlv, lane, lanes_msg
    from tests.test_rghook_reroute import maneuver

# the lanes harness, and at the end the KOMBI's view of the same state
HARNESS = LANES_HARNESS.replace('''    on_rg((u32)strtol(argv[i], 0, 16), b, n);
  }
  return 0;''', '''    on_rg((u32)strtol(argv[i], 0, 16), b, n);
  }
  static struct rg_view v;
  int have = rg_view_get(&v);
  printf("VIEW %d index %u nl %u", have, v.index, v.nl);
  for (unsigned q = 0; q < v.nl; q++) printf(" %u/%d", v.lanes[q].status, (int)v.lanes[q].hl);
  printf("\\n");
  return 0;''')
assert 'rg_view_get' in HARNESS


def upd(current, dist, lane_idx=None, showing=None, state=1):
    """RouteGuidanceUpdate (0x5201): route state, distance (metres and text), units m, the current maneuver list, lane index / showing"""
    v = (tlv(0, struct.pack('>H', 0x0F0E)) + tlv(1, bytes([state])) + tlv(10, struct.pack('>I', dist))
         + tlv(11, b'%d m\0' % dist) + tlv(12, b'\x02') + tlv(13, b''.join(struct.pack('>H', i) for i in current)))
    if lane_idx is not None:
        v += tlv(16, struct.pack('>H', lane_idx))
    if showing is not None:
        v += tlv(18, bytes([showing]))
    return 0x5201, v


THREE = (lane(0, 0, [0]), lane(1, 1, [0]), lane(2, 2, [90], hl=90))  # straight (not good), straight (good), right (preferred)


class LaneHold(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which('clang'):
            raise unittest.SkipTest('clang not found')
        cls.tmp = tempfile.TemporaryDirectory(prefix='rghook-49-')
        d = Path(cls.tmp.name)
        (d / 'h.c').write_text(HARNESS)
        cls.exe = d / 'h'
        subprocess.run(['clang', '-w', '-I', str(ROOT / 'src'), '-o', str(cls.exe), str(d / 'h.c')], check=True)
        cls.cfg = d / 'cfg'
        cls.cfg.mkdir()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        (self.cfg / 'lanes_no_hold').unlink(missing_ok=True)

    def run_msgs(self, *msgs):
        """-> (the file's lanes line or None, the KOMBI view's lanes as 'status/highlight' strings)"""
        pps = Path(self.tmp.name) / 'routeguidance'
        pps.unlink(missing_ok=True)
        args = [str(self.exe)]
        for mid, payload in msgs:
            args += ['%x' % mid, payload.hex()]
        r = subprocess.run(args, check=True, capture_output=True, text=True,
                           env=dict(os.environ, RGHOOK_PPS=str(pps), RGHOOK_CFG=str(self.cfg)))
        text = pps.read_text(errors='replace').split('\0')[0]
        out = dict(l.split(':', 2)[0::2] for l in text.splitlines() if l.count(':') >= 2)
        (view,) = [l.split() for l in r.stdout.splitlines() if l.startswith('VIEW ')]
        self.view_index = int(view[3])
        return out.get('lanes'), view[6:]

    def start(self):
        """Naver Map's approach as the issue describes it: the maneuver, its lanes, one update that shows them"""
        return [(0x5202, maneuver(1, 2, 800, b'Gangbyeon-daero')), (0x5202, maneuver(2, 1, 500, b'Olympic-daero')),
                (0x5204, lanes_msg(5, *THREE)), upd([1, 2], 300, 5, 1)]

    SHOWN = '0/1000/0;1/1000/0;2/90/90'
    VIEW = ['0/1000', '1/1000', '2/90']

    def test_shown_as_before(self):
        self.assertEqual(self.run_msgs(*self.start()), (self.SHOWN, self.VIEW))

    def test_held_while_the_iphone_shows_none(self):
        base = self.start()
        for empty in ([upd([1, 2], 280, 5, 0)],                                   # LaneGuidanceShowing off
                      [upd([1, 2], 280, 6, 1)],                                   # an index with no set
                      [(0x5204, lanes_msg(5)), upd([1, 2], 280, 5, 1)],           # the set again, without lanes
                      [upd([1, 2], 280, 5, 0), upd([1, 2], 260, 5, 0), upd([1, 2], 120, 5, 0), upd([1, 2], 20, 5, 0)]):
            self.assertEqual(self.run_msgs(*base, *empty), (self.SHOWN, self.VIEW), empty)

    def test_new_lanes_replace_the_held_ones(self):
        two = (lane(0, 1, [-90], hl=-90), lane(1, 0, [0]))
        got = self.run_msgs(*self.start(), upd([1, 2], 280, 5, 0), (0x5204, lanes_msg(7, *two)), upd([1, 2], 250, 7, 1),
                            upd([1, 2], 230, 7, 0))
        self.assertEqual(got, ('1/-90/-90;0/1000/0', ['1/-90', '0/1000']))

    def test_another_maneuver_ends_it(self):
        self.assertEqual(self.run_msgs(*self.start(), upd([1, 2], 280, 5, 0), upd([2, 3], 450, 5, 0)), (None, []))

    def test_a_reroute_with_the_same_index_ends_it(self):
        # the new route's maneuver 1 is another one (its own type, step length and road)
        got = self.run_msgs(*self.start(), upd([1, 2], 280, 5, 0), (0x5202, maneuver(1, 1, 950, b'Dongil-ro')), upd([1, 2], 900, 5, 0))
        self.assertEqual(got, (None, []))
        # the same type further away (950 m: more than 50 m past the least seen)
        got = self.run_msgs(*self.start(), upd([1, 2], 280, 5, 0), (0x5202, maneuver(1, 2, 950, b'Dongil-ro')), upd([1, 2], 900, 5, 0))
        self.assertEqual(got, (None, []))

    def test_the_same_turn_sent_again_keeps_it(self):
        """1.5.7: until 1.5.6 each of these ended the hold at once (the issue's video: the row went within seconds)"""
        base = self.start() + [upd([1, 2], 280, 5, 0)]
        bare = lambda idx, mtype: tlv(0, struct.pack('>H', 0x0F0E)) + tlv(1, struct.pack('>H', idx)) + tlv(3, bytes([mtype]))
        for again in ([(0x5202, maneuver(1, 2, 800, b'Dongil-ro')), upd([1, 2], 270, 5, 0)],          # another name (a sign's)
                      [(0x5202, maneuver(1, 2, 800, b'Dongil-ro')), (0x5202, maneuver(1, 2, 800, b'Gangbyeon-daero')),
                       upd([1, 2], 260, 5, 0)],                                                     # and back
                      [(0x5202, maneuver(1, 2, 280, b'Gangbyeon-daero')), upd([1, 2], 270, 5, 0)],    # another step length
                      [(0x5202, bare(1, 2)), upd([1, 2], 270, 5, 0)],                                 # no road, no step length
                      [(0x5202, maneuver(7, 2, 270, b'Gangbyeon-daero')), upd([7, 8], 265, 5, 0)],    # another number
                      [upd([9, 10], 265, 5, 0)],                                                    # named before its data
                      [upd([9, 10], 265, 5, 0), (0x5202, maneuver(9, 2, 265)), upd([9, 10], 250, 5, 0)],  # which comes later
                      [(0x5202, maneuver(7, 2, 270)), upd([7, 8], 265, 6, 1), (0x5202, maneuver(8, 2, 260)),
                       upd([8, 9], 255, 7, 0), (0x5202, maneuver(9, 2, 250)), upd([9, 10], 240, 8, 1)]):  # every second, on
            self.assertEqual(self.run_msgs(*base, *again), (self.SHOWN, self.VIEW), again)
        self.run_msgs(*base, (0x5202, maneuver(7, 2, 270)), upd([7, 8], 265, 5, 0))
        self.assertEqual(self.view_index, 7)

    def test_the_same_turn_ends_as_before(self):
        base = self.start() + [upd([1, 2], 280, 5, 0)]
        # under another number: another type, or the same type further on (the next turn), or arrival
        self.assertEqual(self.run_msgs(*base, (0x5202, maneuver(7, 1, 270)), upd([7, 8], 265, 5, 0)), (None, []))
        self.assertEqual(self.run_msgs(*base, upd([1, 2], 10, 5, 0), (0x5202, maneuver(2, 2, 400)), upd([2, 3], 390, 5, 0)),
                         (None, []))
        self.assertEqual(self.run_msgs(*base, (0x5202, maneuver(7, 2, 270)), upd([7, 8], 5, 5, 0, state=2)), (None, []))
        # a maneuver named before its data that turns out to be another type
        self.assertEqual(self.run_msgs(*base, upd([9, 10], 265, 5, 0), (0x5202, maneuver(9, 1, 265)), upd([9, 10], 250, 5, 0)),
                         (None, []))

    def test_driving_away_ends_it(self):
        base = self.start() + [upd([1, 2], 280, 5, 0), upd([1, 2], 200, 5, 0)]
        self.assertEqual(self.run_msgs(*base, upd([1, 2], 250, 5, 0)), (self.SHOWN, self.VIEW))  # 50 m past the least: still held
        self.assertEqual(self.run_msgs(*base, upd([1, 2], 251, 5, 0)), (None, []))
        self.assertEqual(self.run_msgs(*base, upd([1, 2], 251, 5, 0), upd([1, 2], 180, 5, 0)), (None, []))  # ended stays ended

    def test_arrival_ends_it(self):
        self.assertEqual(self.run_msgs(*self.start(), upd([1, 2], 5, 5, 0, state=2)), (None, []))

    def test_route_state_gaps_keep_it(self):
        # the G30 of issue #5 sent route state 0 / 3 within a route: the same maneuver, so the lanes stay
        got = self.run_msgs(*self.start(), upd([1, 2], 280, 5, 0, state=0), upd([1, 2], 270, 5, 0, state=3), upd([1, 2], 260, 5, 0))
        self.assertEqual(got, (self.SHOWN, self.VIEW))

    def test_switch_off(self):
        (self.cfg / 'lanes_no_hold').write_text('')
        self.assertEqual(self.run_msgs(*self.start()), (self.SHOWN, self.VIEW))
        self.assertEqual(self.run_msgs(*self.start(), upd([1, 2], 280, 5, 0)), (None, []))

    def test_no_lanes_ever(self):
        self.assertEqual(self.run_msgs((0x5202, maneuver(1, 2, 800)), upd([1, 2], 300), upd([1, 2], 280, 5, 0)), (None, []))


if __name__ == '__main__':
    unittest.main()
