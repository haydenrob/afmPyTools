[![Test](https://github.com/haydenrob/afmPyTools/actions/workflows/tests.yml/badge.svg)](https://github.com/haydenrob/afmPyTools/actions/workflows/tests.yml)
[![Documentation Status](https://readthedocs.org/projects/afmPyTools/badge/?version=latest)](https://afmPyTools.readthedocs.io/en/latest/?badge=latest)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25095683.svg)](https://zenodo.org/badge/latestdoi/25095683/haydenrob/afmPyTools)


# afmPyTools

Python tools for processing atomic force microscopy (AFM) force curves. Starting from
raw Igor `.ibw` files (tested with a Cypher ES and a Bruker MFP-3D BIO AFM), the
pipeline splits each file into approach and retraction, converts deflection vs. sensor
position to force vs. separation, merges the curves of a measurement into a master curve
and smooths it. The four steps are the functions `split_approach_retract`, `transform`,
`merge_curves` and `smooth_mastercurve` in `afmPyTools.afm_process`. Each one reads the
files written by the previous one and writes text files and overview figures next to the
raw data.

## Installation

afmPyTools is not currently a pip-installable package: clone the repository and make the
folder that contains the `afmPyTools` directory importable (e.g.
`sys.path.insert(0, "/path/to/afmPyTools")`). It needs Python 3.11, `numpy`, `pandas`,
`scipy`, `matplotlib` and the `igor` package, which requires **NumPy < 1.24**. `tkinter`
is optional.

```bash
pip install numpy==1.23.5 pandas scipy matplotlib igor
```

## Documentation

The full documentation (quickstart, description of the processing steps, fit and plot
ranges, file formats, FAQ and API reference) is at
**https://afmpytools.readthedocs.io**. To see the whole pipeline run on example data, open
`demos/evaluation.ipynb` from the `demos` folder.

## Contributing and license

Issues and pull requests are welcome; the development section of the documentation
describes the tests and the code style. afmPyTools is released under the BSD 3-Clause
License (see `LICENSE`).
