.. _configuration:

Configuration
=============

This page describes what you set up before running the pipeline: the layout of the input
data, the fit ranges that select the parts of each curve that are fitted, and the plot
ranges of the figures. The remaining arguments of the processing functions are described
in the :doc:`api`.

.. _input_data:

Input data
----------

Each measurement is a folder below a common ``main_path`` that contains the raw ``.ibw``
files directly (not in sub-folders)::

   main_path/
   └── example1/
       ├── NaCl_1mM_B2C1_0000.ibw
       ├── NaCl_1mM_B2C1_0001.ibw
       └── ...

The file name must end with an ID that is unique within the folder, separated by an
underscore (``<name>_<id>.ibw``). The part after the last underscore is used to name and
to match the intermediate files. The raw files are only ever read, never changed; all
results are written to a new ``txt`` folder inside each measurement folder (see
:ref:`output_files`).

The ``.ibw`` notes must contain the entry ``InvOLS`` and, if you check the feedback loop,
``ForceMode`` (``Open Loop`` or ``Closed Loop``). The wave must have three columns, of
which the second is the deflection (times the ``InvOLS``) and the third the smoothed
sensor position. If your files use other keys, adapt the parsing in
:func:`~afmPyTools.afm_process.split_approach_retract`.

.. _fitranges:

Fit ranges
----------

The fit ranges tell :func:`~afmPyTools.afm_process.transform` which parts of a force curve
to use for the baseline fit and for the constant-compliance fit (see :doc:`methods`).

The ``fitranges_df`` table
~~~~~~~~~~~~~~~~~~~~~~~~~~

``fitranges_df`` is a :class:`pandas.DataFrame` with one row per measurement folder. All
four processing functions take it as their second argument.

The **first column** is the name of the measurement folder (below ``main_path``). The
next four columns are used by *position*, so their names do not matter:

.. list-table::
   :header-rows: 1
   :widths: 10 90

   * - Column
     - Meaning
   * - 2
     - Start of the constant-compliance fit
   * - 3
     - End of the constant-compliance fit (initial value, see below)
   * - 4
     - Start of the baseline fit
   * - 5
     - End of the baseline fit

For example, the one-measurement table used in the quickstart is

.. code-block:: python

   fitranges_df = pd.DataFrame(
       [["example1", 0, 0.13, 0.35, 1]],
       columns=["Folder", "CC_low", "CC_high", "BL_low", "BL_high"],
   )

The values are **fractions of the number of points of a curve**, between 0 and 1. After
the split, a curve is sorted so that point 0 is the point of highest force (in contact)
and point 1 is the end of the curve far from the surface. In the example the constant
compliance fit starts at the first point and ends after 13 % of the points; the baseline is
fitted from 35 % to the end of the curve.

The fractions are converted to point indices separately for every curve (``round(fraction
* number_of_points)``), and the end of a range is excluded. A range must contain at
least two points, otherwise the curve is skipped.

Only the first column is used by :func:`~afmPyTools.afm_process.split_approach_retract`,
:func:`~afmPyTools.afm_process.merge_curves` and
:func:`~afmPyTools.afm_process.smooth_mastercurve`.

The end of the constant-compliance range
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The value in column 3 is only the starting point. After the first fit,
:func:`~afmPyTools.afm_process.transform` moves the end of the range to the point where
the FoR is closest to ``FoR_threshold`` and fits again (see :ref:`transform_step`). The
final range is therefore determined by the force and not by a fixed fraction of the
curve. The ranges that were actually used are saved for every curve in ``fitranges.txt``
and are what the later figures highlight.

Choose ``FoR_threshold`` (in N/m) so that the constant-compliance range only contains
points in hard contact, where the deflection follows the sensor position linearly. The
example notebook uses ``10e-3`` N/m, which corresponds to a force of 10 nN for an
effective radius of 1 µm. Look at the red points in the figures written by ``transform``
(see :ref:`figures`) to judge the choice. If the threshold is so low that the range has
fewer than two points, the curve is skipped with the message ``Skipping <file> due to
invalid fit range.``

If you process several measurement folders with different needs, ``FoR_threshold`` can
be a list with one value per row of ``fitranges_df``.

.. _fixed_sensitivity:

Fixing the sensitivity
~~~~~~~~~~~~~~~~~~~~~~

By default the sensitivity (the slope of the constant-compliance fit) is fitted for every
curve. :func:`~afmPyTools.afm_process.transform` can instead use a fixed value, which is
useful if the constant-compliance region of the individual curves is not well defined.
The baseline is still fitted for every curve. Give one of the following
arguments (not both):

``cc_fitparams_df``
   A DataFrame with a ``slope_CC`` or ``sensitivity`` column (the sensitivity in V/m).
   The row for a curve is chosen by

   1. the file name, if the table has a ``filename``, ``rawfile`` or ``file`` column
      (with or without the extension),
   2. otherwise the measurement folder, if it has a ``measurement``, ``folder`` or
      ``directory`` column,
   3. otherwise the row position, matching the row of ``fitranges_df``.

   Optional columns ``slope_err_CC``, ``intercept_err_CC`` and ``sigma_CC`` are copied
   into ``SavedData.txt``.

``cc_fitparams_source``
   The name of a *reference measurement folder*. Its mean fitted sensitivity, calculated
   separately for each run, is used for all folders. If the reference folder already has
   a ``SavedData.txt``, its sensitivities are reused without refitting. Otherwise the
   raw curves of the folder are fitted normally first, using its own row in
   ``fitranges_df`` (it must therefore be listed there in this case).

