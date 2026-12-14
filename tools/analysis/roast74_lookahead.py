#!/usr/bin/env python3
"""Roast 74 planning: which lookahead schedule removes the swing roasts 72-73 share.

Roasts 72 and 73 (300 g `C1078`, v14/v16, identical to 5:55) repeat each other
within 0.4 degC from 90 s.  Both carry the same swing: the row 9 `pidLookahead(6)`
switch at ~38.5 s is a ~3.6 degC target step, P turns it into a ~19 degC
inlet-SV step, and `e` runs -3.4 -> +1.5 -> -1.6 degC over 45 -> 100 -> 180 s.

This script

1. replays the PID on roast 73's own BT and checks that the port reproduces
   the SV it commanded (the controller alone, no plant);
2. fits `dBT/dt = a*(Inlet(t-theta) - BT) + slow(t)` on roast 73 and checks it
   against roast 72 (whose inlet differs in the dip);
3. closes the loop on that plant and runs the lookahead schedules that could
   replace the switch, scored at the same points the scorecard uses.

The plant's `slow(t)` is fitted *with* the swing in the data, so it is the
roast's load term only if the plant structure is right.  Treat the ranking of
the schedules as the result, not their absolute `e`.

Result (2026-12-13): the fit tracks 73 from 100 s on, but not the dip (-6.2
against -3.0 at 45 s). Every way of bringing in lookahead 6 leaves `e180` at
-1.5. Lookahead 9 over 90-240 s brings it to -0.3. The 3:00 deficit is the
integrator lagging the inlet's steepest climb, not the switch.

    .venv/bin/python tools/analysis/roast74_lookahead.py        # the planning run
    .venv/bin/python tools/analysis/roast74_lookahead.py 74     # roast 74, scored

Roast 74 (2026-12-13) ran rows 12/13 but got a false CHARGE ~9 s before the
beans. Its first two minutes are unlike 72/73 (BT +8.6 above the curve at
90 s), so it is scored against a counterfactual instead. Fit the plant on 74
itself (60-330 s), start the loop from 74's measured state at 100 s, and run
it with and without the LA 9 rows. With them it gives e180 +0.53 (measured
+0.05); without them, -1.33, which is 72/73's deficit.

Roast 75 (option B1, planned 2026-12-13): lookahead 6 from PID-on at 15.5 s,
no step, LA 9 rows kept. On 73's BT the controller opens at SV ~104-118 over
16-20 s (off the 100 floor) and climbs to 165 by 40 s, largest step 4.6 degC.
Closed loop on 73's plant, the change added to 73's measured e: e30 -2.7,
e45 -1.9, e60 -0.3, e100 +1.9, e180 -0.1.

    .venv/bin/python tools/analysis/roast74_lookahead.py 75     # roast 75 plan
"""

from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from roastdata import load_profile                       # noqa: E402
from artisan_pid import Background                       # noqa: E402
from sim import LoopConfig, replay_pid, simulate, delayed_inlet_plant  # noqa: E402
from plantfit import fit_integral, _cheb_basis           # noqa: E402

ALOG = os.path.expanduser("~/Documents/artisan/airRoaster_%d.alog")
KP, KI = 2.4, 0.056          # airRoaster_cascadePID_preheat.aset
RATE = 2.0                   # 0.5 s sampling
PID_ON = 15.5                # row 6
T_END = 330.0                # before the crack's exotherm


def channel(p, name):
    return p.extras[name]


def switch_time(p):
    """The lookahead switch: the SV's largest single-sample rise in 30-60 s."""
    ts, sv = channel(p, "SV")
    m = (ts > 30) & (ts < 60)
    d = np.diff(sv[m])
    return float(ts[m][1:][np.argmax(d)]) - 0.5


def cfg_for(schedule):
    return LoopConfig(Kp=KP, Ki=KI, svLookahead=0.0, sampling_rate=RATE,
                      positiveTargetMin=100, positiveTargetMax=300,
                      lookahead_schedule=schedule)


