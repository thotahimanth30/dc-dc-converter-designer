import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from converter_tool.calculations import (
    TOPOLOGIES, calculate_design, result_to_dataframe, make_design_summary
)

st.set_page_config(page_title="DC–DC Converter Designer", page_icon="⚡", layout="wide")

st.title("⚡ DC–DC Converter Designer")
st.caption("Version 1.0 · Theoretical engineering calculator · Streamlit")

with st.sidebar:
    st.header("Design setup")
    topology = st.selectbox("Converter topology", TOPOLOGIES, index=2)
    st.markdown("---")
    st.subheader("Electrical specifications")
    vin_min = st.number_input("Minimum input voltage (V)", min_value=0.1, value=22.0, step=1.0)
    vin_nom = st.number_input("Nominal input voltage (V)", min_value=0.1, value=28.0, step=1.0)
    vin_max = st.number_input("Maximum input voltage (V)", min_value=0.1, value=36.0, step=1.0)
    vout = st.number_input("Output voltage (V)", min_value=0.1, value=100.0, step=1.0)
    pout = st.number_input("Output power (W)", min_value=0.1, value=50.0, step=1.0)
    efficiency = st.slider("Estimated efficiency (%)", min_value=50, max_value=99, value=90, step=1)
    fs_khz = st.number_input("Switching frequency (kHz)", min_value=1.0, value=50.0, step=1.0)
    ripple_pct = st.slider("Inductor / input-current ripple (%)", min_value=5, max_value=80, value=30, step=5)
    vout_ripple_pct = st.slider("Output voltage ripple target (%)", min_value=0.1, max_value=10.0, value=1.0, step=0.1)

    st.markdown("---")
    st.subheader("Topology-specific assumptions")
    turns_ratio = st.number_input("Transformer turns ratio Ns/Np", min_value=0.01, value=2.0, step=0.1,
                                  help="Used for isolated converters. This is secondary turns divided by primary turns.")
    phases = st.number_input("Interleaved phases", min_value=2, max_value=8, value=2, step=1)
    deadtime_ns = st.number_input("Dead time (ns)", min_value=0.0, value=100.0, step=10.0)
    core_area_mm2 = st.number_input("Core effective area Ae (mm²)", min_value=1.0, value=100.0, step=5.0)
    primary_turns = st.number_input("Primary turns Np (turns)", min_value=1, value=20, step=1)
    flux_limit_t = st.number_input("Design flux density limit (T)", min_value=0.05, max_value=0.5, value=0.18, step=0.01)
    resonant_cap_nf = st.number_input("LLC resonant capacitor (nF)", min_value=1.0, value=10.0, step=1.0)
    resonant_freq_khz = st.number_input("LLC resonant frequency (kHz)", min_value=1.0, value=100.0, step=5.0)

    run = st.button("Calculate design", type="primary", use_container_width=True)

params = {
    "topology": topology,
    "vin_min": vin_min, "vin_nom": vin_nom, "vin_max": vin_max,
    "vout": vout, "pout": pout, "efficiency": efficiency / 100,
    "fs": fs_khz * 1000, "ripple_pct": ripple_pct / 100,
    "vout_ripple_pct": vout_ripple_pct / 100,
    "turns_ratio": turns_ratio, "phases": int(phases),
    "deadtime": deadtime_ns * 1e-9,
    "core_area": core_area_mm2 * 1e-6,
    "primary_turns": int(primary_turns), "flux_limit": flux_limit_t,
    "resonant_cap": resonant_cap_nf * 1e-9,
    "resonant_freq": resonant_freq_khz * 1000,
}

if not (vin_min <= vin_nom <= vin_max):
    st.error("Input voltage range must satisfy: minimum ≤ nominal ≤ maximum.")
    st.stop()

if run or "last_result" not in st.session_state:
    try:
        st.session_state.last_result = calculate_design(params)
        st.session_state.last_params = params
    except ValueError as exc:
        st.error(str(exc))
        st.stop()

result = st.session_state.last_result
summary = make_design_summary(result)

tabs = st.tabs(["Design overview", "Component sizing", "Operating range", "Engineering notes", "Export"])

with tabs[0]:
    st.subheader(f"{topology} — preliminary design")
    st.info("Results are analytical estimates. They are not a substitute for simulation, datasheet checks, thermal design, layout review, or hardware validation.")
    cols = st.columns(4)
    metrics = result.get("headline", [])
    for col, item in zip(cols, metrics[:4]):
        col.metric(item["name"], item["value"])
    st.markdown("#### Key calculated values")
    st.dataframe(result_to_dataframe(result), use_container_width=True, hide_index=True)

    if result.get("waveform"):
        wf = result["waveform"]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=wf["time_us"], y=wf["inductor_current_a"], mode="lines", name="Inductor current"))
        fig.update_layout(title="Illustrative inductor-current ripple (one switching period)",
                          xaxis_title="Time (µs)", yaxis_title="Current (A)", height=380)
        st.plotly_chart(fig, use_container_width=True)
        st.caption("Illustrative idealized waveform based on calculated average and ripple current; not a switching simulation.")

with tabs[1]:
    st.subheader("Component sizing and stress estimates")
    st.dataframe(pd.DataFrame(result.get("components", [])), use_container_width=True, hide_index=True)
    st.caption("Select actual parts using manufacturer datasheets. Check repetitive voltage, peak/RMS current, SOA, switching losses, temperature, derating and transient overshoot.")

with tabs[2]:
    st.subheader("Input-range analysis")
    range_df = pd.DataFrame(result.get("range_analysis", []))
    if not range_df.empty:
        st.dataframe(range_df, use_container_width=True, hide_index=True)
    else:
        st.write("No range analysis is available for this topology.")
    st.caption("The range sweep uses the same target output power and idealized equations at minimum, nominal and maximum input voltage.")

with tabs[3]:
    st.subheader("Warnings, assumptions and design checks")
    for warning in result.get("warnings", []):
        st.warning(warning)
    for note in result.get("notes", []):
        st.write("• " + note)
    st.markdown("#### Design summary")
    st.text(summary)

with tabs[4]:
    st.subheader("Download design data")
    df = result_to_dataframe(result)
    st.download_button("Download calculation table (CSV)", df.to_csv(index=False).encode("utf-8"),
                       file_name="converter_design_results.csv", mime="text/csv")
    st.download_button("Download full design data (JSON)",
                       __import__("json").dumps(result, indent=2).encode("utf-8"),
                       file_name="converter_design_results.json", mime="application/json")
    st.download_button("Download design summary (TXT)", summary.encode("utf-8"),
                       file_name="converter_design_summary.txt", mime="text/plain")

st.markdown("---")
st.caption("DC–DC Converter Designer V1.0 · Educational and preliminary engineering use only")
