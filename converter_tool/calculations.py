"""Analytical first-pass sizing equations for common DC-DC converter topologies.

All calculations are steady-state approximations. Real designs require topology-
specific switching, magnetics, parasitic, control-loop, thermal and safety analysis.
"""
import math
import pandas as pd

TOPOLOGIES = [
    "Buck", "Synchronous Buck", "Boost", "Synchronous Boost",
    "Inverting Buck-Boost", "SEPIC", "Ćuk", "Zeta",
    "Interleaved Boost", "Flyback", "Forward", "Push-Pull",
    "Half-Bridge", "Full-Bridge", "Phase-Shifted Full-Bridge", "LLC Resonant"
]

def _positive(p, key):
    x = float(p[key])
    if x <= 0:
        raise ValueError(f"{key} must be greater than zero.")
    return x

def _fmt(x, unit=""):
    if x is None or not math.isfinite(float(x)):
        return "N/A"
    ax = abs(float(x))
    if ax >= 1000:
        return f"{x:,.2f} {unit}".strip()
    if ax >= 1:
        return f"{x:.3f} {unit}".strip()
    return f"{x:.4g} {unit}".strip()

def _waveform(iavg, ripple, fs):
    period = 1 / fs
    points = 100
    times, currents = [], []
    for k in range(points + 1):
        frac = k / points
        tri = (2 * frac if frac <= 0.5 else 2 * (1-frac)) - 1
        times.append(frac * period * 1e6)
        currents.append(iavg + tri * ripple / 2)
    return {"time_us": times, "inductor_current_a": currents}

def _headline(name, value):
    return {"name": name, "value": value}

def _component(name, calculated, suggested, notes):
    return {"Component": name, "Calculated / estimated": calculated,
            "Preliminary selection guidance": suggested, "Notes": notes}

def _base_validate(p):
    vin_min = _positive(p, "vin_min")
    vin = _positive(p, "vin_nom")
    vin_max = _positive(p, "vin_max")
    vo = _positive(p, "vout")
    po = _positive(p, "pout")
    fs = _positive(p, "fs")
    eta = float(p["efficiency"])
    if not (0 < eta <= 1):
        raise ValueError("Efficiency must be between 0 and 1.")
    if not (vin_min <= vin <= vin_max):
        raise ValueError("Input range must satisfy minimum ≤ nominal ≤ maximum.")
    if not (0 < float(p["ripple_pct"]) < 1):
        raise ValueError("Ripple percentage must be greater than 0 and less than 100.")
    return vin_min, vin, vin_max, vo, po, fs, eta

