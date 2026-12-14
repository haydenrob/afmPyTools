.. _results:

Results
=======

Every step writes text files next to the raw data and, if requested, overview figures. This
page lists the files and explains how to read the figures.

.. _output_files:

Output files
------------

Everything is written to a ``txt`` folder inside each measurement folder, once for each
run (``trace`` and ``retrace``)::

   <measurement>/txt/
   ├── <run>/
   │   ├── TRACE_<name>_RAW.txt                  (or RETRACE_<name>_RAW.txt)
   │   ├── Force_vs_Separation/
   │   │   ├── Force_vs_Separation<id>.txt
   │   │   ├── SavedData.txt
   │   │   ├── fitranges.txt
   │   │   ├── F_vs_Sep_Transformation.png
   │   │   └── FoR_vs_Sep_Transformation.png
   │   └── extra/
   │       ├── separationMaster.txt
   │       ├── forceMaster.txt
   │       ├── forceMaster_FoR.txt
   │       ├── wavelist.txt
   │       ├── separationMaster_smth.txt
   │       ├── forceMaster_smth.txt
   │       ├── forceMaster_smth_FoR.txt
   │       ├── F_vs_Sep_Merging.png
   │       ├── FoR_vs_Sep_Merging.png
   │       ├── F_vs_Sep_Smoothing.png
   │       └── FoR_vs_Sep_Smoothing.png
   └── extra/
       ├── F_vs_Sep_Smoothing_Trace_Retrace_Overlay.png
       └── FoR_vs_Sep_Smoothing_Trace_Retrace_Overlay.png

The ``F_vs_Sep_*`` figures are only written with ``plot=Plot.force`` or ``Plot.both`` and
the ``FoR_vs_Sep_*`` figures with ``Plot.FoR`` or ``Plot.both``. The files directly in
``txt/extra`` are only written by
:func:`~afmPyTools.afm_process.smooth_mastercurve` with ``plot_trace_retrace_overlay=True``.
Figures that are not written in a run are deleted, so that no outdated figure stays
behind.

File formats
~~~~~~~~~~~~

All text files are tab separated and have a header line, except the master curves, which
have a single column.

``TRACE_<name>_RAW.txt``, ``RETRACE_<name>_RAW.txt`` (step 1)
   Two columns, headed ``wave1`` and ``wave2``: the deflection in V and the sensor
   position in m. The lines are terminated with a carriage return, as in the files
   written by Igor.

``Force_vs_Separation<id>.txt`` (step 2)
   Three columns: ``separation`` (m), ``force`` (N) and ``FoR`` (N/m). ``<id>`` is the
   part of the original file name after its last underscore.

``SavedData.txt`` (step 2)
   One row per raw curve with the fit results. The columns are ``filename``,
   ``sensitivity`` (V/m) and its error, ``constant compliance offset`` (V) and its error,
   ``constant compliance residual standard deviation`` (V), ``baseline slope`` (V/m) and
   its error, ``baseline offset`` (V) and its error, and ``baseline residual standard
   deviation`` (V). The units are part of the column names. Rows of curves for which a fit
   failed are NaN. The two residual standard deviations are what
   :func:`~afmPyTools.afm_process.merge_curves` uses to exclude curves.

``fitranges.txt`` (step 2)
   One row per raw curve with the fit ranges that were actually used: ``filename``,
   ``length / points`` and, for the constant-compliance fit (``CC_``) and the baseline fit
   (``BL_``), the first and last point index (``..._lowlim_idx``, ``..._highlim_idx``) and
   the force and FoR (constant compliance) or the separation (baseline) at those points.
   The last index is the first point *outside* the range.

``separationMaster.txt``, ``forceMaster.txt``, ``forceMaster_FoR.txt`` (step 3)
   One column each with a header of the same name as the file: the merged master curve
   in m, N and N/m.

``wavelist.txt`` (step 3)
   One column, ``filename``: the raw curves that went into the master curve.

