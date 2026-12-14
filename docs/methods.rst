Methods
=======

This page describes what each step does, in the order in which they are run. For the
arguments of the functions see the :doc:`api`; for the files that are read and written
see :ref:`output_files`.

Conventions
-----------

All data are in SI units: deflection in V, sensor position and separation in m, force in
N, sensitivity in V/m, spring constant :math:`k` in N/m and effective radius
:math:`R_\mathrm{eff}` in m.

**FoR** is the force divided by the effective radius, :math:`F / R_\mathrm{eff}`, in
N/m. It is calculated and plotted next to the force because it makes curves measured
with different tip radii comparable. The figures show nm, nN, mN/m and so on (see
:ref:`plotranges`).

The effective radius :math:`R_\mathrm{eff}` is the radius of the tip–sample contact
obtained with the Derjaguin approximation, which relates the interaction of a sphere with
a flat surface to that of two curved surfaces [1]_.

Trace and retrace are processed independently: every step is run once per measurement
folder and once per run in ``TrOrRe``.

.. _split_step:

1. Split approach and retraction
--------------------------------

:func:`~afmPyTools.afm_process.split_approach_retract` reads every ``.ibw`` file of a
measurement folder. The deflection stored in the file is deflection times the
``InvOLS`` that was set during the measurement; the function divides by the ``InvOLS``
from the file's notes to get volts again.

The turning point between approach and retraction is the maximum of the deflection. It
is found with :func:`scipy.signal.find_peaks`, which looks for peaks that are at least
90 % of the way up the deflection range and have a prominence of at least 50 % of the
range:

* **No peak:** the data are split in the middle and an inspection plot is shown.
* **One peak:** the data are split there.
* **Several peaks of exactly equal height within 100 points of each other:** the last
  one is used.
* **Any other case with several peaks:** an inspection plot is shown and a dialog asks
  whether to split at the first peak, at the last peak or exactly in the middle. If
  ``tkinter`` is not installed or no display is available, the last peak is used and
  a message is printed.

The approach consists of the points up to and including the split; the retraction has
at most as many points as the approach minus one. Both are sorted by sensor position and
the sign of the sensor position is flipped, to follow the earlier Igor-based processing
of this workflow. Only deflection (V) and sensor position are saved, to
``txt/trace/TRACE_<name>_RAW.txt`` and ``txt/retrace/RETRACE_<name>_RAW.txt``.

With ``feedback=Feedback.OPEN`` or ``Feedback.CLOSED`` the ``ForceMode`` entry of the
file's notes is compared with the requested feedback loop and the files that do not
match are listed in a warning (they are still processed). ``Feedback.NONE`` checks
nothing.

Files that raise an error (for example because ``InvOLS`` is missing from the notes) are
reported and skipped; the other files are processed.

.. _transform_step:

2. Transform to force vs. separation
------------------------------------

:func:`~afmPyTools.afm_process.transform` converts every raw curve. After sorting,
point 0 of a curve is the point of highest force (in contact) and the last point is far
from the surface. The fit ranges (see :ref:`fitranges`) are fractions of the number of
points of the curve.

1. **Baseline.** A straight line is fitted to the deflection :math:`V` as a function of
   the sensor position :math:`z` in the baseline range and subtracted from the whole
   curve, giving :math:`V_\mathrm{corr}`.
2. **Constant compliance.** A straight line :math:`V_\mathrm{corr} = s\,z + b` is fitted
   in the constant-compliance range, where tip and sample are in hard contact and the
   deflection follows the sensor position one to one. Its slope :math:`s` is the
   sensitivity in V/m and its zero crossing :math:`z_0 = -b / s` is the contact point.
3. **Conversion.** The deflection in m is :math:`d = -V_\mathrm{corr} / s`, the
   separation is :math:`h = z - z_0 + d`, the force is :math:`F = k\,d` and
   :math:`\mathrm{FoR} = F / R_\mathrm{eff}`.
4. **Refit.** The end of the constant-compliance range is moved to the point where FoR
   is closest to ``FoR_threshold`` and steps 2 and 3 are repeated. The threshold
   therefore defines the force above which the tip is assumed to be in hard contact, and
   the initial range from ``fitranges_df`` only determines the first fit.

Instead of being fitted, the sensitivity can be fixed to a value for all curves (see
:ref:`fixed_sensitivity`).

For every curve the function saves separation, force and FoR to
``Force_vs_Separation<id>.txt`` and collects the fit results and the fit ranges that were
actually used in ``SavedData.txt`` and ``fitranges.txt`` (see :ref:`output_files`). Curves for
which a fit fails, because a range contains fewer than two points, are skipped. Their
rows in ``SavedData.txt`` are filled with NaN. Old ``Force_vs_Separation*.txt`` files of
the run are deleted before the new ones are written.

``FoR_threshold`` can be a single number or a list with one value per row of
``fitranges_df``.

3. Merge into a master curve
----------------------------

:func:`~afmPyTools.afm_process.merge_curves` combines the transformed curves of a run.

The mechanical coupling between force and separation must be kept, so the curves are not
merged in separation but in the sensor coordinate relative to the contact point,
:math:`z - z_0 = h - F / k`. All points of all curves are concatenated and sorted by
this coordinate, and the sorted data are converted back to separation. Nothing is
averaged: the master curve contains every point of every merged curve.

With ``auto_pick=True``, curves with poor fits are excluded first. For the residual
standard deviation of the constant-compliance fit and that of the baseline fit, the mean
and standard deviation over all curves are calculated. A curve is kept only if both of
its values are within ``multiples`` standard deviations of the mean. Curves whose fits
failed are excluded as well. A smaller ``multiples`` excludes more curves. With
``auto_pick=False`` all curves that have a transformed file are merged.

The master curve is saved as ``separationMaster.txt``, ``forceMaster.txt`` and
``forceMaster_FoR.txt``. ``wavelist.txt`` lists the curves that were actually merged.
The function prints how many of the curves were merged.

4. Smooth
---------

:func:`~afmPyTools.afm_process.smooth_mastercurve` smooths the force and the FoR of the
master curve with a Gaussian filter (:func:`scipy.ndimage.gaussian_filter1d`, edge
handling ``"nearest"``) along the sorted master curve. ``sigma`` is the standard
deviation of the kernel in data points, so its effect depends on how many points the
master curve has; ``0`` disables smoothing.

The sensor coordinate :math:`z - z_0` is not smoothed. The separation of the smoothed
curve is calculated from it and the smoothed force, :math:`h = (z - z_0) + F_\mathrm{smth} / k`,
so that force and separation keep their mechanical coupling. The results are saved as
``separationMaster_smth.txt``, ``forceMaster_smth.txt`` and ``forceMaster_smth_FoR.txt``.

With ``plot_trace_retrace_overlay=True`` (and both runs in ``TrOrRe``) an additional
figure overlays the smoothed trace and retrace of each measurement.

If the master curve files or ``fitranges.txt`` of a run are missing, a message is printed
and that run is skipped.

References
----------

.. [1] B. V. Derjaguin, "Untersuchungen über die Reibung und Adhäsion, IV. Theorie des
   Anhaftens kleiner Teilchen", *Kolloid-Zeitschrift* **69**, 155–164 (1934).
   `doi:10.1007/BF01433225 <https://doi.org/10.1007/BF01433225>`_.
