.. _faq_chapter:

Frequently asked questions
==========================

Installation and imports
------------------------

``AttributeError: module 'numpy' has no attribute 'complex'`` when importing
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The ``igor`` package needs ``np.complex``, which NumPy removed in version 1.24. Install
an older NumPy, for example ``pip install numpy==1.23.5`` (see :doc:`installation`).

``ModuleNotFoundError: No module named 'afmPyTools'``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

*afmPyTools* is not installed as a package. Add the folder that contains the
``afmPyTools`` directory (the repository root) to ``sys.path`` or start Python from
there (see :doc:`installation`).


Running the steps
-----------------

A window asks me how to split a curve
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:func:`~afmPyTools.afm_process.split_approach_retract` found several peaks in the
deflection that it could not decide between (see :ref:`split_step`). The inspection plot
shows the approach in red, the retraction in blue, the whole curve in black and the
peaks as circles. Choose the first peak, the last peak or the middle. If you close the
window without choosing, that file is reported as an error and skipped.

``No peaks found in <folder> for <file>. We split the data in the middle.``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The deflection of that file has no peak that reaches 90 % of its range with a prominence
of 50 %. The inspection plot shows where the data were split. Check whether the file is a
complete force curve.

``Skipping <file> due to invalid fit range.``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A straight-line fit in :func:`~afmPyTools.afm_process.transform` had fewer than two
points. Either a fit range in ``fitranges_df`` is too short for that curve, or
``FoR_threshold`` is so low that the constant-compliance range ends right after it
starts, or the table passed as ``cc_fitparams_df`` has no usable ``slope_CC`` or
``sensitivity`` value for the file. The curve is not saved and its row in
``SavedData.txt`` is NaN.

``Skipping <folder> - <run> - <file>: ... is missing or unreadable.``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

:func:`~afmPyTools.afm_process.merge_curves` listed the file in ``SavedData.txt`` but its
transformed ``Force_vs_Separation<id>.txt`` does not exist. This is expected for curves
that were skipped in :func:`~afmPyTools.afm_process.transform`. If it is not, run
``transform`` again.

``Skipping <folder> - <run>: no force curves selected for merging.``
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

No curve was left to merge, because all transformations failed or ``auto_pick`` excluded
everything. No master curve is written. Try a larger ``multiples`` or ``auto_pick=False``.

Why are some curves missing from the master curve?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

With ``auto_pick=True`` curves whose baseline or constant-compliance fit has a residual
standard deviation more than ``multiples`` standard deviations from the mean of all curves
are excluded (see :doc:`methods`). They are drawn in grey in the merging figure and are
not listed in ``wavelist.txt``. Increase ``multiples`` to keep more curves, or use
``auto_pick=False`` to keep all of them.

Do I have to run all four steps every time?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

No. Every step reads the files written by the previous one, so you can repeat one step
(for example the smoothing with a different ``sigma``) without the earlier ones. Re-running
a step overwrites its output.

How do I process only the approach or only the retraction?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Pass ``TrOrRe=["trace"]`` or ``TrOrRe=["retrace"]``. The split step always writes both.

How do I process several measurement folders?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Add one row per folder to ``fitranges_df`` (see :ref:`fitranges`). ``FoR_threshold`` can
be a list with one value per row. ``k`` and ``R_eff`` are single values for all folders.

How do I run without any figures?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Use ``plot=Plot.none`` in the steps and, to avoid inspection plots in the split step, a
non-interactive matplotlib backend such as ``MPLBACKEND=Agg``. The dialog of the split
step is independent of the backend (see above).

Does the split step change my raw files?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

No. The ``.ibw`` files are only read. All output goes to the ``txt`` folder of each
measurement.

Parameters
----------

How do I choose the fit ranges and ``FoR_threshold``?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Run :func:`~afmPyTools.afm_process.transform`, look at the red fit regions in the
transformation figure (see :ref:`figures`) and adjust until the constant-compliance range
covers the straight, steep part of the curve in hard contact and the baseline range the
flat part far from the surface. See :ref:`fitranges`.

How do I choose ``sigma``?
~~~~~~~~~~~~~~~~~~~~~~~~~~

``sigma`` is the standard deviation of the Gaussian kernel in *data points* of the master
curve. The right value depends on how many curves were merged and how noisy they are.
Increase it until the red smoothed curve in the smoothing figure no longer follows the
noise but still follows the features of the grey master curve.

What units do I have to use?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

SI units: ``k`` in N/m and ``R_eff`` in m. The output files are in V, m, N and N/m
(see :ref:`output_files`). Only the figures use nm, nN and so on (see :ref:`plotranges`).

What is "FoR" in the output?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

*FoR* is the force divided by the effective radius, :math:`F / R_\mathrm{eff}`, in N/m. It
is saved next to the force in every file.

Getting help
------------

What is the best way to ask for help or report a bug?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Please open an issue on the `GitHub repository <https://github.com/haydenrob/afmPyTools/issues>`_.
If you report an error, include the printed message, the versions of Python, NumPy and
pandas, and the call of the function that failed.
