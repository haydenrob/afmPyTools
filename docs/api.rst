.. _api:

API reference
=============

The processing steps are in :mod:`afmPyTools.afm_process`; the remaining modules contain
the functions and classes that they use. The user-facing entry points are
:func:`~afmPyTools.afm_process.split_approach_retract`,
:func:`~afmPyTools.afm_process.transform`,
:func:`~afmPyTools.afm_process.merge_curves` and
:func:`~afmPyTools.afm_process.smooth_mastercurve`, together with
:class:`~afmPyTools.afm_additional.Feedback`, :class:`~afmPyTools.afm_plotting.Plot` and
:class:`~afmPyTools.afm_plotting.PlotRanges`.

.. toctree::
   :maxdepth: 2

   api/afm_process
   api/afm_additional
   api/afm_plotting
   api/afm_import