def _nonisolated(p, topology, vin):
    vo, po, fs, eta = p["vout"], p["pout"], p["fs"], p["efficiency"]
    rr, vr = p["ripple_pct"], p["vout_ripple_pct"]
    iout = po / vo
    iin = po / (vin * eta)
    warnings, notes = [], []
    components = []
    d = None
    l = None
    il_avg = iin
    delta_i = iin * rr
    c_out = None
    switch_v = None
    switch_i = None
    diode_v = None
    diode_i = None
    gain = None

    if topology in ("Buck", "Synchronous Buck"):
        if vo >= vin:
            warnings.append("Buck operation requires output voltage below input voltage; the requested nominal point is outside the normal buck range.")
        d = vo / vin
        il_avg = iout
        delta_i = max(il_avg * rr, 1e-9)
        l = max((vin - vo) * d / (fs * delta_i), 0)
        c_out = delta_i / (8 * fs * max(vo * vr, 1e-9))
        switch_v, switch_i = vin, il_avg + delta_i/2
        diode_v, diode_i = vin, iout
        gain = d
        notes.append("Buck inductor ripple is specified as a percentage of average output/inductor current.")
    elif topology in ("Boost", "Synchronous Boost", "Interleaved Boost"):
        if vo <= vin:
            warnings.append("Boost operation requires output voltage above input voltage; requested nominal point is outside the normal boost range.")
        d = 1 - vin / vo
        nph = int(p.get("phases", 2)) if topology == "Interleaved Boost" else 1
        phase_i = iin / nph
        delta_i = phase_i * rr
        l = vin * d / (fs * max(delta_i, 1e-9))
        c_out = iout * d / (fs * max(vo * vr, 1e-9))
        il_avg = phase_i
        switch_v, switch_i = vo, phase_i + delta_i/2
        diode_v, diode_i = vo, iout
        gain = 1/(1-d) if d < 1 else float("inf")
        if nph > 1:
            notes.append(f"Per-phase inductance estimate for {nph}-phase interleaving. Ripple cancellation depends on duty ratio and phase timing.")
            components.append(_component("Number of phases", str(nph), str(nph), "Current sharing and thermal balancing must be verified."))
    elif topology == "Inverting Buck-Boost":
        d = vo / (vin + vo)
        il_avg = iin / max(d, 1e-9)
        delta_i = il_avg * rr
        l = vin * d / (fs * max(delta_i, 1e-9))
        c_out = iout * d / (fs * max(vo * vr, 1e-9))
        switch_v, switch_i = vin + vo, il_avg + delta_i/2
        diode_v, diode_i = vin + vo, iout
        gain = -d/(1-d)
        notes.append("Output polarity is inverted relative to input ground.")
    elif topology in ("SEPIC", "Ćuk", "Zeta"):
        d = vo / (vin + vo)
        gain = d / (1-d)
        if topology == "SEPIC":
            l1_avg = iin
            l2_avg = iout
            delta1 = l1_avg * rr
            delta2 = l2_avg * rr
            l1 = vin*d/(fs*max(delta1, 1e-9))
            l2 = vin*d/(fs*max(delta2, 1e-9))
            l = l1
            c_out = delta2/(8*fs*max(vo*vr, 1e-9))
            switch_v, switch_i = vin+vo, l1_avg+l2_avg+(delta1+delta2)/2
            diode_v, diode_i = vin+vo, iout
            components.append(_component("L2", _fmt(l2, "H"), "Rate for output current plus ripple and saturation margin.", "SEPIC has two energy-transfer inductors."))
            components.append(_component("Series coupling capacitor", "Approx. Iin × D / (fs × ΔV)", "Low-ESR capacitor with adequate RMS ripple-current rating.", "Detailed RMS current depends on operating point and implementation."))
        elif topology == "Ćuk":
            l1_avg, l2_avg = iin, iout
            delta1, delta2 = l1_avg*rr, l2_avg*rr
            l1 = vin*d/(fs*max(delta1, 1e-9))
            l2 = (vin*d)/(fs*max(delta2, 1e-9))
            l = l1
            c_out = delta2/(8*fs*max(vo*vr, 1e-9))
            switch_v, switch_i = vin+vo, l1_avg+l2_avg+(delta1+delta2)/2
            diode_v, diode_i = vin+vo, iout
            components.append(_component("L2", _fmt(l2, "H"), "Rate for output current plus ripple and saturation margin.", "Second inductor carries output-side current."))
            components.append(_component("Energy-transfer capacitor", "First-pass charge balance required", "Calculate RMS current, peak voltage and ESR from the detailed Ćuk model.", "Not fully sized by this simplified model."))
            notes.append("Ćuk output is normally inverted; verify polarity and the exact circuit convention.")
        else:  # Zeta
            l1_avg, l2_avg = iin, iout
            delta1, delta2 = l1_avg*rr, l2_avg*rr
            l1 = vin*d/(fs*max(delta1, 1e-9))
            l2 = vo*(1-d)/(fs*max(delta2, 1e-9))
            l = l1
            c_out = delta2/(8*fs*max(vo*vr, 1e-9))
            switch_v, switch_i = vin+vo, l1_avg+l2_avg+(delta1+delta2)/2
            diode_v, diode_i = vin+vo, iout
            components.append(_component("L2", _fmt(l2, "H"), "Rate for output current plus ripple and saturation margin.", "Second inductor is on the output side."))
            components.append(_component("Series transfer capacitor", "Detailed topology-specific RMS sizing required", "Check RMS current, peak voltage, ESR and ripple heating.", "Not fully sized by this simplified model."))
        notes.append("SEPIC, Ćuk and Zeta estimates use ideal CCM charge-balance approximations; verify the exact schematic and current paths.")
    else:
        raise ValueError("Unsupported non-isolated topology.")

    if d is not None and (d <= 0 or d >= 1):
        warnings.append("Calculated duty ratio is outside 0–1. Check topology, voltage ratio and practical duty limits.")
    if l is not None and l > 0:
        components.append(_component("Main inductor", _fmt(l, "H"),
            f"Choose ≥ calculated value; Isat above {_fmt(il_avg+delta_i/2, 'A')} and RMS rating above {_fmt(il_avg, 'A')}.",
            "Check core loss, copper loss, winding temperature, DC bias and tolerance."))
    if c_out is not None and c_out > 0:
        components.append(_component("Output capacitor bank", _fmt(c_out, "F"),
            f"Choose ≥ calculated capacitance; voltage rating above {_fmt(vo, 'V')} with derating.",
            "ESR/ESL and RMS ripple-current rating can dominate the selection."))
    components += [
        _component("Main switch (MOSFET)", f"Approx. VDS stress {_fmt(switch_v, 'V')}; peak current {_fmt(switch_i, 'A')}",
                   "Select with voltage/current derating, SOA, RDS(on), Qg and switching-loss checks.",
                   "Add margin for leakage inductance, ringing, wiring inductance and transients."),
        _component("Rectifier diode", f"Approx. reverse voltage {_fmt(diode_v, 'V')}; average current {_fmt(diode_i, 'A')}",
                   "Check VRRM, IF(AV), IFSM, reverse recovery and thermal impedance.",
                   "Synchronous versions replace the main rectifier with controlled MOSFETs.")
    ]
    return {
        "duty": d, "gain": gain, "iin": iin, "iout": iout, "il_avg": il_avg,
        "delta_i": delta_i, "inductance": l, "capacitance": c_out,
        "switch_v": switch_v, "switch_i": switch_i, "diode_v": diode_v,
        "diode_i": diode_i, "components": components, "warnings": warnings,
        "notes": notes, "waveform": _waveform(il_avg, delta_i, fs)
    }