With a fixed sensitivity the constant-compliance line is anchored at the point with the
smallest sensor position, which determines the contact point. The ``FoR_threshold`` step
is still run, but it then only changes the range that is shown and saved, not the
result.

.. _plotranges:

Plot ranges
-----------

The overview figures (see :ref:`figures`) are drawn with fixed axis ranges so that the
curves of different measurements are directly comparable. These ranges, and the units
the axes are labelled in, are bundled in a :class:`~afmPyTools.afm_plotting.PlotRanges`
object that is passed as ``plotranges`` to
:func:`~afmPyTools.afm_process.transform`,
:func:`~afmPyTools.afm_process.merge_curves` and
:func:`~afmPyTools.afm_process.smooth_mastercurve`.

Building blocks
~~~~~~~~~~~~~~~

:class:`~afmPyTools.afm_plotting.AxisRange`
   The range of one axis as ``AxisRange(min, max, step)``, where ``step`` is the distance
   between major ticks. ``AxisRange.sym(500, 200)`` is the symmetric range -500 to 500
   with step 200. Values are given in *display units* (for example nm), not in SI units.

:class:`~afmPyTools.afm_plotting.PanelRanges`
   The ranges of one panel of a plot: ``sep`` (separation), ``F`` (force) and ``FoR``
   (force divided by the effective radius).

:class:`~afmPyTools.afm_plotting.PlotUnits`
   The display units as SI factors. The defaults are

   .. list-table::
      :header-rows: 1
      :widths: 25 25 50

      * - Field
        - Default
        - Shown as
      * - ``sep``
        - ``1e-9``
        - nm
      * - ``F``
        - ``1e-9``
        - nN
      * - ``F_baseline``
        - ``1e-12``
        - pN (force on the baseline axes)
      * - ``FoR``
        - ``1e-3``
        - mN/m
      * - ``FoR_baseline``
        - ``1e-6``
        - µN/m (FoR on the baseline axes)

   The axis *labels* in the figures are fixed text (nm, nN, pN, mN/m, µN/m); only the
   numbers on the ticks follow ``PlotUnits``. If you change the units, the labels will
   no longer match.

:class:`~afmPyTools.afm_plotting.PlotRanges`
   One ``PanelRanges`` for each panel, plus the units.

The panels
~~~~~~~~~~

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - Field
     - Panel
   * - ``cc``
     - The constant-compliance panel on the left: a zoom on the contact region (small
       separations, high forces).
   * - ``bl``
     - The baseline panel at the bottom: a zoom on forces close to zero over the whole
       separation range. Its force axes use the ``*_baseline`` units.
   * - ``bl_zoom``
     - The force (and FoR) range of the baseline panel in the extra zoom plot of
       :func:`~afmPyTools.afm_process.smooth_mastercurve` (only ``F`` and ``FoR``).
   * - ``inset_lin``
     - The inset in the main panel with a linear y axis. ``F.step`` and ``FoR.step`` are
       used here.
   * - ``inset_log``
     - The inset with a logarithmic y axis (only ``min`` and ``max`` are used). If its
       ``sep`` is not set, the one of ``inset_lin`` is used.
   * - ``main``
     - *Read-only.* The main panel shows the separation range of ``bl`` and the force
       and FoR ranges of ``cc``.

Example
~~~~~~~

This is the ``plotranges`` of the quickstart:

.. code-block:: python

   from afmPyTools.afm_plotting import PlotRanges, PanelRanges, AxisRange

   plotranges = PlotRanges(
       cc=PanelRanges(sep=AxisRange.sym(1, 1)),
       bl=PanelRanges(F=AxisRange.sym(500, 200), FoR=AxisRange.sym(150, 100)),
       bl_zoom=PanelRanges(F=AxisRange.sym(250, 100), FoR=AxisRange.sym(75, 50)),
       inset_lin=PanelRanges(
           sep=AxisRange(-1, 26, 5),
           F=AxisRange(-0.5, 2.5, 0.5),
           FoR=AxisRange(-0.1, 1, 0.25),
       ),
       inset_log=PanelRanges(F=AxisRange(0.01, 100), FoR=AxisRange(0.01, 10)),
   )

With the default units the constant-compliance panel then shows separations from -1 nm to
1 nm, the baseline panel forces from -500 pN to 500 pN, and the linear inset forces from
-0.5 nN to 2.5 nN.

Automatic ranges
~~~~~~~~~~~~~~~~

Exactly three ranges can be left unset (``None``) to be chosen from the data by
:func:`~afmPyTools.afm_plotting.dynamic_plotranges`: ``bl.sep``, ``cc.F`` and ``cc.FoR``.
The choice depends on the largest separation and the largest force or FoR of the curve and
replaces the whole range (minimum, maximum and step). In the example above they are not
given, so they are chosen automatically. All other ranges must be given; a range that is
left out is drawn with a meaningless placeholder range of 1 to 2.

The thresholds of the automatic choice assume that the units are nm, nN and mN/m.

Old-style dictionaries
~~~~~~~~~~~~~~~~~~~~~~

Earlier versions of *afmPyTools* used a nested dictionary (with keys like
``"Constant compliance"`` and ``"CC_Fmax"``, in SI units). Such a dictionary is still
accepted by the three processing functions and converted with
:meth:`PlotRanges.from_dict() <afmPyTools.afm_plotting.PlotRanges.from_dict>`. Passing
``None`` or an empty dictionary gives a ``PlotRanges`` in which no range is set. That
is only useful with ``plot=Plot.none``, because apart from the three automatic ranges all
others are then drawn with the placeholder range.