def replay_check(p, bg):
    """Controller only: measured BT in, commanded SV out, from PID on."""
    tsw = switch_time(p)
    ts, svm = channel(p, "SV")
    t = np.arange(PID_ON, T_END, 1.0 / RATE)
    sv0 = float(np.interp(PID_ON + 0.5, ts, svm))
    best = None
    # Iterm at PID-on is not logged; pick the one that reproduces the first SVs.
    for i0 in np.arange(0.0, 40.0, 0.5):
        out = replay_pid(bg, t, p.bt_at(t), cfg_for([(0.0, 0.0), (tsw, 6.0)]),
                         iterm0=i0, sv0=sv0)
        m = (t < 35) & np.isfinite(out["sv"])
        r = float(np.sqrt(np.mean((out["sv"][m] - np.interp(t[m], ts, svm)) ** 2)))
        if best is None or r < best[0]:
            best = (r, i0, out)
    r, i0, out = best
    meas = np.interp(t, ts, svm)
    print(f"== 1. PID replay on roast {p.raw['roastbatchnr']} (switch at {tsw:.1f} s,"
          f" Iterm0 {i0:.1f}) ==")
    for lo, hi in ((15, 38), (38, 60), (60, 120), (120, 240), (240, T_END)):
        m = (t >= lo) & (t < hi) & np.isfinite(out["sv"])
        e = out["sv"][m] - meas[m]
        print(f"   {lo:4.0f}-{hi:4.0f} s  SV mean {np.mean(e):+6.2f}"
              f"  rms {np.sqrt(np.mean(e ** 2)):5.2f}")
    return i0


def fit_plant(p, lo=20.0, hi=T_END, order=4):
    ti, inl = channel(p, "Inlet")
    t = np.arange(lo, hi, 0.5)
    f = fit_integral(t, p.bt_at(t), ti, inl, order=order,
                     thetas=np.arange(4, 31, 0.5))
    # slow(t) as the derivative of the fitted polynomial part
    P = _cheb_basis(t, order + 1)
    poly = P @ f.coeffs
    dpoly = np.gradient(poly, t)
    slow = lambda x: float(np.interp(x, t, dpoly))       # noqa: E731
    return f, slow


def plant_check(fit, slow, p):
    ti, inl = channel(p, "Inlet")
    t0 = 20.0
    n = int((T_END - t0) / 0.25)
    bt = np.empty(n + 1)
    bt[0] = p.bt_at(t0)
    ts = t0 + 0.25 * np.arange(n + 1)
    for k in range(n):
        u = np.interp(ts[k] - fit.theta, ti, inl)
        bt[k + 1] = bt[k] + 0.25 * (fit.a * (u - bt[k]) + slow(ts[k]))
    e = bt - p.bt_at(ts)
    return float(np.sqrt(np.mean(e ** 2))), float(np.max(np.abs(e)))


def run(bg, fit, slow, p, schedule, i0):
    ts, svm = channel(p, "SV")
    ti, inl = channel(p, "Inlet")
    plant = delayed_inlet_plant(fit.a, fit.theta, slow, 0.25)
    # prime the plant's delay line with the measured inlet before PID-on
    pre = np.arange(PID_ON - fit.theta, PID_ON, 0.25)
    for x in pre:
        plant(x, 0.0, float(np.interp(x, ti, inl)))
    out = simulate(bg, cfg_for(schedule), plant, PID_ON, T_END,
                   bt0=float(p.bt_at(PID_ON)), iterm0=i0,
                   inlet0=float(np.interp(PID_ON, ti, inl)),
                   sv0=float(np.interp(PID_ON + 0.5, ts, svm)))
    t = out["t"]
    e = out["bt"] - bg.smoothed_bt_at_array(t) if hasattr(bg, "smoothed_bt_at_array") \
        else out["bt"] - np.array([bg.smoothed_bt_at(x) for x in t])
    return t, e, out


