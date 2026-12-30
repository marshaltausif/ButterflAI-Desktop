# ButterflAI Desktop

Windows x64 research desktop with local and hosted AI, an integrated FreeCAD workspace and openEMS verification. Start at [AI/README.md](AI/README.md) for the model pipeline, the outstanding spiral case and offline tests.

## Source layout

- [AI](AI) holds the editable generation, requirements, live-edit, provider, literature and AI interface sources.
- [ButterflAI](ButterflAI) holds the CAD compiler, native workspace, solver bridge, web editor and Windows packaging.
- [Windows setup](ButterflAI-Setup.exe) is an unsigned research build. Verify [SHA256SUMS](SHA256SUMS) before use. A CAD result alone does not establish RF performance.

## Development

Use Windows x64, Python 3.10 or newer, Node.js 22 and the .NET Framework x64 C# compiler. Run these commands from the repository root.

```powershell
python ButterflAI/prepare_ai.py
python -m unittest discover -s AI/tests -v
Set-Location ButterflAI
npm ci --ignore-scripts --no-audit --no-fund
python bundle.py
python studio.py --no-browser
```

The browser server prints a loopback URL. The native CAD handoff requires the desktop host. Run `python start_windows.py` from the ButterflAI directory with the appropriate dependencies present. The default edition supports local and hosted models. A local empty `ButterflAI/online.preview` marker switches the backend to hosted mode. For the corresponding hosted UI, add `data-edition="online"` to the root HTML element after bundling. The marker is intentionally ignored by Git.

The [installer inputs](ButterflAI/pins10.json) specify the embedded Python runtime, numerical packages and openEMS. For a source environment install matching NumPy, SciPy and h5py versions and set OPENEMS_BIN if openEMS is outside the expected solver folder. Integrated CAD requires a compatible FreeCAD distribution with Python and PySide6, and WebView2. The tested setup uses FreeCAD 26.3. Boolean operations and STEP review additionally require CadQuery 2.7.0 and its dependencies compatible with the host Python, installed on its import path or under a sibling cad directory. These CAD dependencies and AI provider accounts are separate from the installer.

## Rebuild the installer

From the repository root run `./build.ps1` in PowerShell. Keep the checked-in setup file available during packaging. The build reuses only the FEM and waveguide runtime files from its embedded archive, checks each against [the runtime manifest](ButterflAI/study-runtime.json), and regenerates the app from source. A matching local client ZIP can be provided through BUTTERFLAI_STUDY_ARCHIVE. The installer downloads the remaining pinned dependencies at install time. Third-party notices are included with their respective packages.

The installer supports an offline `--check-package` test when the five files listed in pins10.json are available in a pins10 subdirectory of the working directory. Run it in a scratch folder. This creates a test installation without replacing the user's shortcut. This check does not exercise a clean Windows machine, native CAD or an authenticated hosted provider.
