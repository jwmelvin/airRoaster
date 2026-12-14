# roast-space — choosing the curve, not just following it

> **This file: the effort to map what a roast *is*, in coordinates that matter
> to the cup.** Started 2026-11-15. The cascade work (state-history-*.md) made
> the machine follow a background to about 1 degC from 110 s to DROP. That
> answers "can it follow a curve". This asks "which curve".
>
> Results go in § Record at the bottom, newest last. What is planned and not yet
> run is § Experiments.

## 1. The coordinates

A roast is three phases, split at two events:

| phase | from → to | what sets the boundary |
|---|---|---|
| **dry** | CHARGE → DRY END | a convention: BT 149.6 on this probe |
| **Maillard** | DRY END → FCs | the **bean**: first crack happens at its own BT |
| **development** | FCs → DROP | the operator |

**First crack is the anchor.** Its temperature is a property of the lot,
measured and not chosen (`tools/analysis/beans.py`). Its *time* is chosen. DROP
is then written relative to it. A roast is the vector

```
( t_DE,  t_FC,  T_FC [measured],  dt_dev,  dT_dev )   + a shape per phase
```

with `dt_dev = t_DROP − t_FC` and `dT_dev = BT_DROP − T_FC`.

**The phases order the effects.** Reactions after first crack run fast and
faster with temperature, so ten seconds there are not ten seconds of Maillard,
and the quantity of interest is a nonlinear integral (§ 3). That is also why the
development phase gets its own two coordinates instead of being "the tail of
the curve".

## 2. What the machine leaves free

- **0 → TP is physics.** Mass, charge temperature and the machine decide the
  dip. Nothing there is a choice.
- **TP → about 110 s is only loosely ours.** The loop is still recovering from
  the charge; a heavy bed ran 8.5 degC behind at 60 s (roast 63). Shape claims
  about the dry phase have to be made on what the bed did, not on what was asked.
- **110 s → DROP is followed to about 1 degC**, with a known drying dip of about
  1.2 degC near 180-200 s. This is the region the roast space is actually
  explored in: late dry, all of Maillard, all of development.
- **The RoR ceiling** is 72 degC/min delivered (roast 54).

## 3. Development is nonlinear — a working index

A hypothesis, not a result:

```
D(Q) = integral from FCs to DROP of  Q ^ ((BT − T_FC) / 10)  dt        [seconds]
```

`Q` is a Q10: how much faster development runs per 10 degC. At `Q = 1` it is
plain development time. Roast chemistry suggests somewhere in 2-3. **Nothing
here has measured it.** Its job is to turn `(dt_dev, dT_dev)` into one number
that predicts roast degree, so that a short hot development and a long cool one
can be called equal or not.

**The measured side of roast degree is weight loss and ground colour.** Weight
loss is machine-independent, which is what lets the Behmor history speak to this
roaster at all. Colour is read on the operator's meter and logged in Artisan's
`ground_color`; `scorecard.py` prints it. Readings begin at roast 64.

**What the meter's number is** (a MAX30101 running
[juztins-lab/roast-meter](https://github.com/juztins-lab/roast-meter), source
read 2026-11-15; a fork for improving it is at `~/src/roast-meter`. The unit's
own stored constants are unconfirmed):

- **Infrared only.** Red and green are switched off; the reading is the 880 nm
  LED's reflected count, the band commercial meters use.
- `x = IR count // 1000`, then **`reading = round(x − (117 − x) × 0.165)`**,
  i.e. `1.165 x − 19.3`. The firmware labels this "agtron"; 117 and 0.165 are
  its defaults. **Higher is lighter.** 94 is `x = 97`, 82 is `x = 87`.
- **Calibrated at one point**: the LED current was set so baking soda reads the
  community's agreed 230 (`x ≈ 214`, about 80 % of the sensor's full scale).
  That fixes the gain against a white standard on the day it was done.
- **One step of `x` is 1.165 units**, so the display cannot resolve better than
  about 1.2.
- **Nothing is referenced at read time.** The count scales with LED
  temperature (the operator warms it at least 60 s) and with how the grounds
  are packed against the window, and there is no dark reading. A baking-soda
  read at the start of a session is the check that the 230 still holds.

## 4. What the logs already say (2026-11-15)

**Eighteen airRoaster roasts carry both an FCs mark and a weight out, and
seventeen of them sit in one corner.**

| | `dt_dev` | `dT_dev` | weight loss |
|---|---|---|---|
| roasts 41-62 (17 roasts, 4 lots) | 19.5-36 s | +2.3 to +4.3 | 10.6-12.8 % |
| roast 63 (`C1066`, 500 g) | 57.5 s | +6.4 | 12.4 % |

Across them weight loss does **not** track development: `r = +0.28` on
`dt_dev`, +0.27 on `dT_dev`, +0.29 on `D(2)`, residual rms **0.59 %**. That is
not evidence against the index. The span of development is too narrow to see
anything through the noise, and the noise is itself the finding: **`C1043`
alone reads 10.6-12.5 % at essentially one development** (roasts 43-62). Lot
moisture, chaff and the scale are all in that number.

**So a roast-level pair has to be far enough apart to clear 0.6 %.** That sets
the spread of the first experiment.

