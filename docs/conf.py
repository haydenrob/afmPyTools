# Configuration file for the Sphinx documentation builder.
#
# Full list of options:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import os
import sys

# The afmPyTools package lives in the repository root (the folder above docs/).
sys.path.insert(0, os.path.abspath(".."))


# -- Project information -----------------------------------------------------

project = "afmPyTools"
author = "Thomas Tilger, Esther Ohnesorge, Michalis Tsintsaris, Hayden Robertson, Regine von Klitzing"
copyright = "2025, Thomas Tilger, Esther Ohnesorge, Michalis Tsintsaris, Hayden Robertson, Regine von Klitzing"


# -- General configuration ---------------------------------------------------

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",  # numpy-style docstrings
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
    "sphinx.ext.mathjax",
    "sphinxcontrib.bibtex",
]

# BibTeX database used by the testimonials page.
bibtex_bibfiles = ["publications.bib"]
bibtex_default_style = "unsrt"

exclude_patterns = ["_build", "Thumbs.db", ".DS_Store", "**.ipynb_checkpoints"]

# The `igor` package (used to read .ibw files) is only needed when the code runs,
# not to build the documentation. Mocking it also avoids its NumPy < 1.24 limit.
autodoc_mock_imports = ["igor"]
autodoc_member_order = "bysource"

# Docstrings contain a few extra numpy-style sections besides the standard ones.
napoleon_numpy_docstring = True
napoleon_google_docstring = False
napoleon_custom_sections = [
    "Behaviour and algorithm",
    "Key actions performed",
    "High-level behaviour",
    "Side effects",
    "Notes and edge cases",
]

intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
    "numpy": ("https://numpy.org/doc/stable/", None),
    "scipy": ("https://docs.scipy.org/doc/scipy/", None),
    "pandas": ("https://pandas.pydata.org/docs/", None),
    "matplotlib": ("https://matplotlib.org/stable/", None),
}


# -- Options for HTML output -------------------------------------------------

html_theme = "sphinx_rtd_theme"
