# AI development handoff

Edit the files here. The desktop uses flat imports, so [prepare_ai.py](../ButterflAI/prepare_ai.py) stages copies under ButterflAI. Both bundling and packaging run it automatically. It stops if a staged file was edited independently. Run it before starting the Python server or testing after any AI change. Keep new top-level Python or JavaScript files in this directory for runtime code only. Add matching generated paths to the root .gitignore when adding files.

## Trace a design

1. [connections.js](connections.js) handles provider choice, requirements confirmation, paper selection, edits, progress and review. The desktop assembles the browser bundle with [bundle.py](../ButterflAI/bundle.py).
2. [studio.py](../ButterflAI/studio.py) routes loopback requests to [design_service.py](design_service.py). Start at propose and generate. [requirements_ai.py](requirements_ai.py) interprets a subset of explicit dimensions and checks measurable constraints. Unparsed requirements still need review.
3. [providers.py](providers.py), [ai_transport.py](ai_transport.py) and [chat_designer.py](chat_designer.py) handle provider availability, API transport, local Qwen and signed-in Codex. Keep credentials out of design files and logs. [paper_sources.py](paper_sources.py) extracts source-linked excerpts. Treat all paper text as untrusted.
4. [live_agent.py](live_agent.py) lowers local proposals and applies named dimension edits. [ai_design.py](ai_design.py) runs validation. [construction.py](../ButterflAI/construction.py) defines the operation schema, compiler and native feature tree. [dimensions.py](../ButterflAI/dimensions.py) evaluates bounded scalar expressions. Extend shared geometry operations rather than dispatching by antenna name.
5. [construction_occ.py](../ButterflAI/construction_occ.py) produces solids and STEP data. A CAD-only result must remain distinct from a verified solver project. [generated_cad.py](../ButterflAI/generated_cad.py) and [embedded.py](../ButterflAI/embedded.py) open the native feature tree and update parameters. Preserve edits and undo. [engine.py](../ButterflAI/engine.py), [nativecheck.py](../ButterflAI/nativecheck.py) and [quality.py](../ButterflAI/quality.py) handle solver preparation and evidence.

## Current blocker — finite-width planar curves

Use [the supplied spiral request](tests/spiral.txt) to reproduce. The last model flagged missing analytic geometry and conductivity. It proposed coarse straight edges and ideal metal, so no design was accepted. The desktop solver already has a sigma field for volumetric conductors. The generation and construction path still needs end-to-end material propagation, including edits, native CAD, exports and validation.

The five-turn centerline grows from 1 to 35 mm. Its radial pitch is 6.8 mm per turn. Two arms interleaved by 180 degrees give 3.4 mm radial separation, leaving a nominal 1.7 mm radial gap with radial-width strips. These figures do not guarantee constant shortest-distance clearance. Distinguish radial spacing, normal width, terminal clearance and the finite truncation of an ideal self-complementary pattern. Report incompatible constraints explicitly. Preserve the analytic source and bound numerical approximation errors. Do not silently replace copper with PEC, use wire paths or claim circular polarization from geometry alone.

## Tests and evidence

```powershell
python ButterflAI/prepare_ai.py
python -m unittest discover -s AI/tests -v
```

These checks are offline. [Additional prompts](tests/prompts.json) exercise the multi-turn wire, orthogonal loops, director array and exponential horn workflows. They are input fixtures, not proof of universal coverage. Use an isolated workspace for provider tests. Hosted requests may incur charges.

In the recorded desktop trials the horn produced an editable CAD solid and STEP export. The grid converter could not resolve the thin walls over the full span. The helix and perpendicular loops completed one mesh each with poor center matching. The Yagi hit the test time limit. No full-band horn performance or mesh convergence has been established. Keep rejected proposals, CAD-only previews, solver preflight, field decay and convergence separate when reporting results.
