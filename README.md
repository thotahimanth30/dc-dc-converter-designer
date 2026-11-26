# DC–DC Converter Designer — Version 1.0

A Streamlit-based theoretical design assistant for preliminary sizing of common DC–DC converter topologies.

## Included topologies

### Non-isolated
- Buck
- Synchronous Buck
- Boost
- Synchronous Boost
- Inverting Buck–Boost
- SEPIC
- Ćuk
- Zeta
- Interleaved Boost

### Isolated
- Flyback
- Forward
- Push–Pull
- Half-Bridge
- Full-Bridge
- Phase-Shifted Full-Bridge
- LLC Resonant (resonant Lr starting calculation only)

## Features
- User-entered input range, output voltage, power, efficiency assumption and switching frequency
- First-pass duty ratio, current, inductance and capacitance estimates where supported
- Approximate switch and rectifier stress estimates
- Preliminary component selection guidance
- Minimum / nominal / maximum input sweep
- CCM check where an inductor model is available
- Illustrative inductor-current waveform
- CSV and JSON exports and text design summary

## Installation (Windows)

1. Install Python 3.10 or later from https://www.python.org/downloads/
2. During installation, enable **Add Python to PATH**.
3. Extract this ZIP file.
4. Open Command Prompt in the extracted `dc_dc_converter_designer_v1` folder.
5. Create a virtual environment:

   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   ```

6. Install dependencies:

   ```powershell
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

7. Start the application:

   ```powershell
   streamlit run app.py
   ```

8. The application should open in your browser. If not, open the local URL printed in the terminal (usually http://localhost:8501).

## Installation (Linux / macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

## Engineering scope and limitations

This is a preliminary analytical calculator, not an automatic production-ready converter design system.

- The efficiency value is an assumed input; it is not derived from component loss models.
- Buck/Boost family calculations use ideal CCM relationships and first-order ripple assumptions.
- The SEPIC, Ćuk and Zeta calculations are approximate; detailed capacitor RMS current, coupled-inductor effects and topology-specific stress checks are required.
- Flyback calculations use a first-pass CCM model. DCM, quasi-resonant and active-clamp flyback need separate models.
- Forward, push-pull and bridge converter transformer reset, rectifier and output-filter details need topology-specific design review.
- LLC currently calculates Lr from the specified resonant frequency and Cr only. It does not solve FHA gain curves, ZVS boundaries, Q, magnetizing inductance or control-frequency limits.
- The displayed voltage/current stresses exclude parasitic overshoot, leakage spikes, reverse recovery, startup and fault conditions.
- Thermal, control-loop compensation, EMI/EMC, isolation coordination, creepage/clearance, short-circuit protection and PCB layout are not yet implemented.

## Validation workflow

1. Define the complete electrical operating range.
2. Run the analytical calculator.
3. Verify equations and assumptions against a recognized power-electronics textbook or application note.
4. Build the exact topology in LTspice or another circuit simulator.
5. Compare steady-state voltage/current/ripple and startup/transient behavior.
6. Select real components using manufacturer datasheets and derating.
7. Complete thermal, magnetics, protection, EMI and safety reviews.
8. Perform staged, current-limited bench validation.

## Project structure

```text
dc_dc_converter_designer_v1/
├── app.py
├── requirements.txt
├── README.md
├── converter_tool/
│   ├── __init__.py
│   └── calculations.py
└── tests/
    └── test_calculations.py
```

## Run basic tests

```powershell
python -m unittest discover -s tests -v
```