def main():
    p73 = load_profile(ALOG % 73)
    p72 = load_profile(ALOG % 72)
    b = load_profile(p73.raw["backgroundpath"])
    bg = Background(b.t, b.bt, b.marks["DROP"], curvefilter=3)

    i0 = replay_check(p73, bg)

    fit, slow = fit_plant(p73)
    print(f"\n== 2. plant fit on 73, 20-{T_END:.0f} s: a {fit.a:.5f}/s  theta {fit.theta:.1f} s"
          f"  resid {fit.resid_rms:.3f} degC ==")
    for p in (p73, p72):
        r, mx = plant_check(fit, slow, p)
        print(f"   open-loop replay of roast {p.raw['roastbatchnr']} through its own inlet:"
              f" rms {r:.2f}  max {mx:.2f} degC")

    tsw = switch_time(p73)
    cases = [
        ("as run: 0 -> 6 at the dBT trigger", [(0.0, 0.0), (tsw, 6.0)]),
        ("0 throughout", [(0.0, 0.0)]),
        ("6 from PID on (15.5 s)", [(0.0, 6.0)]),
        ("0 -> 6 at 90 s (the 2026-09 design)", [(0.0, 0.0), (90.0, 6.0)]),
        ("0 -> 3 at trigger -> 6 at 90 s", [(0.0, 0.0), (tsw, 3.0), (90.0, 6.0)]),
        ("0 -> 2 -> 4 -> 6, 10 s apart from trigger",
         [(0.0, 0.0), (tsw, 2.0), (tsw + 10, 4.0), (tsw + 20, 6.0)]),
        ("0 -> 1 ... 6, 1 per 5 s from trigger",
         [(0.0, 0.0)] + [(tsw + 5 * k, float(k + 1)) for k in range(6)]),
        ("0 -> 3 at trigger only", [(0.0, 0.0), (tsw, 3.0)]),
    ]
    pts = (45, 60, 100, 140, 180, 240, 300)
    print(f"\n== 3. closed loop on the roast-73 plant, e = BT - v16 (degC) ==")
    print(f"   {'schedule':44s}" + "".join(f"{x:>7d}" for x in pts)
          + "   max SV step   min e   max e   rms 60-300")
    meas_t = np.array(pts, float)
    meas = p73.bt_at(meas_t) - np.array([bg.smoothed_bt_at(x) for x in meas_t])
    print(f"   {'roast 73 measured':44s}" + "".join(f"{v:+7.2f}" for v in meas))
    for name, sch in cases:
        t, e, out = run(bg, fit, slow, p73, sch, i0)
        sv = out["sv"]
        step = float(np.nanmax(np.diff(sv[t > 20])))
        m = (t >= 60) & (t <= 300)
        vals = [float(np.interp(x, t, e)) for x in pts]
        print(f"   {name:44s}" + "".join(f"{v:+7.2f}" for v in vals)
              + f"   {step:9.1f}   {e[t > 40].min():+6.2f}  {e[t > 40].max():+6.2f}"
              f"   {np.sqrt(np.mean(e[m] ** 2)):6.2f}")


def counterfactual_74(T0=100.0):
    """Roast 74 from its own state at ``T0``: LA 9 rows as run, and without them."""
    p = load_profile(ALOG % 74)
    b = load_profile(p.raw["backgroundpath"])
    bg = Background(b.t, b.bt, b.marks["DROP"], curvefilter=3)
    fit, slow = fit_plant(p, lo=60.0)
    ts, svm = channel(p, "SV")
    ti, inl = channel(p, "Inlet")
    t0 = 60.0
    n = int((T_END - t0) / 0.25)
    tt = t0 + 0.25 * np.arange(n + 1)
    x = np.empty(n + 1)
    x[0] = p.bt_at(t0)
    for k in range(n):
        x[k + 1] = x[k] + 0.25 * (fit.a * (np.interp(tt[k] - fit.theta, ti, inl) - x[k])
                                  + slow(tt[k]))
    d = x - p.bt_at(tt)
    print(f"plant on 74, 60-{T_END:.0f} s: a {fit.a:.5f}/s  theta {fit.theta:.1f} s;"
          f" open-loop rms {np.sqrt(np.mean(d ** 2)):.2f}  max {np.abs(d).max():.2f} degC")

    def go(schedule, i0):
        plant = delayed_inlet_plant(fit.a, fit.theta, slow, 0.25)
        for xx in np.arange(T0 - fit.theta, T0, 0.25):
            plant(xx, 0.0, float(np.interp(xx, ti, inl)))
        return simulate(bg, cfg_for(schedule), plant, T0, T_END,
                        bt0=float(p.bt_at(T0)), iterm0=i0,
                        inlet0=float(np.interp(T0, ti, inl)),
                        sv0=float(np.interp(T0 + 0.5, ts, svm)))

    with_la = [(0.0, 6.0), (120.0, 9.0), (240.0, 6.0)]
    best = None
    for i0 in np.arange(-40.0, 150.0, 0.5):
        o = go(with_la, i0)
        m = (o["t"] >= T0) & (o["t"] < 119)
        r = float(np.sqrt(np.nanmean((o["sv"][m] - np.interp(o["t"][m], ts, svm)) ** 2)))
        if best is None or r < best[0]:
            best = (r, i0)
    pts = (120, 140, 160, 180, 200, 240, 280, 320)
    print(f"Iterm at {T0:.0f} s: {best[1]:.1f} (SV rms {best[0]:.1f} over {T0:.0f}-119 s)")
    for name, sch in (("LA 9 over 120-240 s (as run)", with_la),
                      ("counterfactual: LA 6 throughout", [(0.0, 6.0)])):
        o = go(sch, best[1])
        e = o["bt"] - np.array([bg.smoothed_bt_at(v) for v in o["t"]])
        print(f"   {name:34s}" + " ".join(f"{v}:{np.interp(v, o['t'], e):+.2f}" for v in pts))
    print(f"   {'measured 74':34s}"
          + " ".join(f"{v}:{p.bt_at(v) - bg.smoothed_bt_at(v):+.2f}" for v in pts))


