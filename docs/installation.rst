.. _installation_section:

Installation
============

*afmPyTools* is not currently a pip-installable package. To get started, clone the repository and make the folder that contains the
``afmPyTools`` directory importable, for example with

.. code-block:: python

   import sys
   sys.path.insert(0, "/path/to/afmPyTools")  # the repository root

or by working from the repository root. The example notebooks in ``demos/`` use
``sys.path.append('../')`` for the same purpose.

Requirements
------------

* Python 3.11 (the version used by the continuous integration).
* ``numpy``, ``pandas``, ``scipy`` and ``matplotlib``.
* The ``igor`` package (``pip install igor``) to read ``.ibw`` files. It is imported
  when the processing module is imported, so it is required even if you only use
  other parts of the package.
* ``tkinter`` is *optional*. It is only used for the dialog that asks where to split
  a curve with several peaks (see :ref:`split_step`). Without it, or without a
  display, a message is printed and the last peak is used. It is part of most Python
  installations and is included with conda.

.. important::

   ``igor`` uses ``np.complex``, which was removed in NumPy 1.24. Importing it with a
   newer NumPy fails with ``AttributeError: module 'numpy' has no attribute
   'complex'``. **Use NumPy < 1.24**; the continuous integration pins
   ``numpy==1.23.5``.

Example environment
-------------------

.. code-block:: bash

   conda create -n afm python=3.11
   conda activate afm
   pip install numpy==1.23.5 pandas scipy matplotlib igor jupyter

To check the installation, run the following from the repository root; it should
print nothing and raise no error:

.. code-block:: bash

   python -c "import afmPyTools.afm_process"

The notebook ``demos/evaluation.ipynb`` runs the complete pipeline on the example
data and doubles as the test of the package (see :doc:`development`).
