.. _dvdrental:

==========================
Sakila DVD Rental Database
==========================
This example translates a query against the `DVD Rental Sample Database`_. Click :download:`here <dvdrental.zip>`
to download.

Start the database
------------------
Using Docker, start the database by running:

.. code-block::

   docker run -p 5002:5432 --rm rsundqvist/sakila-preload:postgres

For details about this image, see https://hub.docker.com/r/rsundqvist/sakila-preload.

Query
-----
.. literalinclude:: query.sql
   :language: sql
   :linenos:

The query above will tell us who rented what and when, and from whom.

.. literalinclude:: dvdrental.py
   :start-at: # Download data to translate
   :end-at: print

.. literalinclude:: output.txt
   :caption: Randomly sampled rows from the query. The first column is the record index in the query.
   :end-before: Translator(

Configuration files
-------------------
The database has a few quirks, which are managed by configuration. See the :ref:`translator-config` page to learn
more about config files.

.. literalinclude::  translation.toml
   :caption: Translation configuration, mapping, and definition of the categories.

.. literalinclude:: sql-fetcher.toml
   :caption: Configuration for fetching SQL data.

To create a ``Translator``, pass the configuration files to :meth:`.Translator.from_config`.

.. literalinclude:: dvdrental.py
   :start-at: # Create a Translator
   :end-at: print

.. literalinclude:: output.txt
   :caption: String representation of the ``Translator``.
   :start-at: Translator(
   :end-at: ]))

Translating
-----------
Date columns should not be translated, so let's make sure.

.. literalinclude:: dvdrental.py
   :start-at: translator.map
   :lines: 1

.. literalinclude:: output.txt
   :caption: Output of :meth:`.Translator.map`.
   :start-at: {'customer_id'
   :end-at: 'staff'}

All that's left now is to translate the data.

.. literalinclude:: dvdrental.py
   :start-at: translator.translate
   :end-at: print

.. literalinclude:: output.txt
   :caption: Translated data.
   :start-after: {'customer_id'

.. _DVD Rental Sample Database:
    https://neon.com/postgresql/postgresql-getting-started/postgresql-sample-database/
