afmPyTools - AFM force curve analysis in Python
================================================

.. _GitHub repository: https://github.com/haydenrob/afmPyTools

*afmPyTools* is a set of Python tools for processing atomic force microscopy (AFM)
force curves. Starting from raw Igor binary wave (``.ibw``) files, it turns
deflection vs. sensor position into force vs. separation and combines many curves
into one smooth master curve per measurement. The files have been tested with
data from a Cypher ES AFM and a Bruker MFP-3D BIO AFM.

*afmPyTools* is based on earlier Igor Pro procedures written by Michael Ludwig,
Sebastian Schön and Simon Becker, which it reimplements in Python.

The processing is file based: every step reads the files written by the previous
one and writes its own results (text files and overview figures) next to the raw
data. Intermediate results can therefore be inspected, edited or re-created at any
time.

.. list-table::
   :header-rows: 1
   :widths: 5 28 67

   * - Step
     - Function
     - What it does
   * - 1
     - :func:`~afmPyTools.afm_process.split_approach_retract`
     - Splits every ``.ibw`` file into an approach (trace) and a retraction
       (retrace) curve and saves them as text files.
   * - 2
     - :func:`~afmPyTools.afm_process.transform`
     - Subtracts a baseline, fits the constant-compliance region and converts
       deflection (V) vs. sensor position to force (N) vs. separation (m).
   * - 3
     - :func:`~afmPyTools.afm_process.merge_curves`
     - Optionally excludes curves with poor fits and merges the rest into one master
       curve per measurement and run.
   * - 4
     - :func:`~afmPyTools.afm_process.smooth_mastercurve`
     - Smooths the master curve with a Gaussian filter.

*afmPyTools* is free software distributed under the BSD 3-clause license (see
:ref:`license`). The code is on the `GitHub repository`_; issues and contributions
are welcome (see :doc:`development`).

.. toctree::
   :maxdepth: 2
   :caption: Contents:

   installation
   quickstart
   configuration
   results
   methods
   faq
   development
   testimonials
   api

Indices and tables
==================

* :ref:`genindex`
* :ref:`modindex`
