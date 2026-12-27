Installation
============

PyPI
----

Install the package:

.. code-block:: bash

   python -m pip install dash-streams

Verify the installation:

.. code-block:: python

   import dash_streams
   print(dash_streams.__version__)

Python requirements
-------------------

The package requires Python 3.10 or newer.

Optional dependencies
---------------------

Development and testing:

.. code-block:: bash

   uv sync --extra dev

Server adapters and ASGI support:

.. code-block:: bash

   uv sync --extra server

Telemetry, downloader, and ecosystem demos:

.. code-block:: bash

   uv sync --extra ecosystem --extra integration

Documentation:

.. code-block:: bash

   uv sync --extra docs

Dash Bootstrap Components and Dash Mantine Components:

.. code-block:: bash

   uv sync --extra design-systems