def plan_75():
    """B1: lookahead 6 from PID-on instead of the row 9 step, LA 9 rows kept."""
    p = load_profile(ALOG % 73)
    b = load_profile(p.raw["backgroundpath"])
    bg = Background(b.t, b.bt, b.marks["DROP"], curvefilter=3)
    tsw = switch_time(p)
    i0 = 16.0
    cases = {"73 as run": [(0, 0.0), (tsw, 6.0)],
             "74 config": [(0, 0.0), (tsw, 6.0), (120, 9.0), (240, 6.0)],
             "75 = B1 + LA 9": [(0, 0.0), (PID_ON, 6.0), (120, 9.0), (240, 6.0)]}

    ts, svm = channel(p, "SV")
    t = np.arange(PID_ON, 90, 0.5)
    sv0 = float(np.interp(PID_ON + 0.5, ts, svm))
    pts = (16, 18, 20, 24, 28, 32, 36, 38, 40, 44, 50, 60, 75, 89.5)
    print("1. controller replay on 73's BT: commanded SV (degC)")
    print(f"   {'t':16s}" + "".join(f"{x:>7.1f}" for x in pts))
    print(f"   {'73 measured':16s}" + "".join(f"{np.interp(x, ts, svm):7.1f}" for x in pts))
    for name, sch in cases.items():
        o = replay_pid(bg, t, p.bt_at(t), cfg_for(sch), iterm0=i0, sv0=sv0)
        print(f"   {name[:16]:16s}" + "".join(f"{np.interp(x, t, o['sv']):7.1f}" for x in pts)
              + f"   min {np.nanmin(o['sv']):.1f}")

    fit, slow = fit_plant(p)
    t0, e0, _ = run(bg, fit, slow, p, cases["73 as run"], i0)
    tt = np.arange(20, 321, 1.0)
    meas = p.bt_at(tt) - np.array([bg.smoothed_bt_at(x) for x in tt])
    pts = (30, 45, 60, 75, 90, 100, 120, 140, 160, 180, 200, 240, 280)
    print("\n2. closed loop on 73's plant, the change added to 73's measured e (degC)")
    print(f"   {'t':16s}" + "".join(f"{x:>7d}" for x in pts) + "   rms60-320  max SV step")
    print(f"   {'73 measured':16s}" + "".join(f"{np.interp(x, tt, meas):+7.2f}" for x in pts)
          + f"   {np.sqrt(np.mean(meas[tt >= 60] ** 2)):.2f}")
    for name, sch in list(cases.items())[1:]:
        t1, e1, o1 = run(bg, fit, slow, p, sch, i0)
        pred = meas + np.interp(tt, t1, e1 - e0)
        step = float(np.nanmax(np.diff(o1["sv"][t1 > 20])))
        print(f"   {name[:16]:16s}" + "".join(f"{np.interp(x, tt, pred):+7.2f}" for x in pts)
              + f"   {np.sqrt(np.mean(pred[tt >= 60] ** 2)):.2f}       {step:.1f}")


if __name__ == "__main__":
    if sys.argv[1:] == ["74"]:
        counterfactual_74()
    elif sys.argv[1:] == ["75"]:
        plan_75()
    else:
        main()
