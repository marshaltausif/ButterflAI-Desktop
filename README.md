# ButterflAI Desktop 1.0 RC

Windows x64 source snapshot of the installed ButterflAI desktop app. This repository contains only that desktop version, its build inputs, bundled examples and a matching unsigned setup program.

The main window is created by [butter_window.py](ButterflAI/butter_window.py), using PySide6 and a compatible FreeCAD Python runtime. [embedded.py](ButterflAI/embedded.py) hosts the WebView2 editor and CAD viewport. The application uses FreeCAD for CAD operations and openEMS for electromagnetic analysis. If CAD is unavailable the standalone server can also open the desktop interface in a local browser.

## Review without running the installer

- Start with [studio.py](ButterflAI/studio.py) for the loopback HTTP service and solver dispatch, [app.js](ButterflAI/app.js) for the browser editor and [studio4.js](ButterflAI/studio4.js) for the dashboard.
- Follow [design_service.py](ButterflAI/design_service.py) into [ai_transport.py](ButterflAI/ai_transport.py). Review the constrained synthesis in [synthesis_v1.py](ButterflAI/synthesis_v1.py), [rf_plan.py](ButterflAI/rf_plan.py) [rf_shapes.py](ButterflAI/rf_shapes.py) and [pathplan.py](ButterflAI/pathplan.py) separately from direct model-generated geometry.
- For the balanced antipodal Vivaldi, inspect the feed, common-return straps, panel spacing and material assumptions in [layer_geometry.py](ButterflAI/layer_geometry.py). Preflight does not demonstrate impedance matching, gain or mesh convergence.
- [engine.py](ButterflAI/engine.py) builds solver XML and processes probes. [nativecheck.py](ButterflAI/nativecheck.py) checks the discretized PEC connectivity. [checks.py](ButterflAI/checks.py) includes time-decay validation.
- [setup10.cs](ButterflAI/setup10.cs) contains the unsigned installer source. [pins10.json](ButterflAI/pins10.json) lists external downloads and hashes. Third-party license notices are in the application directory.

## Reproduce the UI build

Use Windows, Python 3.12 and Node.js 22. From the ButterflAI subdirectory run the following commands.

```powershell
npm install --ignore-scripts
python bundle.py
python pack10.py
```

To work from source, install the numerical dependencies listed in pins10.json, set OPENEMS_BIN to the installed openEMS executable and run `python studio.py --no-browser`. Open the loopback URL printed by the process. Solid CAD integration requires additional FreeCAD components. AI requires a separate provider setup.

## Distribution

The original ButterflAI-Setup.exe is unsigned. It downloads its dependencies on first installation. Inspect the package and verify SHA256SUMS before testing. The release candidate is experimental. Do not rely on generated antenna designs without independent validation.