def _isolated(p, topology, vin):
    vo, po, fs, eta = p["vout"], p["pout"], p["fs"], p["efficiency"]
    n = p["turns_ratio"]  # Ns/Np
    rr, vr = p["ripple_pct"], p["vout_ripple_pct"]
    iout = po/vo
    iin = po/(vin*eta)
    warnings, notes, components = [], [], []
    d = None
    lmag = None
    if topology == "LLC Resonant":
        # Resonant tank starting point only; no fixed duty-ratio model is used.
        cr = p["resonant_cap"]
        fr = p["resonant_freq"]
        lr = 1/((2*math.pi*fr)**2*cr)
        d = None
        switch_v = vin
        switch_i = iin
        diode_v = vo
        diode_i = iout
        c_out = iout/(8*fs*max(vo*vr, 1e-9))
        components += [
            _component("Resonant capacitor Cr", _fmt(cr, "F"),
                       "Use a high-frequency capacitor rated for resonant RMS current and voltage.", "User-specified value."),
            _component("Resonant inductor Lr", _fmt(lr, "H"),
                       "Validate tank gain, magnetizing inductance ratio, Q, load range and ZVS boundaries.",
                       "Calculated from user-entered resonant frequency and Cr."),
            _component("Output capacitor bank", _fmt(c_out, "F"),
                       f"Choose ≥ calculated capacitance; voltage rating above {_fmt(vo, 'V')} with derating.",
                       "First-order ripple estimate only."),
            _component("Primary switch set", f"Approx. bus voltage {_fmt(vin, 'V')}; input current scale {_fmt(iin, 'A')}",
                       "Select using tank RMS/peak currents, ZVS, dead time, SOA and thermal analysis.",
                       "This is not a device stress solution."),
        ]
        notes += [
            "LLC is a resonant converter; a fixed duty-ratio model is not valid for its full operating range.",
            "This V1 calculation only derives Lr from fr and Cr. It does not solve FHA gain curves, ZVS boundaries, transformer magnetizing inductance or control frequency range."
        ]
        warnings.append("LLC design is a resonant-tank starting point only; a complete LLC design requires gain-curve and ZVS analysis.")
    elif topology == "Flyback":
        # D = Vo/(Vo + n*Vin) for ideal CCM flyback.
        d = vo/(vo+n*vin)
        delta_ip = max(iin*rr, 1e-9)
        lmag = vin*d/(fs*delta_ip)
        ip_peak = iin + delta_ip/2
        is_peak = ip_peak/n
        switch_v = vin + vo/n
        switch_i = ip_peak
        diode_v = vo + n*vin
        diode_i = iout
        c_out = iout*d/(fs*max(vo*vr, 1e-9))
        components += [
            _component("Transformer / coupled inductor magnetizing inductance", _fmt(lmag, "H"),
                       "Select core and turns to avoid saturation; verify leakage inductance and gap.",
                       "Flyback stores energy in the magnetic component; it is not an ordinary transformer-only design."),
            _component("Primary switch", f"Approx. VDS {_fmt(switch_v, 'V')}; peak current {_fmt(switch_i, 'A')}",
                       "Check leakage spike, clamp/snubber, SOA and switching loss.", "Voltage stress excludes leakage-inductance overshoot."),
            _component("Secondary rectifier", f"Approx. reverse voltage {_fmt(diode_v, 'V')}; output current {_fmt(diode_i, 'A')}",
                       "Check reverse recovery, reverse voltage and thermal loss.", "Use suitable fast/Schottky diode where voltage allows.")
        ]
        notes.append("Flyback equations are first-pass CCM estimates. DCM/QR operation needs a different peak-current and energy-per-cycle design.")
    elif topology == "Forward":
        d = vo/(n*vin*eta)
        if d >= 0.5:
            warnings.append("Forward converter duty ratio is near or above the usual practical reset-constrained region. Check reset winding or active-clamp design.")
        switch_v = 2*vin
        switch_i = iin/max(d, 1e-9)
        diode_v = vo + n*vin
        diode_i = iout
        lmag = None
        c_out = iout*(1-d)/(fs*max(vo*vr, 1e-9))
        components += [
            _component("Output inductor", "ΔIL requires a detailed secondary freewheel model",
                       "Size from secondary voltage during on/off intervals and selected ripple target.",
                       "This V1 model does not calculate forward output-inductor value."),
            _component("Transformer turns ratio", f"Ns/Np = {n:.4g}",
                       "Verify reset volt-seconds, core flux, insulation and winding currents.",
                       "Reset winding / active clamp / two-switch reset must be specified.")
        ]
        notes.append("Forward converter magnetizing reset and output-inductor design are not fully solved by this first-pass model.")
    else:
        # Full bridge, half bridge, push-pull and PSFB: approximate transformer duty gain.
        factor = {"Push-Pull": 2.0, "Half-Bridge": 0.5, "Full-Bridge": 1.0,
                  "Phase-Shifted Full-Bridge": 1.0}[topology]
        d = vo/(factor*n*vin*eta)
        if topology in ("Push-Pull", "Half-Bridge") and d > 0.45:
            warnings.append("Per-switch duty is high for this topology; verify maximum duty, dead time and transformer reset/flux balance.")
        switch_v = (2*vin if topology == "Push-Pull" else vin if topology == "Half-Bridge" else vin)
        switch_i = iin/max(2*d, 1e-9)
        diode_v = vo + factor*n*vin
        diode_i = iout
        c_out = iout*(1-d)/(fs*max(vo*vr, 1e-9))
        components += [
            _component("Transformer turns ratio", f"Ns/Np = {n:.4g}",
                       "Check primary/secondary RMS current, leakage, insulation, core flux and thermal rise.",
                       "Actual ratio depends on rectifier arrangement and modulation convention."),
            _component("Primary switch set", f"Approx. voltage stress per switch {_fmt(switch_v, 'V')}",
                       "Select matched devices; verify current sharing, dead time, SOA and gate drive.",
                       "Push-pull switch voltage can approach 2× input plus spikes."),
            _component("Output inductor", "Detailed rectifier-specific sizing required",
                       "Calculate from rectified secondary waveform and ripple target.",
                       "Not fully sized by this simplified model.")
        ]
        notes.append("Bridge and push-pull current stresses are approximate and depend on modulation, rectifier and transformer implementation.")

    components.append(_component("Output capacitor bank", _fmt(c_out, "F"),
        f"Choose ≥ calculated capacitance; voltage rating above {_fmt(vo, 'V')} with derating.",
        "Check ESR, ripple current and transient load response."))
    components.append(_component("Transformer primary turns", f"User input Np = {p['primary_turns']} turns",
        "Verify Bpk using volt-seconds: ΔB ≈ Vprimary·ton/(Np·Ae).",
        "Core area, waveform, reset, material and temperature must be considered."))

    ae = p["core_area"]
    np_turns = p["primary_turns"]
    if topology in ("Flyback", "Forward", "Push-Pull", "Half-Bridge", "Full-Bridge", "Phase-Shifted Full-Bridge"):
        primary_voltage = vin
        ton = max(d, 0) / fs
        bpk = primary_voltage*ton/(np_turns*ae)
        components.append(_component("Estimated flux excursion", _fmt(bpk, "T"),
            f"Compare against design limit {_fmt(p['flux_limit'], 'T')} at worst-case input and temperature.",
            "Simplified volt-second estimate; waveform and reset/bipolar excitation change peak flux."))
        if bpk > p["flux_limit"]:
            warnings.append("Estimated transformer flux excursion exceeds the entered design limit. Increase turns/core area or revise switching conditions.")
    if d is not None and (d <= 0 or d >= 1):
        warnings.append("Calculated duty ratio is outside 0–1. Revise turns ratio or voltage specifications.")
    return {
        "duty": d, "gain": None, "iin": iin, "iout": iout, "il_avg": iin,
        "delta_i": iin*rr, "inductance": lmag, "capacitance": c_out,
        "switch_v": switch_v, "switch_i": switch_i, "diode_v": diode_v,
        "diode_i": diode_i, "components": components, "warnings": warnings,
        "notes": notes, "waveform": _waveform(iin, iin*rr, fs)
    }

