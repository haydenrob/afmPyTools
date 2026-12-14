.. _quickstart:

Quickstart
==========

This page runs the complete pipeline on the example data that comes with the
repository (``demos/test_dataset/example1``, ten force curves). Make sure
*afmPyTools* is importable (see :doc:`installation`).

Organise your data
------------------

Each measurement lives in its own folder below a common ``main_path`` and contains the raw
``.ibw`` files directly; the example data in ``demos/test_dataset/example1`` follows this
layout. The file names must end with an ID that is unique within the folder
(``<name>_<id>.ibw``). The layout and the requirements are described in
:ref:`input_data`.

The script
----------

The following script runs the four steps in order. It is the file
``docs/examples/quickstart.py`` and was run as shown against the example data.
Adjust ``sys.path`` to the location of your clone.

.. literalinclude:: examples/quickstart.py
   :language: python
   :linenos:

What you have to provide
------------------------

``main_path``
   The folder that contains the measurement folders.

``TrOrRe``
   The runs to process: ``"trace"`` (approach), ``"retrace"`` (retraction) or both.

``k`` and ``R_eff``
   The spring constant ``k`` of the cantilever in N/m and the effective radius ``R_eff`` in m.
   The force is calculated as ``k`` times the deflection, and *FoR* is the force
   divided by ``R_eff`` (see :doc:`methods`, where ``R_eff`` is described as the Derjaguin-approximation effective radius).

``fitranges_df``
   One row per measurement folder: its name, followed by the fit ranges (see
   :ref:`fitranges`). A good value is usually found by running the transformation,
   looking at the fit regions in the figures and adjusting.

``plotranges``
   The axis ranges of the figures (see :ref:`plotranges`).

The remaining arguments choose what is plotted (``plot``), how it is thinned and sized
(``nth``, ``singleplot_width``, ``ncols``) and whether the figures are saved
(``save``). They are documented in the :doc:`api`.

Work step by step
-----------------

Because every step reads the files of the previous one, you do not need to run the
whole script every time. A typical session is:

1. Run :func:`~afmPyTools.afm_process.split_approach_retract` once.
2. Run :func:`~afmPyTools.afm_process.transform`, look at the figures, adjust the fit
   ranges in ``fitranges_df`` and ``FoR_threshold`` and repeat until the red fit
   regions lie where they should.
3. Run :func:`~afmPyTools.afm_process.merge_curves` and check which curves were
   excluded (``wavelist.txt`` and the grey curves in the figure).
4. Run :func:`~afmPyTools.afm_process.smooth_mastercurve` and choose ``sigma``.

Re-running a step overwrites its previous output.

.. _example_notebook:

Example notebook
----------------

.. _evaluation notebook: https://github.com/haydenrob/afmPyTools/blob/main/demos/evaluation.ipynb
.. _example data: https://github.com/haydenrob/afmPyTools/tree/main/demos/test_dataset

The `evaluation notebook`_ (``demos/evaluation.ipynb``) is an interactive version of this
workflow. It runs the whole pipeline (split, transform, merge, smooth) on the `example data`_
in ``demos/test_dataset/example1`` (ten force curves), and every parameter is explained in a
comment. This notebook is also what the automated test runs (see :doc:`development`).

Run the notebook from the ``demos`` folder: the data path ``test_dataset`` is relative, and
the first cell adds the repository root to ``sys.path``. The notebook writes its results into
the ``txt`` folders of the data, so run it on a copy if you want to keep the checked-in
example results unchanged.
