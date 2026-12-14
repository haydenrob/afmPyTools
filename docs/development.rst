Development
===========

The code is on `GitHub <https://github.com/haydenrob/afmPyTools>`_. Please open an issue for
bugs or feature requests. We welcome contributions on GitHub. 

Tests and code style
--------------------

The continuous integration (``.github/workflows/tests.yml``) runs two checks on every push
and pull request:

.. code-block:: bash

   black --check -l80 afmPyTools
   pytest --nbmake ./demos/evaluation.ipynb


Docstrings
----------

The API reference (:doc:`api`) is generated from the docstrings, which use the numpy style
(``Parameters``, ``Returns``, ...). When you change what a function does or its arguments,
update its docstring as well; the main functions describe their behaviour, side effects
and edge cases in detail.

.. _license:

License
-------

*afmPyTools* is released under the BSD 3-Clause License:

.. literalinclude:: ../LICENSE
   :language: none
