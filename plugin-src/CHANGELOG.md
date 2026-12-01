# Changelog

## 1.5.7 (2026-12-01)

### Fixed
- **Lane row still going within seconds with Naver Map** ([ghackt/Carplay-advanced-installer issue
  #49](https://github.com/ghackt/Carplay-advanced-installer/issues/49), a video from the car: BMW G30, NBT Evo ID6, Ethernet KOMBI
  with the HUD). With 1.5.5 the turn arrow and distance were right, but the lane row under the arrow went about a second after it
  came, 190 m before a right turn, while the arrow and distance stayed. The issue has no log, so 1.5.7 fixes the three causes the code
  allows:
  - **The lane hold ended on the same turn.** 1.5.5 kept the lanes only while the maneuver kept its number, type, step length and
    road. Each of those can change while the turn stays the same. Korean apps name a junction after the destinations on its sign
    and switch between them every few seconds (NBT-AAD issue #129, TMAP). A CarPlay app can also hand iOS its maneuvers again on
    each update, and iOS gives each one a new number. Now only another maneuver type ends the hold. Driving away (the distance
    growing more than 50 m past the closest seen), arriving, and new lanes from the app still end it as before. A maneuver that
    the iPhone names before its data arrives also keeps it.
  - **The KOMBI got no position update after the row was drawn.** The lane row stays while the car's position, sent to the KOMBI,
    lies inside the junction's section. That position only went when it moved. It stays at 180 m while the turn is further away,
    and it stays put while the car stands, so nothing followed the update that drew the row. Now it goes once a second while a
    row is shown. If the G30's KOMBI drops a row whose position has gone stale, this keeps it; a KOMBI that doesn't just gets the
    same position again.
  - **A view without metres put the car at the turn.** The KOMBI now takes the metres from the distance text ("190 m", "0.3 km",
    "500 ft") when the iPhone sent none, so the position isn't placed at the junction itself.
  - The MOST HUD (F-series, MINI) gets the same hold, since it reads the same lanes.
  - With `debug_log`, rghook.log now says when held lanes carry over to a renumbered maneuver ("now maneuver ..."), and the KOMBI's
    maneuver line gives the number of lanes sent ("maneuver direction 02, 190 (2 lanes)").

### Changed files
- Rebuilt: every `librghook*.so` (`rghook.c` `lanes_shown`; `kombi.h` `Output::feed`, `metresOfText`, `manOf`). The rest of
  `plugin/` is unchanged. No new imports.
- Installer 1.5.7 (version only).
- Tests: `tests/test_rghook_issue49.py` (the same turn under another name, step length, number, or named before its data keeps
  the lanes; another type, the next turn further on and arrival end them); `tests/test_kombi.py` (the position once a second while
  a row is shown, held further away and standing, none without a row; metres from the distance text);
  `tests/test_rgkombi.py` (end to end: lanes once, then a new number and sign name every second, and the row stays on the KOMBI).
  All of them fail on 1.5.6.

### Known limits
- Not tried in a car, and still no log. Which of the three causes the G30 hit isn't known. A `debug_log` rghook.log from a drive
  past such a junction (create `/var/opt/hmi/data/rw/carplaymenu/debug_log`, restart, drive, send `/var/iap/rghook.log`) would
  show what Naver Map sends and what went to the KOMBI.

## 1.5.6 (2026-11-30)

### Fixed
- **Exit lines showing the first word of a place name** (ghackt, Toyota GR Supra J29 / A90 and other Ethernet KOMBI cars, in the
  cluster and the windscreen HUD). "Exit 104 Port Angeles" came out as "Exit 104  Port", and "Exit 23B I-95 N Port Angeles" as
  "Exit 23B  I-95 N Port": the street fitting dropped words from the end down to the first, which is useless for a place's name.
  - The exit number still comes first and whole ("Exit 23B"), and the route number with its direction stays ("I-95 N").
  - A place name that does not fit loses its **first** words: "Exit 104 Angeles", "Exit 23B I-95 N Angeles". If not even its last
    word fits, the name is left out: "Exit 23B I-95 N", "Exit 104".
  - On an exit's line a word is never cut in half ("Jefferson Davis Highway" gave "Jeffers", now "Davis").
  - One space after the exit number instead of two, as "Exit 23B I-95 N" is written. That leaves the name a little more room:
    "Exit 104 Angeles" fits the default 14-digit field.
  - Other streets (not an exit) are fitted as before.

### Changed files
- Rebuilt: `librghook-kombi.so`, `librghook-both.so` (`kombi.h`: `fitExitRoad`, with fitRoad's short forms split out as
  `shortForms`, `splitWords`, `roadOut`; fitRoad itself unchanged). The rest of `plugin/` is unchanged.
- Installer 1.5.6 (version only).
- Tests: `tests/test_kombi.py` (`test_exit_place_names`, `test_exit_road_fit`; the exit lines with one space),
  `tests/test_rgkombi.py` (the same, end to end).

### Known limits
- Not tried in a car. A suffix before a '/' ("WM Floyd Parkway/Shirley") is not shortened, as before: only a street's last word
  is taken for its suffix.

## 1.5.5 (2026-11-30)

### Fixed
- **Lanes gone after a second with Naver Map** ([ghackt/Carplay-advanced-installer issue
  #49](https://github.com/ghackt/Carplay-advanced-installer/issues/49): BMW G30, NBT Evo, Ethernet KOMBI with the HUD). Naver Map
  sends a junction's lanes once and then empty ones on the 1-second distance updates. The KOMBI kept a row that went for 2.5 s
  (1.3.1's `kLaneGapMs`), then dropped it.
  - librghook now keeps the last lanes shown for a maneuver while the iPhone shows none. That covers LaneGuidanceShowing off, a lane
    index with an empty set or none, and the set sent again without lanes.
  - They are dropped when the maneuver changes, when the car drives away from it (the distance grows more than 50 m past the
    closest seen), or on arrival. "The maneuver changes" means another index, type, step length or road, because a reroute numbers its
    maneuvers from the start again. New lanes from the iPhone always replace the held ones; route-state gaps within a route keep them.
  - For the KOMBI (G-series, J29) and the MOST HUD (F-series, MINI) alike: both read the same state (`rg_view_get`, the
    routeguidance file).
  - Apps that keep sending their lanes (Apple Maps, Google Maps) are unchanged, except that a lane row the app hides before the turn
    now stays until the turn. The switch file `lanes_no_hold` (in the plugin's settings folder) brings back the iPhone's lanes only.
  - With `debug_log`, rghook.log says when lanes are held and why the hold ended.

### Changed files
- Rebuilt: every `librghook*.so` (`rghook.c` `lanes_shown`). The rest of `plugin/` is unchanged. No new imports.
- Installer 1.5.5 (version only).
- Tests: new `tests/test_rghook_issue49.py` (held through each kind of empty, to 20 m; replaced by new lanes; ended by another
  maneuver, a reroute's maneuver with the same index or only another road, driving away (50 m kept, 51 m ends), arrival; kept
  through route-state gaps; the switch; the file and the KOMBI view the same in every case; four of them fail on 1.5.4).

### Known limits
- Not tried in a car, and the issue has no log: the tests follow the issue's description of what Naver Map sends.

## 1.5.4 (2026-11-30)

### Fixed
- **mm-ipod could crash on a long text from the iPhone** (found while testing this release). librghook builds a 600-byte debug line
  for every route-guidance message, even with the debug log off. A text field longer than that pushed the line's index past the buffer
  (`snprintf` returns the length it would have written), and the line's closing newline was then written outside the buffer, onto
  mm-ipod's stack. Whether that crashed depended on the stack's layout. 256 characters of Hangul are 768 bytes, so a long Korean
  description or road name could do it. The line is now cut at its end. valgrind showed the write in 1.5.3 and earlier;
  `test_route_guidance_longer_than_the_hold_buffer` failed now and then because of it.

### Added
- **The next turn on the HUD, before the street** ([ghackt/Carplay-advanced-installer issue
  #44](https://github.com/ghackt/Carplay-advanced-installer/issues/44): BMW F31 320d, NBT Evo retrofit with a G30 touch display, 6WA
  cluster with a windscreen HUD, Korea; the request's photo is another user's 6WB HUD showing "↱ 2.0km 별내역/상하").
  - Menu *HUD effects > Show the next turn* (switch `hud_next`): the street line becomes "<arrow> <distance> <street>", e.g.
    "↱ 2.0km 서하남IC": the maneuver after the current one and its distance from it, in the iPhone's units. Off by default.
  - librghook publishes the next maneuver (`next_maneuver_index`, `_type`, `_exit_angle`, `_driving_side`, `_step_length`,
    `_step_string`), once the iPhone has sent it, also after the start-marker skip; last in the record.
  - Arrows: ↑ ↖ ↗ ↰ ↱ ↶ ↷ (Unicode, sent as UTF-16 on every cluster). Roundabouts and ramps by their exit angle; nothing in front for
    an arrival, the start marker or a ferry. If the cluster's font lacks the arrows, `hud_next` with the word `ascii` writes < > ^ U.
- **Long street names fitted** (the same issue: "when a road name is too long, the text gets cut off"). Switch
  `hud_street_max <n>` (6..64 half-width characters; Hangul, CJK, full-width forms and the arrows count 2): bracketed parts go
  first, then trailing list items ("A/B/C", "A, B"), then trailing words, then the end is cut; the next-turn prefix stays whole.
  `hud_street_ruler` shows "1234567890..." in the street line to measure the field (the last digit seen whole is the number to use).
  Off by default: nothing is shortened without the switch.
- **Large lane arrows** (the same issue: "the lane guidance indicator under the arrow is too small"). Menu *HUD effects > Large lane
  arrows* (switch `hud_lanes_large`): the lane strip y 72..119 instead of 84..119 (+34 % height), x 70..170, lanes up to 36 wide,
  the maneuver at 8/16 above it instead of 10/16. Off by default; 1.5.1's wider lanes stay the normal ones.

### Not changed (the speed camera icons in the same issue)
- CarPlay's route guidance (iAP2) carries no speed camera or speed limit data, so the phone app's camera warnings cannot reach the
  HUD. Both camera icons the reporter saw are the BMW navigation's own warning (which is why turning it off removes them). The
  white border is most likely that icon drawn with the colour our picture left on the shared picture instance. A HUD debug log
  taken during a camera warning would show which calls it makes, so that can be fixed properly; until then, turning off the BMW
  navigation's speed camera warning keeps the HUD to CarPlay's directions only.

### Changed files
- Rebuilt: `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, every `librghook*.so` (`rghook.c`: the next maneuver, the debug line),
  `libcpprobe.so` (it builds `hud.h` in), `CarPlayMenu.xml` (ids 151-158), `CarPlayMenu-hud.xml`, `CarPlayMenu_ALL_Texts.zip` (texts
  34, 35). `libcppinch.so`, `libcpreboot.so` unchanged. No new imports, no division helpers, no static constructors.
- `src/hud.h` (`composeStreet`, `fitStreetCp`, `nextArrow`, `readStreetSwitches`), `src/hudshapes.h` (`laneGeom`), `src/rghook.c`
  (the next maneuver; the debug line's bound),
  `src/cpm.cpp`, `src/texts.py`, `build.sh`, installer 1.5.4 (version only).
- Tests: new `tests/test_hud_issue44.py` (the published next maneuver, after the start-marker skip, not when unsent or a start
  marker; the street line with and without a next turn or street; arrows per type and `ascii`; UTF-16 on a 6WA and a 6WB; the
  fitting stages; the prefix kept; the ruler; the normal and large lane strips for 1..8 lanes; the menu rows);
  `tests/test_menu_car_type.py` (the HUD effects rows); `tests/test_rghook_link.py` (a 2.2 KB Latin and a Hangul road: the debug line
  cut and on a line of its own; fails on 1.5.3 every time).

### Known limits
- Not tried in a car. Whether a 6WA cluster's font has the arrows (else `hud_next` `ascii`), how wide each cluster's street field
  is (measure it with `hud_street_ruler`), and how the large lane strip looks on a small HUD picture.
- MOST HUDTerminal only; the Ethernet KOMBI (G-series, J29) has its own street fitting (`kombi_road_max`) and no next-turn line.

## 1.5.3 (2026-11-30)

### Fixed
- **Nothing in the HUD on a MINI F56 with the factory HUD** ([ghackt/Carplay-advanced-installer issue
  #45](https://github.com/ghackt/Carplay-advanced-installer/issues/45)).
  - The setup: MINI F56, NBT Evo, factory HUD, HMI `NBTevo_ID5_2103_Release ID5_2103-520-2051A Build 37` (HmiMain3D `418906bf…`,
    `libconn_carplay.so` `062a20f4…`, the same as 1703 / 1803 / 1903), installed with the phone app 1.7.0 (installer 1.5.2):
    not in the supported list, so HUD-only (`librghook-most.so`, no Ethernet KOMBI). *Car and HUD type* set to MINI, HUD still dark.
  - The issue has the install log only, no HUD log, so the cause is not proven. Two gaps in 1.5.2 fit it:
    - On a MINI the second HUDTerminal (82/02) got copies only after the BMW navigation was seen setting it up; the menu had no MINI
      choice for a car with a HUD. Which terminal is a MINI's HUD is only known from the F54's firmware (82/00 "hud", 82/02 "kombi"),
      and the F56 of issue #41 (no HUD) showed 82/00 in its cluster.
    - 1.5.2's switch to transmission type 4 (issue #41, a 2021 MINI F56 too) needs the terminal to refuse with code 41. A terminal that
      answers nothing at all with 0 stayed on 0.
- **Now:**
  - *Car and HUD type > MINI + HUD* (switch `hud_car` `mini_hud`): the MINI box and the 6WA layout as *MINI*, drawn on 82/00 (on 82/02
    when it is the only one) and copied to the other HUDTerminal whenever the registry has one, with that terminal's own handles once a
    set-up gave them. `hud_inst` still decides over it. *MINI* alone is unchanged. In both menus (the HUD-only one too).
  - The transmission type: with 0, when the terminal drawn on neither took nor refused one of our calls (any code) by the first
    picture's summary line (3 s after it), while at least 4 of those calls were seen coming back on MOST (proof that they went out),
    4 is tried once. Never from 4 (the issue #41 F56 drew with 4 and answered nothing), never a second switch, not when the size
    question with 0 was answered or refused, not without the echoes, not with `hud_tx` fixed. A terminal that answers 0 (the F54, every
    BMW so far) is never touched. 4 taken is kept in `hud_tx_found` as before.
  - The first picture's summary line also says how many calls were seen going out and whether copies go to a second terminal; with
    HUD debug log a message's DSI variant tag / value is shown when it is not the plain 2 / 0 (a send status).
  - The clear of an arrow a finished CarPlay session left (`libcpprobe.so`, HUD-only installs) reads the car type before the
    terminals, so it clears the second terminal's copy too with *MINI + HUD* (and *BMW 6WB cluster + HUD*, which it missed before
    unless that terminal's set-up had been kept).
- **The install's filesystem flush on the head unit** (the same log: "Note: sync is not installed; no explicit filesystem flush will
  be requested", then the phone app's ECU reset). hu-omap has no `sync` command. The installer now flushes through `libcpprobe.so`
  (`CPM_SYNC=1`: libc's `sync()`, as `libcpreboot.so` does before its reboot) at the commit and after a rollback: the new plugin's copy,
  else the installed one, else the one moved into the backup. An older `libcpprobe.so` without it only probes, and the install goes on
  with a note. A `sync` command, where there is one, is used as before.

### Changed
- Installer 1.5.3: the HMI build of issue #45 in the reported HUD builds (`hud_reports`); the cluster line names a MINI next to the
  BMW 6WA / 6WB; the HUD-only install says to choose *MINI* or *MINI + HUD* on a MINI and how the transmission type is set.
- `.claude/skills/hmi-menu/check_menu.py` knows the car-type table (`kCars`) and *Restart CarPlay* (`kActRestartCarPlay`): it
  reported their rows as unhandled.

### Changed files
- Rebuilt: `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `librghook-most.so`, `librghook-both.so` (`hud.h`, `cpm.cpp`),
  `libcpprobe.so` (`CPM_SYNC`, the clear's car type; its one new import, `sync`, is `libcpreboot.so`'s, car-proven), `CarPlayMenu.xml` (ids 147-150),
  `CarPlayMenu-hud.xml`, `CarPlayMenu_ALL_Texts.zip` (text 33). `libcppinch.so`, `libcpreboot.so`, `librghook.so`,
  `librghook-kombi.so` unchanged. No division helpers, no static constructors.
- `src/hud.h`, `src/cpm.cpp`, `src/probe.cpp`, `src/texts.py`, `build.sh`, `carplay-advanced.sh`.
- Tests: new `tests/test_hud_issue45.py` (MINI + HUD on one and two terminals, `hud_inst` over it, MINI alone unchanged; the silence
  rule on a silent terminal, one silent with both types, no echoes, an answering one, the size answered with 0, `hud_tx`, a kept 4;
  the debug line; the left-over clear on both terminals); `tests/test_installer.py` (the flush through `libcpprobe.so` on install, HUD-only install and uninstall, an older
  library, none at hand; the report entry; the MINI lines); `tests/test_menu_car_type.py` (six car types).

### Known limits
- Not tried in a car. Which HUDTerminal the F56's HUD is, whether it answers 0, 4 or nothing, and whether our calls come back to us
  there are what the next `rghook.log` with HUD debug log on (or `hud-probe`) will show.
- *MINI + HUD* copies with the same handle numbers until the navigation's set-up of the second terminal is seen (the HUD-only menu
  learns it when the HMI starts: restart the head unit once after installing).

## 1.5.2 (2026-11-29)

### Fixed
- **Nothing in the cluster on a MINI F56 with the factory digital cluster: every HUD call refused with code 41**
  ([issue #41](https://github.com/st1ng/nbtevo-carplay-advanced/issues/41)).
  - The setup: MINI F56, NBT Evo ID6, HMI `ID5_2111-540-2142A Build 28`, factory digital cluster (MINI F5x / F60 family), no
    windscreen HUD, MOST HUDTerminal 82/00 at 0101 (no 82/02), the F54's handles (1 2 3 4 5/6, bar 0x16).
  - With 1.3.0 every call was refused with ErrorAck code 41 ("not available"; the hud-probe's 128 size questions,
    `fkt c04 op 9 len 3: 00 05 41`), and no picture showed. The reporter's research build sent every HUDTerminal call with DSI
    transmission type 4 instead of 0, and the maneuvers and distances showed on the cluster (170 m right, 10 m left). 4 is the BMW
    navigation's own type. A MINI F60 with the same cluster got code 41 for every HUDTerminal call of another project's driver
    (Sq00ky/Supra-iDrive6-Android-Auto issue #176).
- **Now:**
  - Every HUDTerminal call (the copies to 82/02, the test channel and the installer's clear of a left-over arrow too) goes with the
    transmission type in use. It starts at 0, as before.
  - When the picture buffer's size is refused with code 41, it is asked again with 4. An answer, or no answer at all (the
    reporter's run had none and still drew with 4), switches to 4. Three calls refused with 41 and none taken switch too. At most
    twice a session (0 -> 4 -> 0), so a terminal that refuses both ends where it started.
  - Only code 41 counts, and only for answers to our own calls: an F54, a 6WA or a 6WB that takes 0 is never switched (a test
    covers an F54 that refuses 4 with 41). The layout checks that switch 6WA <-> 6WB on refusals wait while code 41 points at the type.
  - A 4 the cluster took is kept in `hud_tx_found`, so the next start, the HUD-only sender in mm-ipod and the clear start with it;
    a 0 the cluster took removes it.
  - Switch `hud_tx` `0` / `4` fixes the type, `auto` (or no file) is automatic. Installer: `install --hud-tx 0|4|auto` writes or
    removes it; `status` shows it.
  - `hud-probe` asks the sizes once with 0 and once with 4, marks the answers to 4, and counts per type the refusals and those with
    code 41, with a note when 0 is refused with 41 and 4 is not. Its error list now says ErrorAck is `[handle][code]`. The test channel
    takes `tx 0` / `tx 4` lines; `tools/hud_probe.sh` takes `TX=0|4`.
  - The log: the type at the start, every switch with its reason, the first picture's summary line with the type and the refusals
    with 41; with HUD debug log, an answer's own type when it is not 0 (whether the cluster answers with the request's type is not
    known).
  - The F56's HMI build is in the installer's list of reported HUD builds.

### Changed files
- Rebuilt: `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `librghook-most.so`, `librghook-both.so`, `libcpprobe.so` (all built
  with `hud.h`). Installer 1.5.2. No new imports, no division helpers, no static constructors.
- `src/hud.h`, `src/probe.cpp`, `carplay-advanced.sh`, `tools/hud_probe.sh`.
- Tests: new `tests/test_hud_issue41.py` (a fake F56 with and without a size answer with 4, an F54 that must never switch, a
  terminal refusing both, the switch file, the kept file, copies, the test channel, AudioMaster, the layout checks waiting, the
  error codes); `tests/test_installer.py`: `hud-probe` with both types, `--hud-tx` on the head unit and from a computer.

### Known limits
- Not tried in a car: the automatic switch (the reporter's build used a fixed 4), whether the F56 answers the size question with 4
  (the MINI box stays when it does not), the street and unit texts there (no street came from the iPhone on that route), a cold start
  and the end of a route. F55, F57 and F60 are untested.
- AudioMaster (the media volume gesture) still goes with 0.

## 1.5.1 (2026-11-29)

### Fixed
- **Navigation arrow with an excessively thick white outline, and undersized lane guidance, on the 6WB cluster**
  ([ghackt issue #24](https://github.com/ghackt/Carplay-advanced-installer/issues/24)).
  - The setup: BMW F30 320i, NBT Evo ID6, 6WB cluster, Apple Maps, no HUD.
  - The arrow's white polygon outline was too thick, so the arrow looked heavily bordered and jagged next to BMW's own graphics.
  - The lane-guidance arrows under the maneuver were too small and hard to tell apart at a glance.
- **Now:**
  - The default cluster outline width (`g_lw`) is **3** instead of 6, so the arrow reads as a clean filled shape. `hud_linewidth`
    still overrides it on the car (0..20; `0` = fill only, no outline) — set it if you want it even thinner or back to 6.
  - `kLaneMaxW` is **30** instead of 26: with 1 to 3 lanes (the common case) each lane arrow is ~15% larger. The strip still fits
    for every lane count 1..8 (no clipping), and the thinner outline makes the lanes clearer too.
  - No change to the Ethernet-KOMBI route-graph path; only the HUD/MOST cluster drawing is affected.

## 1.5.0 (2026-11-24)

### Fixed
- **Lane arrows still with inner outlines, and rough edges with small bits sticking out, on the cluster and the HUD** ([ghackt issue
  #16](https://github.com/ghackt/Carplay-advanced-installer/issues/16), follow-up to #12).
  - The setup: F33 LCI, 6WB with windscreen HUD, 1.4.9, `hud_linewidth` 1, `hud_box_1` 37 0 195 158, `hud_box_2` 24 0 96 72.
  - The photos showed the lanes left-turn / straight / straight / straight + right, turning into U-turn + left at 0 m.
  - In the 271 m photo, the fork arrow's grey branch had a box inside it, and the straight + right lane showed an inner shape.
  - In the 0 m photo, the U-turn + left lane showed two arrows outlined over each other.
  - The left-turn arrow had bumps at its head.
- **Why 1.4.8's join still left inner outlines and bumps:**
  - It joined two pieces at a time and rounded the result to whole units after each join. The errors added up: the test pictures
    had 69 teeth (a sharp turn at an edge of 1.4 units or less), against 28 before. Pieces that only touched after a rounding were
    never joined, which left the box inside the fork's grey branch.
  - It refused anything that would leave a hole. The pieces of a U-turn + left (or U-turn + straight) lane leave a sliver of 0.6 to
    4.4 square units between them, so those lanes stayed two outlines.
  - With `hud_box_1` 37 0 195 158, one unit is 1.6 px on the cluster, so a one-unit tooth shows.
- **Now:**
  - Each group of overlapping pieces of one colour is drawn on a grid four times finer than the picture's units. Gaps of up to 12
    square units are filled; the only holes in any picture's pieces are these slivers (no ring or pin has one). The group's outer
    edge is traced, straightened to within half a unit, and only then rounded.
  - The fork's branches, every lane (U-turn combinations included) and the left-turn arrow are each one clean outline per colour.
    No two outlines of one colour overlap in any test picture, apart from the optional progress fill (see Known limits).
  - Every outline sent loses its teeth. A vertex with a triangle of half a square unit or less goes, and at an edge of 1.4 units or
    less, the end with the smaller triangle goes if that triangle is 2 square units or less. Arrow tips make big triangles and stay.
  - A piece of one colour is moved next to the earlier pieces of that colour when nothing it passes overlaps it, so it can join
    them. What is drawn is the same; this joins the arrow under the progress fill.
  - Anything the grid can't do (a real hole, pieces that don't connect, a group over 128 x 128 units) gets 1.4.9's exact join.
  - What is drawn stays the same: every changed sample is next to an outline, nothing inside or outside a shape changes.
- **Bumps from the scaling itself:** after the points are mapped into `hud_box_1` (1.6 px per unit) and the HUD's box (0.7 px per
  unit), points that land on each other, spikes and half-pixel teeth are taken out of the AddPolygon sent, with its count fixed.
  On the HUD, close points used to land on the same pixel and make spikes.
- **Outlines of more than 73 points:** these were sent unscaled on the cluster (not moved into `hud_box_1`) and not copied to the
  HUD at all, because the copy buffers were 300 bytes. They are now up to 394 bytes (96 points plus the closing one). No picture
  had that many points yet (55 at most in 1.4.9, 41 now), so this hadn't shown.

### Changed
- `hud_union` `0` now turns off the grid join and the tooth removal too (1.4.7's drawing, for comparing).
- Joining takes about 0.35 ms per picture on a PC (1.4.9: 0.15 ms). It runs only when the picture changes. About 110 KB more
  static memory in each library that draws.

### Changed files
- Rebuilt: `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `librghook-most.so`, `librghook-both.so`, `libcpprobe.so` (all built
  with `hudshapes.h` / `hud.h`). Installer 1.5.0. No new imports, no division helpers (the grid uses a shift-and-subtract
  `udiv32`).
- Tests:
  - `tests/test_hud_shapes.py`:
    - the issue's lanes and U-turn combinations are one outline per lane;
    - the fork is one outline per colour;
    - no picture has teeth;
    - whole pictures may differ only next to an outline (now up to 8 % of samples, since thin lanes have many samples there);
  - new `tests/test_hud_issue16.py`:
    - scaling into `hud_box_1` and the HUD's box leaves no repeated points, spikes or teeth (fill and outline, the outline still
      closed);
    - an outline with nothing to clean is sent as it was;
    - a 90-point outline is mapped and copied (fails on 1.4.9);
  - `tests/test_hud_6wb_path.py`: the HUD copy may have fewer points than the cluster's.

### Known limits
- Not tried in a car. On the HUD the lane arrows are still small, because the copy is the cluster picture shrunk into
  `hud_box_2`.
- With the progress fill (`hud_fill`), parts of the arrow of one colour can still overlap where the fill colour lies between
  them in drawing order, as in 1.4.9.
- If anything looks worse, `echo 0 > /var/opt/hmi/data/rw/carplaymenu/hud_union` brings back 1.4.7's drawing for comparing.

## 1.4.9 (2026-11-24)

### Fixed
- **HUD-only install on a 6WB cluster: nothing on the cluster or the windscreen HUD** ([ghackt issue
  #13](https://github.com/ghackt/Carplay-advanced-installer/issues/13): 2018 F30 320i, 6WB with factory HUD, HUD-only 1.4.7, "BMW 6WB
  cluster + HUD"; CarPlay guidance on the centre screen, nothing in the cluster or HUD with either map app). No log came with the
  report, so this release fixes the two gaps in this setup that fit the symptom, and says more in the logs:
  - **The handles were guessed.** The cluster gives out its surface numbers (handles) when the BMW navigation sets up its HUD
    instances, once, at HMI start. In a HUD-only install the drawing runs in mm-ipod, which starts with each CarPlay connection, so it
    never saw that set-up and used a built-in 6WB profile (picture plane 0x1f/0x20). That fits some 6WB clusters (issue #2's F11) but
    not all: an F30 6WB drew on a 126 x 77 picture with 6WA-style numbers (PR #13). The full install learns the set-up in the HMI and
    keeps it; the HUD-only menu runs in the HMI too, but didn't listen. **Now it does:** a MOST client of its own that only listens
    (it sends nothing; mm-ipod is still the one sender) keeps each set-up it sees in `hud_handles` / `hud_handles_2`, and mm-ipod
    draws on those handles from its next start.
  - **A guessed 6WB layout is now checked.** When the 6WB layout comes from the menu's car type or the profile (not the `hud_layout`
    switch) and the cluster has no 221 x 158 plane, the 6WA layout is used instead, with the picture box fitted to the real picture
    size (126 x 77 gives (36,16)-(89,69), as PR #13's F30). It happens when either:
    - the picture answers a real size that isn't the plane's, or 0x1f answers 0 x 0 while picture 5 has a size;
    - or the cluster refuses the first picture's calls on the plane and takes none.
    Copies to the HUD (82/02) stay as chosen. A 6WB that answers 221 x 158 (issue #2's F10), or doesn't answer at all, is unchanged.

### Added
- New log lines:
  - The HUD-only menu: `CarPlayMenu: HUD-only: listening for the BMW navigation's HUD set-up ...` at HMI start, then
    `HUD: HUD-only: handles on 82/0x kept for mm-ipod: ...` for each terminal, or after 2 minutes that no set-up was seen.
  - mm-ipod: `HUD: cluster layout 6WA after all (...)` with the reason, and the picture sizes it found.
- `hud-probe` (installer) also shows those HUD-only menu lines from `/dev/shmem/carplaymenu.log`.
- Switch file `hud_learn` in `/var/opt/hmi/data/rw/carplaymenu/`: `0` turns the HUD-only menu's listener off. It is on by default.
- Installer note for HUD-only installs: restart the head unit once after installing, because the set-up is only learnt when the
  HMI starts.

### Changed files
- Rebuilt: `libCarPlayMenu-hud.so` (the listener), `libCarPlayMenu.so`, `librghook-most.so`, `librghook-both.so`, `libcpprobe.so`
  (all built with `hud.h`). Installer 1.4.9. No new imports, no division helpers.
- Tests: new `tests/test_hud_issue13.py` with a fake cluster:
  - the listener keeps both terminals' set-ups, never sends a message, and says once when it saw none in 2 minutes;
  - mm-ipod then draws on the kept handles, with copies on 82/02's own;
  - an F30-like 6WB (picture 5 126 x 77, no plane) goes to the 6WA layout, both by sizes and by refusals;
  - a 6WB with the plane, a silent cluster and the `hud_layout` switch are left alone;
  - a kept set-up whose picture isn't the plane.

### Known limits
- Not tried in a car. What the reporter (or anyone with a 6WB and no directions) should send, after one head-unit restart and a
  CarPlay route:
  - the output of the installer's `hud-probe` action (with CarPlay connected);
  - `/var/iap/rghook.log`;
  - the HMI version line.
  rghook.log shows whether the iPhone sends guidance at all (`IdentificationInformation patched`, `IdentificationAccepted`,
  `inject StartRouteGuidanceUpdates`). If it doesn't, the cause is on the iPhone side, not the cluster.
- If the cluster's own bar shows over the speed (as on PR #13's F30), `hud_hide` "21 22" hides it. With a learnt set-up it is hidden
  by itself.

## 1.4.8 (2026-11-24)

### Fixed
- **6WB cluster: lane arrows drawn as several boxes with outlines inside them** ([ghackt issue
  #12](https://github.com/ghackt/Carplay-advanced-installer/issues/12): F33 LCI, 6WB with windscreen HUD, `hud_linewidth` 1). The lane
  drawings are made of pieces laid over each other: shaft, bend and arrowhead. Up to 1.4.7 only pieces that shared an edge were
  joined into one polygon, so each overlapping piece was sent separately and on a 6WB got its own outline inside the arrow. This was
  worst on straight + left/right lanes. Thicker outlines (6 px before 1.4.7) mostly covered it, which fits the report. Pieces of
  one colour that overlap are now joined into one outline:
  - a straight + left lane is 2 polygons (the branch to take and the other branch) instead of 7;
  - one-way lanes are one polygon;
  - the same happens on the windscreen HUD copy, the 6WA and the MINI;
  - pictures need far fewer MOST calls (all test pictures with lanes: 2893 polygons down to 836).
  The filled area is unchanged: at crossings the outline moves by at most half a pixel. Anything that can't become one clean outline
  is left as before, such as a shape with a hole or two pieces that only touch at a corner.

### Added
- Switch file `hud_union` in `/var/opt/hmi/data/rw/carplaymenu/`: `0` draws overlapping pieces apart as in 1.4.7 (for comparing).
  Default on. A `CarPlayMenu: HUD: hud_union 0` line is logged when it is off.

### Changed files
- Rebuilt: `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `librghook-most.so`, `librghook-both.so`, `libcpprobe.so` (all built with
  `hudshapes.h`). Installer 1.4.8. No new imports, no division helpers.
- Tests: `tests/test_hud_shapes.py`:
  - every lane type is one polygon per colour, its raster unchanged away from the outline, and `hud_union 0` gives more polygons;
  - direct cases of the join: overlapping, a cross, one inside the other, apart, touching at a corner, a U closed into a ring (stays two);
  - whole pictures: the raster may differ only within 2 px of an outline (at most 3 % of samples).
  `tests/test_hud_6wb_path.py`: the echo test draws four pictures, since each picture is now fewer calls.

### Known limits
- Not tried in a car yet. With `hud_linewidth` 1 the lane arrows should show one outline each. If anything looks wrong,
  `echo 0 > /var/opt/hmi/data/rw/carplaymenu/hud_union` brings back 1.4.7's drawing after the next CarPlay connection (HUD-only) or
  a restart (full install). Photos with it on and off would help.
- Lane arrows on the windscreen HUD are still small: the HUD copy is the cluster picture shrunk into its box (`hud_box_2`).

## 1.4.7 (2026-11-23)

### Fixed
- **6WB cluster with a windscreen HUD: coarse, blobby arrows and lanes on the HUD** ([ghackt issue
  #9](https://github.com/ghackt/Carplay-advanced-installer/issues/9): F33 LCI, F32, Korean F32 LCI). The HUD gets a copy of the
  cluster's picture shrunk into its smaller picture box: in the reporter's log (35,4)-(85,67) of a 120 x 72 buffer, half the cluster
  picture's width. The outlines were drawn 6 px wide on both, so on the HUD they were twice as thick next to the arrow. The copy's
  outline width now scales with its box (3 px there, at least 1). The cluster keeps 6 px. That the look came back right after
  starting and stopping a BMW route (the navigation sets its own width until our next picture) fits this.

### Added
- Switch files in `/var/opt/hmi/data/rw/carplaymenu/` (6WB only), as the reporter asked:
  - `hud_linewidth`: the cluster's outline width, 0..20 (default 6).
  - `hud_linewidth_2`: the HUD copy's outline width, 0..20, instead of the scaled one.
  - `hud_box_1` "x0 y0 x1 y1": the cluster's own picture moved and resized into that box of the 221 x 158 plane (default
    (66,18)-(166,143)); the HUD copy keeps its own box (`hud_box_2`).
  Each is logged on a `CarPlayMenu: HUD:` line, with `outlines N px on the cluster, M px on the copies` once per session.

### Changed files
- Rebuilt: `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `librghook-most.so`, `librghook-both.so`, `libcpprobe.so` (all built with
  `hud.h`). Installer 1.4.7. No new imports.
- Tests: `tests/test_hud_6wb_path.py`: with the report's 120 x 72 answer the copies' box is (35,4)-(85,67) and their outlines 3 px,
  the cluster's 6; the default box 3 px; the switches; `hud_box_1` moving the cluster picture only; the 6WA unchanged.

### Known limits
- Not tried in a car. If 3 px still looks heavy, `echo 2 > /var/opt/hmi/data/rw/carplaymenu/hud_linewidth_2` (or 1), then the next
  CarPlay connection (HUD-only) or a restart (full install).
- The HUD copy is still the cluster's picture shrunk: thin details (lane arrows) stay small on a 120 x 72 buffer.

## 1.4.6 (2026-11-21)

1.4.5 with the fix from the G30's rghook.log (ghackt issue #5): the reporter's car sends the directions to the Ethernet KOMBI, which
1.4.5's MOST fix does not reach.

### Fixed
- **Ethernet KOMBI (G-series): the arrow went off mid-route and came back only with the next maneuver** (ghackt issue #5, the
  reporter's rghook.log from a 2018 G30 530i). The iPhone's app kept switching the route state through the route: Route Set, then
  No Route Set, Loading, No Route Set, Loading ... (1, 0, 3, 0, 3, 0, 3, 1). The KOMBI keeps the arrow for 8 s of No Route Set, but
  counted those 8 s from the last Route Set, time in Loading included, so the arrow was cleared every few cycles ("guidance gap
  longer than 8 s: route ended", four times in the log). Now Loading / Locating within a route restarts the 8 s, and while in them
  the arrow is still updated from what the iPhone sends (distance, next maneuver; never a "0 m" from a message without a distance).
  Only Arrived, a No Route Set longer than 8 s, or switching the directions off clears it.
- **MOST HUD, the same app:** every No Route Set cleared the picture at once until the next maneuver. It now gets the same 8 s, as
  the KOMBI has had since 1.3.1.

### Changed files
- Rebuilt: `librghook-kombi.so`, `librghook-both.so`, `librghook-most.so`, `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`,
  `libcpprobe.so`. Installer 1.4.6. No new imports.
- Tests: `tests/test_rgkombi.py`: 12 s of 0 / 3 / 0 / 3 keeps the arrow, the distance in Loading still sent, no "0 m", Route Set
  again without a whole graph.

### Known limits
- Not tried in a car. The MOST HUD's 8 s grace is not covered by a test (the worker loop); the KOMBI's is.
- What the speed camera alert itself sends is not in the log (debug_log was off).

## 1.4.5 (2026-11-21)

1.4.4 with the fix for ghackt issue #5 (G30 HUD) on the MOST HUD.

### Fixed
- **HUD: guidance gone after a speed camera alert, and alerts missing with both HUD effects on** ([ghackt issue
  #5](https://github.com/ghackt/Carplay-advanced-installer/issues/5), 2018 G30 530i, NBT Evo ID6). The HUD already stepped aside
  while the BMW navigation draws a whole picture, but a warning drawn with only a few calls (a speed camera alert) went unnoticed:
  it hid the CarPlay picture, which came back only with the next maneuver, and the blink and fill effects kept painting over the
  warning. Now any drawing by another client while the CarPlay picture is up pauses ours (no effects, no distance updates) until
  that client has been quiet for 4 s, then the CarPlay picture is drawn again whole. A client that keeps drawing for more than 15 s
  is ignored for the rest of the session, as before, so the picture can never be kept away for good.

### Changed files
- Rebuilt: `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `librghook-most.so`, `librghook-both.so`, `libcpprobe.so` (all built with
  `hud.h`). Installer 1.4.5. No new imports.
- Tests:
  - `tests/test_hud_6wb_path.py`: a warning by another client covers the picture, which is drawn again 4 s after it; nothing is
    covered without a picture; a sender that never stops is ignored after 15 s.

### Known limits
- The speed camera fix for the MOST HUD (issue #5) is built from the report (no log yet). If the warning shows for longer than 4 s without being
  redrawn, CarPlay's picture comes back over it after 4 s. A log with *HUD debug log* on during an alert shows the warning's calls
  (`HUD seen ... fkt ...` lines).
- Not tried in a car.
- The installer's supported list is not involved: iDrive 6 and every HUD-only install do not check the HMI build.

## 1.4.4 (2026-11-20)

1.4.3 with Restart CarPlay moved and working, and the fixes below.

### Changed
- **Restart CarPlay** is now in the main *CarPlay Advanced Settings* menu **right under *Car and HUD type***, in the full and the
  HUD-only menu (in 1.4.3 it was the last row). A test build gave it a Media/Radio row of its own; in the car that row landed under
  NBT-AAD's *Open Android Auto* and restarted nothing. There is one Media/Radio entry only.
- **Restart CarPlay stops only mm-ipod**, CarPlay's session process (checked: it never targeted Android Auto). Not nbt-aad or
  mm-renderer, not CarPlay's acpd, mdnsd or mm-renderer, never Connectivity. It now finds mm-ipod from `/proc/<pid>/exefile` or,
  where that cannot be read, from `/proc/<pid>/as` the way nbt-aad does (devctl `DCMD_PROC_MAPDEBUG_BASE`, the values from its
  binary), and logs every step on a `Restart CarPlay:` line in `/dev/shmem/carplaymenu.log`: each mm-ipod found (pid, path, how),
  stopped, the new session, or why not (no session, a refused signal with its errno). Its thread is detached.
- **Restart CarPlay when the HMI may not stop mm-ipod.** In the car the button still restarted nothing. The HMI process (where the
  menu runs) is likely not allowed to signal mm-ipod (the 1.4.1 reboot from the HMI did nothing either). Now, when a signal is
  refused, or the HMI sees no mm-ipod at all, the menu leaves a request in RAM (`/dev/shmem/carplaymenu-cprestart`) and
  `librghook.so`, which runs inside mm-ipod while *CarPlay directions in HUD* is on, ends mm-ipod itself within 300 ms (a process may
  always signal itself); Connectivity then starts a new session. Only a request newer than that mm-ipod and less than 10 s old counts.
  It is logged in `/dev/shmem/carplaymenu.log` (`asked mm-ipod to end itself`, `mm-ipod ended itself`) and `/var/iap/rghook.log`
  (`restart: asked by the menu`).

### Fixed
- **Roundabouts drawn straight through on the HUD** ([ghackt issue #4](https://github.com/ghackt/Carplay-advanced-installer/issues/4):
  KakaoNavi showed the 9 or 2 o'clock exit). The roundabout picture turns by the exit angle the iPhone sends; an app that sends none
  (or 0) got the straight-through picture. Then the angle now comes from the maneuver's text when it names a clock direction, as
  Korean navigation apps do ("9시 방향" = 9 o'clock, also "2 o'clock"), or else, for "take exit n", from the n-th road of the
  junction going round (anticlockwise, clockwise in left-hand traffic). An angle the iPhone does send is used as before. Applies to
  the MOST HUD and the KOMBI.
- **Lag when swiping or changing pages in CarPlay.** The knob / touchpad hook in Connectivity (`libcppinch.so`) looked up the original
  touch function again for every touch event: a library lookup (`dlopen` + `dlsym`) for each move of a swipe on the touchscreen, and
  for each touchpad event. It now looks each one up once. Each knob rotation also opened two switch files on the disk; the switches of
  the input path are now read at most once a second, so a menu change still applies within a second.
- **mm-ipod's iAP2 link held up by our code:**
  - The iPhone's route guidance went to a file on the flash disk (`/var/iap/pps/routeguidance`), written by mm-ipod's iAP2 reader
    thread about once a second while guiding. A slow flash write held the iPhone's whole link. The file is now in RAM
    (`/dev/shmem/carplaymenu-routeguidance`), written in place as one fixed record, since `/dev/shmem` has no rename (as NBT-AAD
    found). The old file is removed, and an old route can no longer show after a reboot.
  - HUD-only install: the MOST HUD started on that same reader thread right after the iPhone authenticated (loading the DSI library,
    reading a dozen switch files, connecting to MOST), and its threads ran at that thread's priority. It now starts on a thread of
    its own at normal priority (10), as the KOMBI sender already did.
- **mm-ipod or Connectivity not starting because of a missing or broken file of ours:**
  - The wrappers that start mm-ipod and Connectivity with our libraries now start the process without the library if it is missing,
    and start the original binary if our copy of it is missing (before, CarPlay or Connectivity did not start).
  - The plugin's copy of mm-ipod / Connectivity is now written aside and renamed into place only when complete, and made again
    when its size is not the original's. A copy cut by a power cut, or one left from before a head unit software update, used to stay
    forever.

### Changed files
- Rebuilt: `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `libcppinch.so`, `librghook.so`,
  `librghook-most.so`, `librghook-kombi.so`, `librghook-both.so`, `libcpprobe.so` (its HUD reads the new file path),
  `CarPlayMenu.xml`, `CarPlayMenu-hud.xml`. Installer 1.4.4; its HUD-only
  mm-ipod wrapper as above; `tools/hud_sim.sh` writes the new file. `libcpreboot.so` and `restart.sh` are unchanged from 1.4.2.
- New libc imports in the plugin, all used by programs that run on the NBT Evo (nbt-aad, HmiMain3D): `devctl`, `lseek`, `rename`,
  `pthread_detach`, `__get_errno_ptr`.
- Tests:
  - `tests/test_cprestart.py`: a fake `/proc` with real processes. Only mm-ipod is found (from `exefile` and from `as`), SIGTERM,
    SIGKILL when SIGTERM is ignored, Connectivity untouched, the new session seen, no session; refused signals: mm-ipod ends itself
    on the request, or is reported when it has no librghook.
  - `tests/test_rghook_restart.py`: which requests end an mm-ipod (newer than its start, under 10 s, the clock's wrap).
  - `tests/test_pinch_paths.py`: the hook against a stand-in `libconn_carplay.so`. 300 touch events make 1 library lookup (300 in
    1.4.3), and 200 knob rotations read the switches once.
  - `tests/test_wrappers.py`: the three wrappers run with each file present and missing; the atomic copy.
  - `tests/test_menu_car_type.py`: one Media/Radio entry, Restart CarPlay under Car and HUD type in both menus.
  - `tests/test_hud_6wb_path.py`: the HUD reads the padded record as before.
  - `tests/test_rghook_roundabout.py`: the exit angle from the clock direction (Korean and English) and from the exit number, the
    iPhone's own angle kept, other pictures untouched.

### Known limits
- The restart from inside mm-ipod needs *CarPlay directions in HUD* on (librghook is in mm-ipod only then).
- Not tried in a car. That Connectivity starts a new session by itself while the iPhone stays connected is expected from its
  starting mm-ipod for every session, but not confirmed. If the log says `no new CarPlay session within 30 s`, unplug and reconnect
  the iPhone.
- The roundabout fix is built from the report's description (no log yet): if KakaoNavi words its roundabouts differently, the HUD
  still draws them straight. With the switch file `debug_log` in `/var/opt/hmi/data/rw/carplaymenu/`, `/var/iap/rghook.log` shows
  the text it sends (the `RG 0x5202` lines).
- The swipe-lag fix covers what our code added to each touch. With *Full-screen CarPlay* on, the iPhone also renders a bigger
  picture (1184 to 1440 wide), which this release does not change.

## 1.4.3 (2026-11-20)

### Changed
- **Restart head unit is now Restart CarPlay**, and it restarts CarPlay instead of the head unit. It is NBT-AAD's restart routine,
  taken from the nbt-aad program (`nbt::mmr::Launcher::stop` / `findProcess`), aimed at CarPlay instead of NBT-AAD:
  - **find:** CarPlay's session process **mm-ipod** is found the way nbt-aad finds its processes, by scanning `/proc` and matching
    the end of each `/proc/<pid>/exefile` path. That covers the system's mm-ipod and the wrapper's copy.
  - **stop:** SIGTERM, then up to 10 checks 50 ms apart; if it is still there, SIGKILL, then up to 10 checks 20 ms apart.
  - **new session:** Connectivity, which starts mm-ipod for every CarPlay session, starts a fresh one. The plugin watches up to 30 s
    for it and logs it.
  - **never Connectivity:** stopping it makes the head unit's watchdog reset the unit a minute later.
  - **runs in a thread of its own**, so the menu answers at once.

  It applies everything mm-ipod reads when it starts. In the HUD-only install that is the whole HUD: Car and HUD type, HUD effects,
  effect colour and the debug log, with no reboot. The full menu keeps *Restart to apply* to restart the head unit, with 1.4.2's ECU
  reset first. Every step is in `/dev/shmem/carplaymenu.log` (`Restart CarPlay: ...`).
- **HUD effects:** *Effect colour >* is now the first row, above *Fill toward the turn* and *Blink near the turn*, in both menus.

### Changed files
- New: `src/cprestart.h`. Rebuilt: `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `CarPlayMenu.xml`, `CarPlayMenu-hud.xml`,
  `CarPlayMenu_ALL_Texts.zip` (text 32 "Restart CarPlay"). `libcpreboot.so` and `restart.sh` are unchanged from 1.4.2.
- Tests: `tests/test_cprestart.py` (a fake `/proc` with real processes: only mm-ipod found, SIGTERM, SIGKILL when SIGTERM is
  ignored, Connectivity untouched, the new session seen, no session); the main menu and HUD effects order in
  `tests/test_menu_car_type.py`.

### Known limits
- In the car, this build's Restart CarPlay did nothing; see 1.4.4.
- Not tried in a car. That Connectivity starts a new session by itself while the iPhone stays connected is expected from its
  starting mm-ipod for every session, but not confirmed. If the log says `no new CarPlay session within 30 s`, unplug and reconnect
  the iPhone.

## 1.4.2 (2026-11-20)

### Changed
- **Car and HUD type** is now in the main *CarPlay Advanced Settings* menu, right after *HUD effects >*, in the full and the HUD-only
  menu (it was under HUD effects).
- **Restart head unit** is now the last row of the main menu, in both menus (it was at the end of Car and HUD type).

### Fixed
- **The head unit did not restart from the Restart head unit button.** 1.4.1 called the reboot (`sysmgr_reboot`) from a process
  the HMI started. That is not the installer's root shell, and the unit did not restart or acknowledge anything. The button now sends
  the restart the phone app CarPlay Advanced Installer 1.6.7 uses (taken from the app: `HeadUnitReset` / `HsfzCodec`). That is a
  diagnostic **ECU reset, UDS `11 01`, to the head unit (ECU 0x63) from tester 0xF4 in a BMW HSFZ frame on TCP 6801**. As in the
  app, the head unit must first identify itself (ReadDataByIdentifier 0xF187 or 0xF190). The reset is sent once and never repeated;
  `51 01` is the head unit's acknowledgement, and "response pending" (`7F 11 78`) is waited out. From inside the car it goes to the
  head unit's own HSFZ port: 127.0.0.1 first, then the unit's other IPv4 addresses. If there is no acknowledgement, or the unit is
  still running 15 s later, the old reboot call follows as a fallback. Every step goes to `/dev/shmem/carplaymenu.log`
  (`ECU reset: ...`).
- **Restart to apply** (full menu, `restart.sh`) sends the same ECU reset first.
- The installer's own restart (`--restart-hmi`, `restart`) is unchanged: `libcpreboot.so` sends the ECU reset only when the menu asks
  for it (`CPREBOOT_HSFZ=1`).

### Changed files
- Rebuilt: `libcpreboot.so`, `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `CarPlayMenu.xml`, `CarPlayMenu-hud.xml`; `restart.sh`
  edited.
- Tests: `tests/test_reboot_hsfz.py` (`reboot.c` built for the computer against a fake HSFZ server: acknowledged, second DID,
  no identity, refused, sent without an answer, no port, without the switch) and the main-menu layout in
  `tests/test_menu_car_type.py`.

### Known limits
- Not tried in a car. That the head unit's HSFZ port answers from inside the unit (127.0.0.1 or its own address) is expected from the
  app reaching it at the unit's address, but not confirmed. If the log shows `no HSFZ port with ECU 0x63 on this unit`, the old reboot
  call is what remains.

## 1.4.1 (2026-11-20)

### Added
- **Car and HUD type > Restart head unit.** A button at the end of the Car and HUD type submenu, in the full and the HUD-only
  menu, that reboots the head unit when a car type choice has not taken by itself. With the full install it does what *Restart to
  apply* does (`restart.sh`). The HUD-only install has no `restart.sh`, so there it starts the same reboot directly
  (`libcpreboot.so`: flush, then `sysmgr_reboot`). The boot-loop guard counts it as an asked-for restart, not a failed boot.

### Changed
- Rebuilt: `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `CarPlayMenu.xml`, `CarPlayMenu-hud.xml`, `CarPlayMenu_ALL_Texts.zip`
  (text 32 "Restart head unit").
- Tests: `test_restart_head_unit_row` in `tests/test_menu_car_type.py`.

### Known limits
- Not tried in a car. Like *Restart to apply*, it reboots at once, with no confirmation.

## 1.4.0 (2026-11-20)

1.3.11 plus the car type setting below. (The 1.3.12 made earlier from the 1.3.1-6wb merge was withdrawn and is not part of this.)

### Added
- **HUD effects > Car and HUD type.** A submenu, in the full and the HUD-only menu, to say which cluster and HUD the car has instead
  of letting the plugin guess:
  - *Automatic* (default): detection as before.
  - *BMW 6WA cluster* (also an analog cluster with a windscreen HUD, as in issue #27): the BMW picture box even on a unit that
    carries the MINI layout package, and the 6WA layout.
  - *BMW 6WB cluster*: the 6WB layout without asking the cluster, and no copies to a windscreen HUD.
  - *BMW 6WB cluster + HUD* (issues #2, #25, #26): the 6WB layout, drawn on the cluster (82/00) and copied to the windscreen
    HUD (82/02).
  - *MINI*: the MINI picture box and the 6WA layout.

  The menu writes the switch file `hud_car` (`auto`, `6wa`, `6wb`, `6wb_hud`, `mini`). It applies after a restart with the full
  menu, and at the next CarPlay connection with the HUD-only menu. `hud_layout`, `hud_box` / `hud_box_6wa` and `hud_inst` still
  decide over it. A measured picture buffer still fits the box as before. No effect on an Ethernet KOMBI (G-series, J29).

### Changed
- `hud-probe` lists `hud_car` and the plugin's car type line.
- Switch words may contain `_` (and `-` is read as `_`).
- Rebuilt: `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `librghook-most.so`, `librghook-both.so`, `libcpprobe.so`,
  `CarPlayMenu.xml`, `CarPlayMenu-hud.xml`, `CarPlayMenu_ALL_Texts.zip`.
- Tests: `tests/test_menu_car_type.py` (both menus, the plugin's table, texts, hud.h's words) and the car types in
  `test_hud_6wb_path.py`.

### Known limits
- Not tried in a car. The menu texts are English in every language, like the rest of the menu.

## 1.3.11 (2026-11-20)

From st1ng issue #27 (`ID5_1903-490-1837J Build 41`, Korea, HUD-only install with 1.3.0: the CarPlay directions show in the
factory HUD, but no street or road name). The F10 of issue #25 also logged `no street from the iPhone (maneuver_road and
current_road empty)`.

### Fixed
- **Empty street line when the iPhone sends no road name.** The street line now falls back from the road after the maneuver, to
  the current road, to the iPhone's maneuver description. librghook already received that description but the HUD never used it.
  The log says which one it used. Switch `hud_street` = `road` keeps road names only, as before.
- **Hangul.** Korean road names go as before (UTF-16 on 6WA/MINI; on a 6WB, the 1.3.9 coding). If the cluster or HUD refuses a
  text with Hangul, the texts go again with Hangul romanized (Revised Romanization, each word capitalised: 강남대로 becomes
  Gangnamdaero). On a 6WB that means ISO-8859-15. Switch `hud_text_enc` = `roman` always romanizes, for a HUD that accepts Hangul
  but draws nothing.

### Changed
- Rebuilt: `librghook-most.so`, `librghook-both.so`, `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `libcpprobe.so`.
- `src/hud.h`: the guidance file's path is a build macro (`HUD_PPS`, same default) so tests can feed it.
- Tests (`test_hud_6wb_path.py`): street fallback order, `hud_street road`, romanization, refused Hangul then romanized (6WA and
  6WB), accepted Hangul unchanged.

### Known limits
- The cause in issue #27 isn't confirmed without that car's `/var/iap/rghook.log` (HUD debug log on, during a route on named
  roads). Both reports were short test drives (a car park, 200 m), where Apple Maps often has no road name.
- That car's HmiMain3D (`233ac909…`) is a second 1903 Build 41 variant, not the one in `supported_table` (`027cf939…`). The
  HUD-only install doesn't need it; a full install there would go through the HMI scan.

## 1.3.10 (2026-11-20)

From st1ng issue #25 (BMW F10/F11, `ID5_1807-490-1809H Build 29`). With the phone app's Update28 (1.3.8) the reporter saw the
directions in the cluster and in the windscreen HUD: 1.3.8's 6WB and HUD fixes work in that car. The app still said "This software
is not in the supported list" and installed HUD-only.

### Why the full install still isn't offered
- ghackt's phone app (Carplay-advanced-installer) has its own built-in list of supported HmiMain3D / libconn_carplay.so hashes and
  chooses `--mode hud` or `--mode full --hmi <build>` before it runs this script. 1807 is not in that list yet, so adding it to
  this script's `supported_table` (1.3.7) does not change what the app chooses. The script itself accepts
  `install --mode full --kind id5 --hmi ID5_1807-490-1809H_Build_29`.
- The app needs a new entry: HmiMain3D `5e74cde50c01dbf9c104188fadf50c6f8642c5d0715038d150d85dda4e2112c7`, build
  `ID5_1807-490-1809H_Build_29`, kind `id5`, full mode. Its libconn_carplay.so hash has not been reported. If the app also
  requires that hash, it has to come from the car (`sh carplay-advanced.sh status`).

### Changed (installer only, the plugin libraries are unchanged from 1.3.9)
- A HUD-only install on a build that is in `supported_table` now says so in its log, with the command for the full install, so
  the reason shows in an app's log.
- A HUD-only install on iDrive 5 no longer ends with "Fullscreen, knob tilts and the touchpad are native on iDrive 6". It now says
  they need the full install. The iDrive 6 wording is unchanged.
- Tests: `test_hud_only_note_for_a_supported_build`, `test_hud_only_end_message_by_kind`.

## 1.3.9 (2026-11-20)

From issue #26 (BMW with a 6WB cluster and a windscreen HUD, `ID5_2007-510-2013A Build 26`, `hud_inst` "0 2"): Chinese street
names showed as question marks, and the HUD cut the arrow off.

### Fixed
- **Chinese (and other non-Latin) street names on a 6WB showed as "?????"** (`setText`). Up to 1.3.8 the plugin itself replaced
  every character outside ISO-8859-15 with `?` on a 6WB. Now Latin text keeps ISO-8859-15, and any other text goes as UTF-16 (MOST
  coding 00, as on the 6WA and MINI). If the cluster refuses that, it tries UTF-8 and then Latin only (the rest left out, never
  `?`), drawing the texts again each time. Switch `hud_text_enc` = `utf16`, `utf8` or `latin` fixes one coding.
- **The windscreen HUD cut the arrow off** (`box2Points`). The HUD on 82/02 showed only the top of the copied picture, and a
  straight line cut off the arrowhead at about y 90 of the plane, while the cluster showed it whole. The copies' picture now goes into
  its own box: switch `hud_box_2` (`x0 y0 x1 y1` in plane coordinates, or `full` for unchanged); else the box fitted to 82/02's
  picture buffer if it answers a size smaller than 221 x 158; else (88,12)-(144,82), above the cut. The cluster's own picture is
  unchanged.
- The plugin build had no `strncmp`; the switch words are compared by a small helper instead.

### Changed
- Rebuilt: `librghook-most.so`, `librghook-both.so`, `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `libcpprobe.so`.
- Tests (`test_hud_6wb_path.py`): codings and fallbacks (Latin, Chinese as UTF-16, refused UTF-16 / UTF-8, fixed by switch, 6WA
  unchanged), and the copies' box (default, fitted to a smaller 82/02, full-plane answer, `hud_box_2` both forms).

### Known limits
- Whether the 6WB's font has Chinese characters is not known. If names show as boxes or nothing, set `hud_text_enc` to `latin`.
- The HUD box is placed from one photo. If the arrow is still cut or too small, set `hud_box_2` (for example `80 10 152 100`) and
  report what shows. Both changes are untried in a car.

## 1.3.8 (2026-11-20)

From the HUD debug log of a BMW F10 with a 6WB cluster and a windscreen HUD (NBT Evo retrofit, `ID5_1807-490-1809H Build 29`,
HUD-only install, MOST; ghackt/Carplay-advanced-installer issue #2).

### Fixed
- **6WB cluster taken for a 6WA** (`detectLayout`, `layoutRetry`). This cluster answers ImageGetSize for the 6WB plane 0x1F
  (221 x 158) and also for handle 5 (126 x 126). 1.3.6 chose 6WB only when 5 did not answer, so it drew on the 6WA handles 1..6:
  the cluster accepted every call and showed nothing. Now 0x1F answering 221 x 158 means 6WB, whether 5 answers or not. The log
  also prints 0x1F's size (`layout probe: 0x1f is 221 x 158`). Confirmed in that car by forcing it with `hud_layout` = `6wb`.
- **Nothing sent to the windscreen HUD on a 6WB** (`mirror6wb`). Both HUDTerminals were on the cluster (82/00 and 82/02 at device
  0102), but copies to 82/02 only started after the BMW navigation was seen setting it up. A HUD-only install starts after that
  set-up, so it logged `copies 0`. Now, on a 6WB with 82/02 in the registry, every picture and text also goes to 82/02 with the
  same 6WB handles. 82/02's own handles replace them once its set-up is seen. `hud_inst` = `0` turns the copies off. A 6WA or a MINI
  is unchanged, because there 82/02 is the cluster's own terminal.

### Changed
- Rebuilt: `librghook-most.so`, `librghook-both.so`, `libCarPlayMenu.so`, `libCarPlayMenu-hud.so`, `libcpprobe.so`.
- Tests: `test_hud_6wb_path.py` has a fake F10 cluster that answers both sizes, plus checks that copies go to 82/02 (same handles,
  the size question kept on 82/00), that `hud_layout` starts them too, and that none are sent without 82/02, with `hud_inst` `0`,
  or on a 6WA.

### Known limits
- Whether 82/02 is this car's windscreen HUD, and whether it takes the 6WB handles, is untried. If it stays dark, run the
  installer's `hud-probe` (sizes 0x01..0x40 on both terminals, `6wb-hud` / `6wa-hud` test pictures) and send `/var/iap/rghook.log`.

## 1.3.7 (2026-11-20)

### Added
- **Support for HMI `NBTevo_ID5_1807_Release ID5_1807-490-1809H Build 29`** (BMW F11 NBT Evo retrofit, 6WB cluster with HUD;
  ghackt/Carplay-advanced-installer issue #2). The full install now offers every option on this build: Full-screen CarPlay, knob
  tilts, touchpad (tap as click, two-finger back), rotation as zoom and the HUD directions. Before, it got only the HUD-only install.
  - Its HMI is 006_017_006's code moved by 0x2f28: handleTouchInput 0x43ef54, controller send 0x1fd9fe4, track send 0x1fd9f44,
    proxies +0x4e60 / +0x52b0, CTouchData +4 / +8 / +0x14 / +0x18.
  - Knob tilts: `src/tilt_1807.json` (19 words). As in 1903, "pressed" is kept in r7, so the two words that store it use r7.
  - Full-screen CarPlay: `kFsCode1807`, the seven CARPLAY_FULLSCREEN (variant 0x9c71) reads forced on, as in 006.
  - The installer's HMI scan finds all of it, flag code included, and its output matches the built-in table (`scan` row).
- `supported_table`: HmiMain3D `5e74cde50c01dbf9c104188fadf50c6f8642c5d0715038d150d85dda4e2112c7` and its scan hash.
  `install --full` installs without asking on this build.
- Tests: `test_kbuilds_1807`, `test_installer_lists_1807`, and, with `CPA_HMI_1807` set to the stock HmiMain3D, `Build1807`
  (every word the plugin compares before it writes) and `HmiScan1807Test` (the scan gives exactly the built-in values).

### Changed
- `plugin/libCarPlayMenu.so` and `plugin/libCarPlayMenu-hud.so` rebuilt with the new build entry. The other files in `plugin/`
  are unchanged.
- `hud_reports`: the 1807 line notes that it has been a known build since 1.3.7.
- README and AGENTS.md: the supported-software tables list 1807-490 Build 29.

### Known limits
- This build's `libconn_carplay.so` hash has not been reported, so its entry is matched by HmiMain3D alone. Run
  `sh carplay-advanced.sh status` on the car and report the hash to add the row.
- Its layouts and `carplay.ini` have not been seen, so it uses 006's settings (`pbw 1, pbwBmw 1, ini 1`). If the layout does not
  match, the plugin logs that and changes nothing.
- Not tried in a car in full mode yet.
- The blank HUD from issue #2 is not addressed by this release. Needed: `/var/iap/rghook.log` with "HUD debug log" on, after a
  CarPlay route.
