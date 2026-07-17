[![Test](https://github.com/haydenrob/afmPyTools/actions/workflows/pythonpackage.yml/badge.svg)](https://github.com/haydenrob/afmPyTools/actions/workflows/tests.yml)


# afmPyTools

A small collection of Python tools for processing and analysing atomic
force microscopy (AFM) force curves. The package provides helpers to:

- split raw Igor `.ibw` traces into approach/retract segments
- convert raw deflection vs sensor-position data into force vs separation
- merge multiple force curves into a master curve and smooth the result
- produce publication-ready plots and export intermediate files for
  downstream analysis

This repository contains a set of scripts and helper modules used in the
author's AFM analysis workflow. The code focuses on reproducible, file-based
processing: it reads raw data or intermediate text files, performs
transformations, and writes results back to disk (text files and figures).

## Compatible file formats

The `.ibw` files compatible with this repository have been tested with:
- Cypher ES AFM
- Bruker MFP-3D BIO AFM

## Features

- Split `.ibw` files into approach (trace) and retraction (retrace) `.txt` files
- Transform deflection (V) and sensor position to physical Force and Separation
- Auto-select / filter curves by simple fit-quality masks before merging
- Merge and sort curves in sensor coordinates to preserve mechanical coupling
- Smooth merged master curves with a Gaussian filter while preserving
  mechanical coupling between force and separation
- Produce grid plots for single curves, merged curves and smoothed results

## Requirements

- Python 3.8+ (development was done with recent Python 3.x)
- numpy, pandas, scipy, matplotlib
- igor / igor.binarywave (for reading Igor .ibw files) — optional if you
  process pre-exported `.txt` files instead

Install dependencies in a virtual environment, for example (pip):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt  # create one with numpy,pandas,scipy,matplotlib,igor
```

If you prefer conda:

```bash
conda create -n afm python=3.10
conda activate afm
pip install numpy pandas scipy matplotlib igorpy
```

Note: The repository does not include an exhaustive requirements file; adapt
the commands above according to your environment.

## Quick start

Typical workflow (high level):

1. Place your `.ibw` files in a measurement folder under the `main_path`.
2. Prepare a `paths_folder` / fit-range configuration used by the scripts.
3. Run the processing functions in this order: split -> transform -> merge -> smooth.

Example usage from a Python script or interactive session:

```python
from pathlib import Path
from afm_process import split_approach_retract, transform, merge_curves, smooth_mastercurve

main = Path('/path/to/measurements')
paths_folder = Path('/path/to/paths_folder')  # used by load_fitranges

# 1) Split raw .ibw files into text
split_approach_retract(main, paths_folder, plot_width=10)

# 2) Transform split traces into Force vs Separation
plotranges = {...}            # see plotting helpers for expected structure
transform(main, paths_folder, plotranges, FoR_threshold=0.5, singleplot_width=6, ncols=4, nth=10, TrOrRe=['trace','retrace'], scale_inset=1.0)

# 3) Merge curves
merge_curves(main, paths_folder, TrOrRe=['trace','retrace'], singleplot_width=6, plotranges=plotranges, scale_inset=1.0, nth=10, auto_pick=True, num_markers=5)

# 4) Smooth merged master curve
smooth_mastercurve(main, paths_folder, TrOrRe=['trace','retrace'], singleplot_width=6, plotranges=plotranges, scale_inset=1.0, nth=10, sigma=2.0)
```

Additionally, an example Jupyter notebook (`evaluation.ipynb`) is also provided.
If you prefer to inspect or run per-file operations, open the modules and call
the lower-level helpers (`conversion`, `save_fvssep`, etc.). The repository's
plotting helpers live in `afm_plotting.py` and are used by the higher-level
functions to create figures.

## File layout

- `afm_process.py`  — high-level processing steps (split, transform, merge,
  smooth) and orchestrator functions
- `afm_import.py`   — helpers for loading `.txt` and `.ibw` files
- `afm_plotting.py` — plotting helpers and figure layout utilities
- `afm_additional.py` — miscellaneous utilities used by the pipeline
- `evaluation.ipynb` — example notebook (if present) demonstrating analysis
- `README.md`, `LICENSE`

Output structure (created by the pipeline):

- `<measurement>/txt/trace/TRACE_<name>_RAW.txt`
- `<measurement>/txt/retrace/RETRACE_<name>_RAW.txt`
- `<measurement>/txt/<run>/Force_vs_Separation/Force_vs_Separation<id>.txt`
- `<measurement>/txt/<run>/Force_vs_Separation/SavedData.txt` (fit params)
- `<measurement>/txt/<run>/extra/` (master curves, wavelist and extras)

## Development notes

- The code assumes specific column orderings and upstream metadata fields
  (for example `InvOLS` and `ForceMode` in the Igor notes). If your files
  use different metadata keys adjust the parsing in `split_approach_retract`.
- Many functions print progress and create matplotlib figures; for batch
  processing you may want to disable plotting or run with a non-interactive
  backend.
- The repository is intentionally small and file-oriented to make tracing
  intermediate results easy during experimental analysis.

## Contributing

Contributions are welcome. Please open issues for bugs or feature requests.
If you submit pull requests, keep changes small and include unit tests when
possible. Document any changes to the on-disk formats (SavedData, file
names) to keep downstream users compatible.

## License

This project is provided under the terms of the included `LICENSE` file.
If no license file is present assume a permissive academic/experimental use
policy but confirm with the repository owner before commercial use.

## Contact

For questions about the code or intended use, open an issue or contact the
repository owner.