``separationMaster_smth.txt``, ``forceMaster_smth.txt``, ``forceMaster_smth_FoR.txt`` (step 4)
   The smoothed master curve, in the same format as the master curve.

.. note::

   If you change the on-disk formats (file names, columns), later steps and downstream
   scripts may stop working. The processing functions read each other's files and rely on
   the names and the column order described here.

.. _figures:

Figures
-------

Each step can draw overview figures (``plot`` argument). They are made to check the
processing at a glance and are saved as PNG files when ``save=True`` (see :ref:`output_files`).
Use ``plot=Plot.none`` to skip them, ``Plot.force`` or ``Plot.FoR`` for one kind, or
``Plot.both``. The figures show the force in nN and the FoR in mN/m; see
:ref:`plotranges` for how the axes are set.

The cell
~~~~~~~~

All figures are grids of the same cell. A cell has four axes:

* **Main (top right):** the whole curve. It shares the force and FoR range of the
  constant-compliance panel and the separation range of the baseline panel.
* **Inset (in the main panel):** a zoomed view of the curve with a linear or a
  logarithmic y axis, set by ``scale_inset`` in :func:`~afmPyTools.afm_process.transform`
  and by the figure layout in the other steps.
* **Constant compliance (left):** a zoom on the contact region, small separations and
  high forces. The fit of the sensitivity happens here.
* **Baseline (bottom):** a zoom on forces close to zero over the whole separation range.
  The baseline fit happens here.

Transformation figure
~~~~~~~~~~~~~~~~~~~~~

``F_vs_Sep_Transformation.png`` and ``FoR_vs_Sep_Transformation.png`` (in
``Force_vs_Separation``) contain one cell per raw curve, ``ncols`` cells per row, with the
file name as the title of the inset. Points that were used for a fit are **red**, all
others dark grey. Use them to check that

* the red points of the constant-compliance range lie on the steep, straight part of the
  curve in contact, and
* the red points of the baseline range lie on the flat part far from the surface, without
  features.

If not, adjust ``fitranges_df`` or ``FoR_threshold`` (see :ref:`fitranges`) and run
:func:`~afmPyTools.afm_process.transform` again. Curves that were skipped because of an
invalid fit range do not appear in the grid.

Merging figure
~~~~~~~~~~~~~~

``F_vs_Sep_Merging.png`` and ``FoR_vs_Sep_Merging.png`` (in ``extra``) have four cells:
the single curves with a linear and with a logarithmic inset, and the merged master curve
with a linear and with a logarithmic inset.

Every single curve has its own colour from the viridis colour map (reversed, in the order of the files). The
inset legend shows ``num_markers`` of these colours with the curve number. Curves that
were excluded by ``auto_pick`` are drawn in **dark grey**. The master curve is dark grey,
too.

Smoothing figure
~~~~~~~~~~~~~~~~

``F_vs_Sep_Smoothing.png`` and ``FoR_vs_Sep_Smoothing.png`` (in ``extra``) have three
cells: an overview with a linear and one with a logarithmic inset, and a zoom with the
force range of ``bl_zoom`` in the baseline panel. The master curve is dark grey and the
smoothed curve **red**. In the two overview cells the median fit ranges over all curves
are highlighted in yellow (the constant-compliance range in the constant-compliance
panel and the baseline range in the baseline panel).

Check that the red curve follows the grey one without cutting off its features; if it
does, reduce ``sigma``.

Trace and retrace overlay
~~~~~~~~~~~~~~~~~~~~~~~~~

With ``plot_trace_retrace_overlay=True``, the smoothed trace (**red**) and retrace
(**blue**) of a measurement are drawn in one figure with the same three cells as the
smoothing figure. It is written to ``<measurement>/txt/extra``.

Figure size and thinning
~~~~~~~~~~~~~~~~~~~~~~~~

``singleplot_width`` is the width of one cell in inches, so a figure with four cells is
four times as wide. ``nth`` only thins the *plotted* points (every n-th point); it does
not change any saved data. All figures use the same fonts and line widths scaled with
``singleplot_width``.