**`C1055` on the Behmor**, eleven roasts 2025-03 to 2026-05: weight loss
**13.1-15.3 %, median 14.3**, with `dt_dev` 50-122 s. The operator's judgement
of those is "easy to overroast, it takes off at the end". The one earlier
airRoaster roast of it (roast 8, 575 g, pre-cascade) lost 13.6 %. So this lot's
unexplored region is **below 13 %**.

## 5. The roast spec: three points and the slope at first crack

**A roast is specified by where it has to be and how fast it is going when it
cracks:**

| | what is given | |
|---|---|---|
| DRY END | time, at BT 149.6 | fixed point |
| **FCs** | time, at the lot's `T_FC` | fixed point |
| **slope at FCs** | `S_FC`, degC/min | **the roast parameter** |
| DROP | `dt_dev` after FCs, `dT_dev` above it | fixed point |

**The shape between the points is the engine's business, not a roast
parameter.** The engine is `tools/make_background.py` and the models it reads
(the dip, the plant card, the drying term, the bean table). It takes this spec
plus the batch (mass, charge temperature, moisture, lot) and returns the
background: the dip as physics, then a RoR that is smooth and monotone through
the points. How well its curve turns into the roast that was asked for is what
[playbook-model-feedback.md](playbook-model-feedback.md) measures and corrects.

**The engine takes the whole spec** (since 2026-11-15):

```
make_background.py --dry-end 192:149.6 --fcs <t>:<T_FC> --ror-at-fcs <S_FC> \
    --drop-after <dt_dev>:<dT_dev>
```

The single RoR curve has four parameters and is used up by DRY END, FCs, the
slope and the ramp. So `--drop-after` cuts it at FCs and gives development a
segment of its own: RoR leaves at `S_FC` and decays exponentially at whatever
rate lands `dT_dev` in `dt_dev`, exactly, on the grid the file ships on. RoR is
continuous through crack; its own slope steps there, and the tool prints both
sides.

**The tool refuses a DROP that needs RoR to rise after crack**, i.e. any
`dT_dev` above `S_FC * dt_dev`. That bound is the "takes off at the end" guard
written as a spec.