def _analyze_at_input(p, topology, vin):
    if topology in ("Buck", "Synchronous Buck", "Boost", "Synchronous Boost",
                    "Inverting Buck-Boost", "SEPIC", "Ćuk", "Zeta", "Interleaved Boost"):
        return _nonisolated(p, topology, vin)
    return _isolated(p, topology, vin)

def calculate_design(p):
    vin_min, vin, vin_max, vo, po, fs, eta = _base_validate(p)
    topology = p["topology"]
    if topology not in TOPOLOGIES:
        raise ValueError("Unknown converter topology.")
    nominal = _analyze_at_input(p, topology, vin)

    # Operating range analysis
    range_rows = []
    for label, v in [("Minimum input", vin_min), ("Nominal input", vin), ("Maximum input", vin_max)]:
        r = _analyze_at_input(p, topology, v)
        range_rows.append({
            "Condition": label, "Vin (V)": round(v, 4),
            "Duty ratio (%)": None if r["duty"] is None else round(r["duty"]*100, 3),
            "Average input current (A)": round(r["iin"], 4),
            "Output current (A)": round(r["iout"], 4),
            "Inductance / Lm (µH)": None if r["inductance"] is None else round(r["inductance"]*1e6, 3),
            "Switch voltage estimate (V)": None if r["switch_v"] is None else round(r["switch_v"], 3)
        })

    # Basic current mode indicator where an inductor estimate exists
    mode = "Not determined"
    if nominal["inductance"] and nominal["delta_i"] is not None:
        if topology in ("Buck", "Synchronous Buck"):
            iavg = nominal["iout"]
        elif topology in ("Boost", "Synchronous Boost", "Interleaved Boost"):
            iavg = nominal["iin"] / (int(p.get("phases", 2)) if topology == "Interleaved Boost" else 1)
        else:
            iavg = nominal["il_avg"]
        valley = iavg - nominal["delta_i"]/2
        mode = "CCM at nominal point" if valley > 0 else "Boundary / DCM likely at nominal point"
        if valley <= 0:
            nominal["warnings"].append("Calculated inductor valley current is zero or negative; CCM sizing assumptions are not valid at this point. Recalculate using a DCM model.")

    duty_txt = "N/A" if nominal["duty"] is None else _fmt(nominal["duty"]*100, "%")
    headline = [
        _headline("Duty ratio", duty_txt),
        _headline("Input current", _fmt(nominal["iin"], "A")),
        _headline("Output current", _fmt(nominal["iout"], "A")),
        _headline("Operating mode", mode)
    ]
    components = nominal["components"]
    components.insert(0, _component("Operating point", f"{_fmt(vin, 'V')} → {_fmt(vo, 'V')}, {_fmt(po, 'W')}",
                                    "Confirm all values against system-level requirements.",
                                    f"Estimated efficiency: {eta*100:.1f}%; switching frequency: {_fmt(fs, 'Hz')}."))

    nominal["headline"] = headline
    nominal["components"] = components
    nominal["range_analysis"] = range_rows
    nominal["topology"] = topology
    nominal["inputs"] = {
        "Vin_min_V": vin_min, "Vin_nom_V": vin, "Vin_max_V": vin_max,
        "Vout_V": vo, "Pout_W": po, "efficiency_estimate": eta,
        "switching_frequency_Hz": fs, "ripple_fraction": p["ripple_pct"]
    }
    nominal["notes"] += [
        "The estimated efficiency is an input assumption, not a calculated result.",
        "Voltage and current stress values are first-order estimates and generally exclude parasitic overshoot, reverse recovery, leakage spikes and layout effects.",
        "Component selection must use worst-case input, startup, overload, short-circuit, transient and thermal conditions."
    ]
    return nominal