**`--hold` (default 30 s with `--drop-after`)** carries the curve and the file's
DROP mark past the intended drop. Artisan stops updating SV at the background's
DROP mark less the lookahead, so a mark placed at the real drop freezes the
target if the crack is late (roast 63's last 13 s). **Drop by the clock or the
spec, never by the mark.**

`--development <s>` (slope pinned, DROP temperature follows) and `--drop <t>:<BT>`
(DROP pinned, slope follows) still author the uncut curve.

**What the logs already say about the slope (2026-11-15).** Measured as the BT
slope over FCs ± 15 s, against the background's over the same seconds, on the
ten roasts from 49 to 63 that have both:

```
achieved − specified = −0.70 degC/min, sd 0.68        (range −2.28 to 0.00)
```

**The bed goes through first crack slower than the curve says, by about 0.7.**
And every one of those specs sat between 8.1 and 9.5, so the parameter this
effort is built on has never been varied. Two specs closer than about 1.5
degC/min cannot be told apart in one roast.

## 6. Experiments

| # | question | design | status |
|---|---|---|---|
| **S1** | does roast level show up in weight loss and in the cup? | `C1055`, two 462 g batches at one total time: A light (roast 64), B with crack 44 s sooner and +10.6 after it | **run — § 7. Weight loss: yes. Cup: outstanding** |
| S2 | is `D(Q)` the right index: do a short-hot and a long-cool development with equal `D` roast the same? | ready to author | needs tooling |
| S3 | **the slope at FCs as the variable** | same three points, `S_FC` about 6 against about 10 | ready to author |
| S4 | Maillard length at fixed development | move `t_FC` with `t_DE` and the development segment held | ready to author |
| S5 | does lower airflow change the cup? | pairs differing only in fan, off the loft floor | not scheduled; the loop is fan-sensitive |

## 7. S1 — result: roast level resolves in weight loss, by three times the noise

Two 462 g batches of `C1055` at one total time (2026-11-15). Records: § Roast 64,
§ Roast 65.

| | **A — roast 64** | **B — roast 65** |
|---|---|---|
| background | `profile_462g_m5C_space_v9.alog` | `profile_463g_m18C_fast_v10.alog` |
| FCs | 201.8 @ 6:50 | 201.2 @ 6:06 |
| slope at FCs | 6.6 | 11.0 |
| DROP | 205.3 @ 7:27 | 211.8 @ 7:29 |
| development | 37 s, +3.5 | 83 s, +10.6 |
| `D(2)` / `D(3)` | 42 / 46 | 126 / 163 |
| **weight loss** | **12.34 %** | **14.20 %** |
| **ground colour** (operator's meter) | **94** | **82** |

**+1.86 % of weight loss for 3× the development index**, against 0.59 % of
scatter. B's 14.2 % is the median of this lot's Behmor history (14.3), the
roasts the operator called overroasted; A's 12.3 % is below anything it has had.
**The cup comparison is outstanding**, and it is between two roasts that differ
in crack time, slope through crack and finish, not along one variable. Two
points cannot say what `Q` is.

**Colour agrees: 94 against 82**, 12 units for 1.86 % of weight loss, about 6.5
units per percent on this lot. Each roast was read twice and the two reads
agreed, so the difference is at least ten times the 1.2-unit resolution.
What colour can do that weight loss cannot is separate moisture leaving from
browning: two roasts at one weight loss and different colour, or the reverse,
would be the first evidence about path (S2) that does not need a cup.

**`T_FC` for `C1055`: 201.8 and 201.2**, marked by ear on roasts whose crack was
hard to hear. The operator's standing estimate is about 200.

## Record

### Roast 64 (2026-11-15, 17:26) — S1 batch A: 462 g `C1055`, DROP 205.3 at 7:27

`scorecard.py 64`, against `profile_462g_m5C_space_v9.alog`:

```
charge       BT 130.3, inlet 140.2, fan 65@1 63@12 62@17 61@24, held 61
TP           47.5 @ 27 s          (curve 56.0 @ 29 s)
e 45/60/90/120       −8.72 / −7.29 / −0.40 / +1.31
entry slope 85-115   +5.17 degC/min     -> the 120-230 s window is unscored
e 180/240/300/360    −1.40 / −0.87 / −0.53 / +1.30       rms DRY END-FCs 1.09
DRY END      195 s (+2.5 s)
FCs          201.8 @ 410 s        slope 6.6 (curve 7.9)
development  37 s, +3.5, D2 42, D3 46, mean e +1.10
DROP         205.3 @ 447 s        weight loss 12.34 %   ground colour 94
```

- **The dip was 8.5 degC deeper than the model's.** Roast 63 (500 g, another
  lot) missed by 1.7 the same way. Charge and preheat matched the spec (BT
  130.3, inlet 140.2), so it is the beans, the lot, or the 12.9 degC room. The
  log's `greens_temp` was entered afterwards as the nominal −5.0;
  `moisture_greens` reads 0.0, i.e. not entered.
  **Watching: dip, one roast.** B is authored at a nominal −18 to match.
- **`T_FC` for `C1055` on this probe: 201.8** (n = 1), the highest of any lot on
  the airRoaster.
- **The bed gained on the curve before crack while the loop was taking heat
  away.** `e` went −0.53 → +1.30 between 300 and 360 s as the inlet came down
  241 → 232, and the drive fell from 62 degC at 4:41 to 26 at FCs. Roasts 62 and
  63 are flat over the same stretch (+0.2, +0.1). That is consistent with the
  operator's "takes off at the end", and it is one roast. **Watching:
  development, one roast.**
- **Slope at FCs 1.3 under the curve**, in line with the −0.70 ± 0.68 on record.
- The tracking error from DRY END to FCs (rms 1.09) is about twice roasts 60-63.
- 37 s and +3.5 at 12.34 % sits inside the 400 g series' corner, as designed.


### Roast 65 (2026-11-15, 17:48) — S1 batch B: DROP 211.8 at 7:29, 14.20 %

`scorecard.py 65`, against `profile_463g_m18C_fast_v10.alog`:

```
charge       BT 134.3, inlet 140.8, fan 64@1 62@8, held 62
TP           45.6 @ 32 s          (curve 47.8 @ 29 s)
e 45/60/90/120       −6.68 / −7.84 / −1.95 / +0.04
entry slope 85-115   +5.32 degC/min     -> the 120-230 s window is unscored
e 180/240/300/360    −1.75 / −1.47 / −0.40 / +1.81       rms DRY END-FCs 1.25
DRY END      195 s (+3.5 s)
FCs          201.2 @ 366 s        slope 11.0 (curve 10.7)
development  83 s, +10.6, D2 126, D3 163, mean e +1.03
DROP         211.8 @ 449 s        weight loss 14.20 %   ground colour 82
```

**Against the prediction written before it ran:**

| | predicted | got | |
|---|---|---|---|
| TP | 47-49 | 45.6 | 1.4 under the band, and on the cold side |
| FCs | 201.8 ± 1, 6:08-6:22 | 201.2 @ 6:06 | temperature held; 2 s early |
| `e` from 300 s to FCs | up 1-2 | **+2.2** (−0.40 → +1.81) | held, a little over |
| DROP at 7:27 | 211-212.5 | 211.8 @ 7:29 | held |
| weight loss | above 13.0 % | 14.20 % | held |

**Not as planned:** the fan went 64 → 62 at 8 s instead of repeating A's
65/63/62/61 schedule, charge BT was 134.3 against A's 130.3, and `moisture_greens`
again reads 0.0 (`greens_temp` was entered afterwards as the nominal −5.0).

- **The dip input was the right correction.** Authored at a nominal −18, the
  curve's TP was 2.2 above the bed's; at −5 it was 8.5 above (roast 64).
- **The first minute did not improve with it**: `e60` is −7.8 with the TP
  matched, against −7.3 with it missed by 8.5. What that means took a back-test
  to read, and it is § Ramp revision below: roast 64's lag was the dip mismatch
  and this roast's is the ramp.
- **The late gain repeated.** `e` over 300 → 360 s: roast 64 **+1.8**, roast 65
  **+2.2**; roasts 62 and 63 +0.3 and +0.1. Both `C1055` roasts ran 1.3-1.8 degC
  ahead from 330 s to FCs with the inlet coming down. Two roasts, one lot, one
  sign: this is the lot, and it is what "takes off at the end" looks like here.
  The loop contains it to under 2 degC; it does not remove it.
- **Slope at FCs 11.0 against the curve's 10.7**: the first roast on record to go
  through crack *faster* than asked (the ten before it average −0.70). It is
  also the first whose spec was above 9.5.

### Ramp revision (2026-11-15) — above 400 g the RoR peak moves later, 0.20 s per gram

**Playbook run on roasts 63-65.** One part changed: the ramp. `--ror-peak-at`
now defaults to `53 + 0.20 * (mass − 400)` seconds above 400 g, capped at 75
(`ror_peak_default`): 66 s at 463 g, 73 s at 500 g. 400 g and below are
untouched, and v7 regenerates byte-identical. v8-v10 were authored at 53 and
need `--ror-peak-at 53` to reproduce.

**The back-test.** Each roast's background re-authored with the dip input set so
the model's TP equals the bed's own, then `e = bed − curve` for a sweep of peak
times. `e` at 45/60/75/90 s, the 85-115 s entry slope, and rms over 40-110 s:

```
roast  mass  curve TP − bed TP   peak 53                          best in sweep
                as roasted
 56    400      −1.9             −2.1 −3.1 −1.8 −1.1  +0.7  2.01   62 s: rms 0.55
 62    400      +5.4             +0.3 −0.1 +1.2 +1.4  −2.1  0.95   53 s
 60    400      +6.4             +4.7 +5.4 +5.7 +4.7  −7.3  4.81   53 s (bed ahead)
 64    462      +8.5             −1.2 −1.2 +1.2 +3.1  +1.3  2.23   53 s
 65    463      +2.2             −4.7 −6.2 −3.6 −1.0  +4.3  3.97   66 s: −2.2 −2.5 −0.1 +1.9  +1.4  2.03
 63    500      +1.7             −5.3 −7.3 −4.9 −2.1  +7.2  4.75   70 s: −2.3 −2.5 −0.1 +1.9  +3.4  2.12
```

**Two effects are in the first minute, and the scorecard alone could not
separate them:**

1. **Preload.** A roast whose curve dipped less than its bed (60, 62, 64) keeps
   up with a 53 s ramp or runs ahead of it. The dip error re-seeds the loop's
   integrator at the floor, so a shallow curve buys a harder early drive. About
   +0.7 degC of `e60` per degC of dip mismatch.
2. **Mass.** At a small mismatch (56, 65, 63) the heavy beds are about 5 degC
   further behind at 60 s than 400 g is, and they want the peak 13-20 s later.

**So roast 64 is not evidence for this change, and one claim made on roast 65
was wrong**: 64's slow first minute *was* the dip handing the ramp a wrong
start. Its bed followed a TP-matched 53 s ramp to −1.2 degC. The revision rests
on roasts 63 and 65, and it makes 64's back-test worse (rms 2.23 → about 4.6),
for the reason in (1).

**What is measured and what is not.** Measured: two heavy roasts with a matched
dip, both best with a later peak. Not measured: that the dependence is linear in
mass, or that it is mass at all and not the fan step-down all three heavy roasts
made inside 30 s. Heat capacity alone predicts 3-4 s, not 13-20. It is an
empirical default for 400-500 g.

**New against old at 463 g** (v10's spec, peak 66 against 53):

```
   t      30     60     90    120    180    240    300 .. DROP
 dBT     0.0   −3.4   −2.6   −1.4   −0.2   +0.2   +0.1 .. 0.0
```

The change is confined to the first three minutes, but it reaches 120 s, so it
moves the entry to the drying window as well.

**Prediction, for the next roast above 450 g authored with this default and a
dip input that puts the curve's TP within 2.5 degC of the bed's:**

| | expect | would mean it is wrong |
|---|---|---|
| `e60` | −4 to 0 (was −6 to −8) | above +2: the ramp is now too slow, and preload mattered more than mass |
| entry slope 85-115 s | +1 to +4 degC/min (was +5 to +8) | still above +5: the peak time is not what the bed is missing |
| `e` at 180 s and after | unchanged from roasts 63-65 | moves by more than 0.5 |
| at 400 g | nothing changes | — |

**Still watching, unchanged:** the dip at 462 g of `C1055` (two roasts, needs a
nominal near −18 to −22), the late gain on `C1055`, the slope through crack.

### Roasts 66 and 67 (2026-11-18) — 376 g `C1069` ×2: the lookahead at 45 s against at TP, unscored

Both on `profile_376g_m18C_C1069_v11.alog` (roast 65's spec at 376 g, FCs 201.0
@ 6:20). 66 was meant to switch at TP; Artisan never marks a TP below 50 degC
(state-current.md, alarm table row 9), so its 45 s backstop switched it. That
made 66 the 45 s arm and 67, on the rebuilt ΔBT row, the TP arm.

```
                       66 (45 s)                67 (TP arm)
charge                 BT 132.3, inlet 140.5     BT 129.7, inlet 138.2
fan                    63@1 61@6 60@11 60@120    63@1 .. 63@56 62 61 60@59 59@338
TP                     49.4 @ 31 s               53.9 @ 25 s        (curve 53.1 @ 29)
lookahead switch       SV +24.8 @ 46.6 s         SV +15.8 @ 35.5 s  (TP + 10.5 s)
e 30/45/60/90/120      −3.6/−6.6/−6.3/−1.0/+0.1  +1.2/+0.9/+1.3/+0.9/−0.9
RoR (5 s) peak         62.7 @ 66 s               56.4 @ 62 s
RoR over curve, max    +16.4                     +9.0
worst e 60-120 s       +0.3 @ 114 s              +2.0 @ 71 s
e 180/240/300/360      −2.2/−0.7/+0.0/+0.9       −2.3/−0.9/−0.2/+0.9
FCs                    201.9 @ 377 s, slope 11.2 202.2 @ 382 s, slope 9.8
development            109 s, +12.9              110 s, +13.0
DROP                   214.8 @ 486 s             215.2 @ 492 s
weight loss            15.96 %                   14.89 %
```

**The pair does not score the switch: the two beds were already 4.8 degC apart at
30 s**, before either switch could reach BT (35.5 s at the earliest, plus about 6 s
of plant delay). 67 turned 4.5 degC higher and 6 s earlier, from a charge 2.6 degC
*colder*. So the charge state is not the cause, and neither were the beans:
both batches came straight from the freezer when needed (operator). **What
changed is the first minute's fan**: 67's was left at 63 until 56 s by
oversight, against 60 by 11 s on 66, about +15 % of flow (`mdot ∝ fan − 40`).

**That is an accidental fan experiment, and it is the larger lever.** Holding
63 through the dip lifted TP by 4.5 degC, brought it 6 s earlier, and turned an
`e60` of −6.3 into +1.3. The simulated lookahead difference at this mass is 0.6.
It also argues against roast 48's `kf = 0` (no fan term over 60-70) *inside
the dip*, where the beans are cold and the inlet is held. That card was fitted
45-750 s, with the dip excluded. One pair, one lot; the operator's standing
preference is minimum airflow.

**Against the prediction written before the pair:**

| | predicted A / B | got 67 / 66 | |
|---|---|---|---|
| RoR peak | 57 / 69 | 56 / 63 | right direction; B − A 6.3 against 12 |
| RoR over curve | +11 / +22 | +9 / +16 | right direction |
| worst `e`, 60-120 s | −0.1 / +1.7 | **+2.0 / +0.3** | **wrong**; but 67 was +1.2 ahead before its switch |
| `e60` | −4.4 / −5.0 | +1.3 / −6.3 | the dip difference, not the switch |
| `e` from 180 s | equal | within 0.1 | held |

- **The RoR hump follows the deficit.** 66 had to make up 7 degC and peaked 16 over
  the curve; 67 had none to make up and peaked 9 over. That is the reading from
  roast 65, and this pair cannot separate it from the switch.
- **67's overshoot is mostly inherited**: +1.2 at 30 s, +2.0 at 71 s. Its fan came
  down 63 → 60 over 56-59 s, and `e` then fell from +1.9 at 75 s to −0.9 at 120 s.
- **By 3 minutes the two are the same roast**: `e` within 0.1 from 180 s, FCs within
  5 s and 0.3 degC, DROP within 6 s and 0.4 degC. Whatever the first minute does,
  the loop has it gone before drying ends.
- **The row 9 rebuild worked**: it fired at 35.5 s with no early trigger, though
  10.5 s after the bed's TP (the logs predicted 6-9.5). The step was 15.8 against 24.8.
- **Weight loss differs by 1.07 %** at matched DROP and development, almost twice
  S1's 0.59 % scatter, and it is the hotter-finishing 67 that lost less. The
  operator thinks a batch may have been misweighed, so **66's and 67's weight
  losses are not usable as evidence** of roast level.
- **`T_FC` for `C1069` on this probe: 201.9 and 202.2**, against the Behmor-era 201.0.
- **The heat-transfer rate follows the airflow.** Effective `k = ΔBT / ∫(Inlet(t − 6) − BT) dt`
  (losses ignored, the same on both), per window:

  ```
  window      fan 66 / 67     k 66     k 67    67/66
  30-56 s     60 / 63        0.0067   0.0077   1.15
  70-110 s    60 / 60        0.0093   0.0094   1.01
  110-170 s   60 / 60        0.0075   0.0075   0.99
  170-330 s   60 / 60        0.0057   0.0057   1.02
  345-375 s   60 / 59        0.0055   0.0052   0.94
  ```

  Where the fans match, `k` agrees to 2 %. Where they differ, it moves with
  `fan − 40` (+15 % of flow gives +15 %, −5 % gives −6 %). That is `kf ≈ 0.05` in
  roast 48's `1 + kf (fan − 60)`, the value that card retracted (forcing 0.049 cost
  it 1.67× the residual) in favour of 0. One pair; the windows are short and the
  loss term is ignored. But it is the first measurement taken inside the dip, and
  it explains the TP: a faster bed warms sooner from cold. **Superseded by roasts
  68-69:** the 30-56 s window moves with the assumed delay, and the clean window
  says +4 to +7 %, `kf ≈ 0.02`.
- **The fan steps were disturbances, of the size on record.** After 67's 63 → 60
  at 56-59 s, `e` fell from +1.9 (75 s) to −0.9 (120 s) while the loop raised SV
  159 → 182. Over the same window 66's SV held near 180. Part of that fall is 67
  shedding its lead; the step itself matches roast 62's 1.4-1.7 degC for 64 → 60.
  Gone by 180 s. The 60 → 59 at 338 s took about 0.4 degC off the late gain
  (`e` 338 → 400 s: 67 +0.6 → +0.8, 66 +0.5 → +1.2).

### Roasts 68 and 69 (2026-11-19) — 340 g `C1051` ×2: fan 60 at 10 s against 63 to 2:00; the dip is unscored, the fan effect is a third of 67's

Both on `profile_340g_m18C_C1051_v12.alog`, with the same lookahead row.

```
                       68 (A: fan 60 @ 10 s)     69 (B: fan 63 to 2:00)
charge                 BT 132.9, inlet 140.0      BT 129.9, inlet 145.5
CHARGE button          pressed (Fan FULL @ −6.5 s, PID OFF)    NOT pressed: no PID OFF
SV 0-15 s              140 held (gate)            100 → 230 @ 6 s → 218 @ 15 s
TP                     55.8 @ 34 s (curve 55.8)   63.9 @ 22 s
lookahead switch       +22.8 @ 42.1 s (TP + 8)    +8.7 @ 32.0 s (TP + 10)
e 30/45/60/90/120      +0.4/−4.4/−4.3/−0.1/+0.1   +10.2/+13.3/+13.5/+7.1/+1.3
entry slope 85-115     +1.5 (scored)              −13.1
e 150/165/180/240/300  −1.7/−2.2/−2.2/−0.6/0.0    −1.7/−2.3/−2.2/−0.6/+0.1
FCs                    201.1 @ 377 s, slope 9.4   200.5 @ 374 s, slope 10.6
development, DROP      108 s +13.9, 215.0 @ 485   92.5 s +12.3, 212.8 @ 466 (dropped 15 s early)
weight                 340 → 284.0 g, 16.47 %     340 → 288.6 g, 15.12 %
```

**69 is not the fan arm it was meant to be.** The CHARGE button was not used, so
the loop stayed on through the dip, and the frozen-target kick (roast 52) drove
the inlet to 218 by 15 s against 68's held 140. The preheat had not settled
either (BT 116 at −60 s, inlet 145.5 at charge). Its TP (+8.1) and `e60` (+17.8)
are the kick's, far beyond the fan's prediction (+3 to +6, +4 to +8), and they
score nothing about the fan.

**The heat-transfer ratio still measures the fan**, because it is referred to
the measured inlet. The windows read differently:

```
69/68 rate   30-60 s   45-118 s   60-118 s   140-330 s (both 60)
theta 4 s     1.40      1.11       1.04       0.99
theta 6 s     1.28      1.09       1.06       0.99
theta 8 s     1.16      1.07       1.07       0.99
```

The 30-60 s window moves by 0.24 with the assumed delay, because of the
transients in it. That is the window roasts 66-67's 1.15 came from, so 1.15 was
not robust. **The window clear of the dip says +4 to +7 % for +15 % of flow**
(fan 63 against 60), i.e. `kf ≈ 0.015-0.025`, a third of the 0.05 claimed from
66-67. With the fans equal, the two agree to 1 %. Prediction scored: `k` ratio
1.10-1.20 expected; 1.04-1.07 in the clean window. **Wrong by its own test** (under
1.05 at one delay, barely above at the others). The fan matters, weakly.

- **From 150 s the two roasts are the same within 0.1 degC**, despite an 18 degC
  difference at 60 s, a loop kick, and a fan step at 2:00 that is invisible
  under it. This is the fourth roast to say that the first two minutes do not
  reach drying.
- **The −2.2 at 180 s is the curve, not the roast.** `e180` on 66, 67, 68, 69:
  −2.22, −2.32, −2.22, −2.22. That covers two lots, two masses, fan 60 and 63
  through the dip, a 7 degC early deficit and a 13 degC early lead. The loop
  delivers the same bed every time from 2:30, and the background asks for
  2.2 degC more than that bed does at 3:00. It is in the drying segment (the
  drying term, or the ramp shape over 120-240 s), and it is the residual this
  branch's latent-heat term was meant to remove.
- **`T_FC` for `C1051` on this probe: 201.1 and 200.5**, against the 200.5
  carried over from the Behmor through the measured probe offset.
- **The kick is still there whenever the gate is skipped.** It costs nothing
  after 2:30, but it ruins the first minute's evidence.

### Roasts 70 and 71 (2026-12-02) — 303 g `C1049` ×2 on one background: the first minute is unscored on both, the late roast repeats

Both on `profile_303g_m18C_C1049_v13.alog` (FCs 200.0 at 6:17, DROP +13.3 at
+100 s). Meant to be the first two roasts under the hands-free charge
(state-current.md § How to roast); **the CHARGE action fired on neither**: no
`T_inlet` 140 event (value 15.0) appears in either log. The `.aset` stored the
CHARGE action as type 3, which for the mark buttons is a Modbus Command, not
Multiple Event (20). Fixed 2026-12-13.

```
                       70                               71
preheat                inlet held 150 (SV flat)         from cold: BT 28 at −46 s, PID on, not soaked
charge                 BT 126.8, inlet 150 → 100 @ −3.5 s   BT 124.8, inlet 164 (PID on)
SV 0-15 s              100 held                         100 @ 2 s → 231 @ 5.5 s (roast 69's kick)
SV 15-75 s             100: PID on @ 16.5 s, but SV      PID on throughout; lookahead step +11.7 @ 32.5 s
                       leaves the floor only @ 75 s,
                       straight to 300 for ~20 s
TP                     47.6 @ 40 s (curve 59.0 @ 29)    66.7 @ 24 s
e 30/45/60/90/120      −8.8/−18.2/−23.6/−24.9/−0.7      +9.0/+10.1/+9.4/+5.7/+1.5
entry slope 85-115     +44.9 (unscored)                 −8.7 (unscored)
e 150/165/180/240/300  +6.9/+4.9/+2.3/−0.7/−0.4         −0.8/−1.7/−2.0/−1.1/−0.2
FCs                    201.5 @ 379 s, slope 10.4        201.3 @ 378 s, slope 10.2  (curve 10.1-10.2)
                       (7 s before the curve reaches that BT, as on 66-69)
development, DROP      55.0 s +6.4, 207.9 @ 434 s       50.5 s +6.6, 207.9 @ 429 s
weight                 303 → 264.8 g, 12.61 %           303 → 263.6 g, 13.00 %
```

- **Neither first minute scores anything.** 71 is roast 69 again: the loop was on
  through the drop, the target fell under BT, and the inlet setpoint went to
  231 within 6 s. 70 went the other way. Something set the inlet to 100 at
  −3.5 s, probably the old CHARGE button's PID OFF, since Fan FULL came 4.5 s
  earlier. Row 6's PID on then logged at 16.5 s but left SV at the floor until
  75 s. The log does not say why. It may have been a manual PID ON at 75 s.
  The bed sat at 48-50 for 25 s and was 25 degC behind at 90 s.
- **And the late roast did not care.** From 4:00 the two roasts agree within 0.5 degC.
  Both cracked 7 s ahead of the curve at its own slope, and both gained
  +6.4-6.6 in the 50-55 s after it. This is the fifth and sixth roast to say
  the first two minutes do not reach the back half. 70 recovered with a
  saturated 300-degC inlet, overshot to +6.9 at 150 s, and was back on the
  curve by 3:30.
- **The −2.2 at 3:00 neither confirms nor refutes.** 71's `e180` is −2.02 and
  its trough sits there (−2.02 at 180 s, against −2.2 to −2.3 on 66-69), but
  its entry slope is −8.7, outside the ±2 gate. 70's +2.28 is an overshoot
  that is still settling.
- **`T_FC` for `C1049` on this probe: 201.5 and 201.3**, against the 200.0 the
  background was labelled with and ~202 from the Behmor less the probe offset.
- **Development: +6.4 to +6.6 in 50-55 s from RoR 10.2-10.4 at the crack.** The
  curve asked for about +7.5 over that span. Mean `e` in development is
  +0.7/+0.8 because the bed entered it already ahead. This is the reference
  roasts 72-73's development targets are planned against.
- **Weight loss 12.61 against 13.00 %**, with 71 dropped 5 s sooner at the same
  temperature. That is within what two batches of one lot do, so it is not a
  development effect.

### Roasts 72 and 73 (2026-12-13) — 300 g `C1078` ×2 at +10: the crack repeats at 195.1-195.5, the beds agree within 0.4 degC, and the 3:00 deficit is the loop's

72 on `profile_300g_p10C_C1078_v14.alog`, 73 on `..._v16.alog`. The two files
are identical (within 0.02 degC) up to 5:55; v16 has the gentler development
(DROP 203.2 at 6:45, RoR 10.9 → 6.2). Both are closed loop: the PID ran from
15.5 s to DROP, and neither background carries inlet events.

```
                       72 (v14)                         73 (v16)
preheat                inlet 139.5 / BT 130.5           inlet 135.5 / BT 129.2, fan 64 only 1:37,
                                                        BT still rising +1.6/min at charge
charge SV 3-15.5 s     151.3 held                       153.7 held
TP                     73.6 @ 28 s                      73.2 @ 28 s   (model 74.5 @ 27)
e 45/60/100/180        −3.1/−1.4/+1.6/−1.9              −3.4/−2.2/+1.5/−1.6
entry slope 85-115     −0.8                             −0.2
RoR 120/150/180/200    24.4/23.6/23.2/22.4 (curve 28→21) 24.4/24.0/22.8/22.0
DRY END                183.5 s                          182.5 s
FCs                    195.5 @ 355.5 s, slope 9.2       195.1 @ 352.5 s, slope 9.2 (curve 10.9)
development            37 s, +5.5, dumped @ 392 s       47 s, +7.2, DROP 202.3 @ 399.5 s
                       201.1, mark 11 s late            (plan: 50 s, +7.0, 203.2)
weight                 300 → 264.8 g, 11.73 %           weight-out not entered
```

- **The two beds are one roast.** From 90 s to 385 s BT differs by at most 0.4
  degC. The preheats, the held charge SV (151 against 154) and the development
  file all differed, and none of it shows.
- **`T_FC` for `C1078`: 195.1 and 195.5, at 5:53-5:55.** The 200 at 6:17 guessed
  for v16 is out. The early archive has one more Gesha: `C1077` (Colombia El
  Paraiso Geisha, 250 g, charged at room temperature, inlet schedule) cracked at
  **196.8 and 196.1** (roasts 21-22). So a +10 charge is not needed to explain
  a crack in the 195s. It is suggestive only: different origin and a different
  era.
- **Development: the machine followed the gentle file.** RoR held 8.4-9.2 for
  30 s after the crack, against a curve going 10.8 → 7.8. `e` stayed between
  −0.6 and −1.0 until the dump. v14's crash would have needed 6.6 by 395 s.
  73 was dumped 47 s after the crack, 3 s short of the plan, at 202.3.
- **The 3:00 deficit repeats: −1.6 with a clean entry slope** (−0.2). That
  makes six roasts at −1.6 to −2.3 (66-69, 72, 73).
- **The CHARGE action again let one PID sample through.** It fired at 1.0-1.5 s
  (Air 64 twice, `INLET 140` at 1.5). The PID then wrote 154 at 2.5 s, which
  held until 15.5 s. The pattern is the same as 72's, to the half-second. The
  dip still landed on the model on both, so the 11-14 degC of held inlet costs
  under 1.3 degC of TP.
- **Alarm row 11 works.** `IN-SV` was at most 1.5 from DRY END to DROP−5 s.
  The spike began at 399.0 s, and the DROP mark landed at 399.5. SV went to 0
  at 400.5-401.0, while HT was already at 3 % at 400.0 and 0 by 400.5.
  Heat-off took one second from the spike.

**Where the flat drying RoR comes from.** Use the same shape of ratio on every
roast: `k = RoR / (Inlet(t − 13.5 s) − BT)`, read at BT levels. It is the heat
uptake per degC of drive. On 72 and 73 it falls smoothly, 8.9 → 7.1 → 5.8 (×10⁻³
/s) at BT 100 / 150 / 180. That is inside the spread of the 250 g
inlet-schedule roasts 20-33, which run 8.7-10.3 → 6.2-8.0 → 5.4-7.0. There is no
extra drying dip on 72/73. Under those smooth inlet ramps the same `k` gives a
**steadily falling RoR** (about 36 → 21 over BT 120-180). On 72/73 RoR is
**flat at about 23** over BT 125-155 because of what the loop did to the inlet:
it eased the inlet 180 → 172 over 60-110 s while BT ran +1.6 ahead (the tail of
the lookahead swing), then climbed it 175 → 208 by 3:00. **So the plateau
comes from the loop, not from a drying behaviour the curve ignores.** This is a
reading off one ratio with an assumed lag, not a fit. A smooth input cannot
identify gain and lag separately (state-history-residual.md § Roast 20
revisited).

**But the −2 at 3:00 is not the swing; it is the integrator's ramp lag
(`tools/analysis/roast74_lookahead.py`).** Fit a plant on 73 (`a` 0.0138/s, θ
5.5 s) and close the loop on it with the ported PID. It reproduces 73 from
100 s on (+1.1 / −0.8 / −1.5 / −0.5 against the measured +1.8 / −0.5 / −1.4 /
−0.5 at 100 / 140 / 180 / 240 s), though not the dip: −6.2 against −3.0 at
45 s. Change only how lookahead 6 arrives (from PID-on, at 90 s, staged
2-4-6, staged 1 per 5 s) and `e180` stays between −1.46 and −1.49 every time.
The arithmetic agrees: over 110-180 s the inlet has to climb about 28 degC/min.
At Kp 2.4 / Ki 0.056 an integral ramp that fast needs about 4 degC of error on
the lookahead target. Lookahead 6 supplies about 2.2 of it, which leaves about
−2 on BT. Where the inlet climbs slowly (240-300 s), `e` is about 0. Raising
lookahead over that window closes it in the model: 9 s from 90 s back to 6 at
240 s gives `e180` −0.3 and rms 0.98 over 60-300 s (as run: 1.11). 12 s
overshoots (+2.7 at 140 s).

### Roast 74 (2026-12-13) — 300 g `C1078` at +10, v16 plus lookahead 9 over 120-240 s: false CHARGE, unscored, and the counterfactual separates

Switching the PID on 2.5 s before the dump, from a preheat of inlet 150 / BT
136.5, floored the inlet at 100. autoCHARGE then marked the cooling probe about
9 s before the beans. The CHARGE action held SV at 106 (the stray PID sample
again), and the beans got fan 64 for under a second.

```
                       74                                (73 for reference)
TP                     67.7 @ 34 s (CHARGE clock)        73.2 @ 29.5 s
e 60/90/120            −1.4/+8.6/+4.3                    −2.2/+1.4/+0.5
entry slope 85-115     −5.8 (unscored)                   −0.2
e 160/180/200/240      +0.07/−0.20/−0.01/+0.19           −1.43/−1.60/−1.01/−0.71
SV steps (rows 12/13)  +8.5 @ 120 s, −3.9 @ 240 s        (predicted +9 / −3)
FCs                    194.5 @ 349.5 s, slope 9.6        195.1 @ 352.5 s
development, DROP      67 s +10.5, 205.0 @ 416.5 s        47 s +7.2, 202.3
weight                 300 → 260.0 g, 13.33 %            not entered
```

- **Counterfactual on 74's own bed** (`tools/analysis/roast74_lookahead.py 74`;
  plant fitted 60-330 s, open-loop rms 0.28; loop restarted from 74's state at
  100 s): `e180` +0.53 with the rows and **−1.33 without them**. The measured
  value is +0.05. The lookahead-9 change accounts for about 1.9 degC at 3:00,
  which is the whole of 72/73's deficit. It is one model on an unclean roast.
- **`T_FC` for `C1078`: 194.5**, the third crack at 194.5-195.5, now from three
  different first minutes.