def result_to_dataframe(result):
    rows = []
    rows.append({"Parameter": "Topology", "Value": result.get("topology", "")})
    for item in result.get("headline", []):
        rows.append({"Parameter": item["name"], "Value": item["value"]})
    keys = [
        ("Average input current", "iin", "A"),
        ("Output current", "iout", "A"),
        ("Duty ratio", "duty", "fraction"),
        ("Inductance / magnetizing inductance", "inductance", "H"),
        ("Output capacitance estimate", "capacitance", "F"),
        ("Inductor current ripple", "delta_i", "A"),
        ("Switch voltage stress estimate", "switch_v", "V"),
        ("Switch current stress estimate", "switch_i", "A"),
        ("Diode reverse voltage estimate", "diode_v", "V"),
        ("Diode average current estimate", "diode_i", "A")
    ]
    for label, key, unit in keys:
        value = result.get(key)
        if value is not None:
            rows.append({"Parameter": label, "Value": f"{value:.8g} {unit}"})
    for c in result.get("components", []):
        rows.append({"Parameter": c["Component"], "Value": c["Calculated / estimated"]})
    return pd.DataFrame(rows)

def make_design_summary(result):
    lines = [
        "DC-DC CONVERTER DESIGN SUMMARY",
        "=" * 34,
        f"Topology: {result.get('topology')}",
        "",
        "HEADLINE RESULTS"
    ]
    for item in result.get("headline", []):
        lines.append(f"- {item['name']}: {item['value']}")
    lines += ["", "COMPONENT SIZING"]
    for c in result.get("components", []):
        lines.append(f"- {c['Component']}: {c['Calculated / estimated']}")
        lines.append(f"  Guidance: {c['Preliminary selection guidance']}")
    lines += ["", "WARNINGS"]
    lines += [f"- {x}" for x in result.get("warnings", [])] or ["- None generated."]
    lines += ["", "NOTES"]
    lines += [f"- {x}" for x in result.get("notes", [])]
    lines += ["", "IMPORTANT: Preliminary analytical estimates only. Validate by simulation, datasheet review, thermal analysis and controlled hardware testing."]
    return "\n".join(lines)
