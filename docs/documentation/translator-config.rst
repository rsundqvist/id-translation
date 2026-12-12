.. _translator-config:

Configuration
=============
This document describes the TOML format used by the
:meth:`Translator.from_config() <id_translation.Translator.from_config>`-method.

.. seealso::
   Adding ``id-translation`` to a codebase you already have? The :ref:`adoption guide <migration-guide>` walks through
   it end to end, including the recommended single ``create_translator()`` entry point.

.. note::
   Unqualified names are assumed to belong to an appropriate ``id_translation`` module. To specify a custom
   implementation, use ``'fully.qualified.names'`` (in quotation marks).

Functions or classes are resolved by name using :func:`rics.misc.get_by_full_name`.

Minimal configuration
---------------------
Only a fetcher is required, in this file or in one of the ``extra_fetchers``. This file, saved as ``translation.toml``:

.. code-block:: toml

   [translator]
   fmt = "{id}:{name}"

   [fetching.SqlFetcher]
   connection_string = "postgresql://localhost/db"

is loaded with ``Translator.from_config("translation.toml")``.

JSON Schemas
------------
JSON Schemas for this format are published with the documentation, for editor and CI validation:

* ``id-translation.schema.json`` for the main configuration file,
* ``id-translation-fetcher.schema.json`` for auxiliary fetcher files (``extra_fetchers``), and
* ``id-translation-metaconf.schema.json`` for ``metaconf.toml``.

Each is at ``https://id-translation.readthedocs.io/en/stable/<file>``, and at ``.../en/v<version>/<file>`` for a
release (1.3.0 and later). They check the file's structure; the arguments of fetchers, transformers, caches and
functions, and overrides, are checked loosely.

Sections
--------
The valid top-level keys are ``translator``, ``fetching``, ``unknown_ids``, and ``transform`` (the
:attr:`~.TranslatorFactory.TOP_LEVEL_KEYS`). Only the ``fetching`` section is required, though it may be left out of
the main configuration file if fetching is configured separately. Any other top-level key
will raise a :class:`~id_translation.toml.exceptions.ConfigFileError`.

A :class:`~id_translation.toml.exceptions.ConfigFileError` means that id-translation's own checks found a file invalid,
e.g. it is not valid TOML, has an unknown, misplaced or malformed key or section, or a fetcher, transformer or cache
section key names a class that cannot be imported or does not create the expected type. It is also raised when every
fetcher was discarded as optional; the logged errors say why. Anything else propagates as itself, usually with a hint
naming the file. That covers errors raised by a fetcher, transformer or mapper that the file
declares (e.g. a :class:`TypeError` for an unknown argument in its section, an :class:`ImportError` for a missing
driver, or an :class:`OSError` for a refused connection) or by the :class:`~id_translation.Translator` class (e.g. a
:class:`TypeError` for a bad ``[translator]`` argument), and an unset environment variable.
A file that cannot be read raises an :class:`OSError` as is.

Section: Translator
-------------------
.. list-table:: Section keys: ``[translator]``
   :header-rows: 1

   * - Key
     - Type
     - Description
   * - fmt
     - :class:`~id_translation.offline.Format`
     - Specify how translated IDs are displayed. Defaults to ``{id}:{name}``; use ``fmt = "{name}"`` for the label alone.
   * - enable_uuid_heuristics
     - :py:class:`bool`
     - Improves matching when :py:class:`~uuid.UUID`-like IDs are in use.

* Parameters for :attr:`Name <id_translation.types.NameType>`-to-:attr:`source <id_translation.types.SourceType>`
  mapping are specified in a ``[translator.mapping]``-subsection. See: :ref:`Subsection: Mapping` for details (no
  context).

Section: Unknown IDs
--------------------
.. list-table:: Section keys: ``[unknown_ids]``
   :header-rows: 1

   * - Key
     - Type
     - Description
     - Comments
   * - fmt
     - :class:`~id_translation.offline.Format`
     - Specify a format for untranslated IDs.
     - Can be a plain string ``fmt='Unknown'``, or ``fmt='{id}'`` to show the ID alone.

* Alternative :attr:`placeholder <id_translation.offline.Format.placeholders>`-values for unknown IDs can be declared
  in a ``[unknown_ids.overrides]``-subsection. See: :ref:`Subsection: Overrides` for details (context =
  :attr:`source <id_translation.types.SourceType>`).

.. _translator-config-fetching:

Section: Fetching
-----------------
The type of the fetcher is determined by the second-level key (:ref:`mapping <translator-config-mapping>`, :ref:`cache
<Caching>`, :ref:`transform <translator-config-transform>` and :ref:`MultiFetcher <Multiple fetchers>` reserved). For example, a
:class:`~id_translation.fetching.MemoryFetcher` would be created by adding a ``[fetching.MemoryFetcher]``-section. A
single file may only declare **one** fetcher this way; a single fetcher commonly serves many sources (e.g. one
``SqlFetcher`` across several tables); see :ref:`Multiple fetchers` below if you need to *combine* fetchers, e.g. a
``SqlFetcher`` alongside a ``MemoryFetcher``.

The :class:`~id_translation.fetching.MemoryFetcher` is handy for small, static sources. Give each source one column per
placeholder (``id`` and ``name`` at minimum):

.. code-block:: toml

   [fetching.MemoryFetcher.data.customers]
   id = [1, 2]
   name = ["Alice", "Bob"]

See :meth:`.PlaceholderTranslations.make` for the other accepted ``data`` forms. For string-keyed sources, a scalar
shorthand (``P = "Pending"``) is often handier; the :ref:`adoption guide <migration-guide>` uses it. Avoid it
for integer IDs: TOML keys are always strings, so ``101 = "Widget"`` would key the row under the string ``"101"``.

.. list-table:: Section keys: ``[fetching.<Type>]``
   :header-rows: 1

   * - Key
     - Type
     - Description
     - Comments
   * - allow_fetch_all
     - :py:class:`bool`
     - Control access to :func:`~id_translation.fetching.Fetcher.fetch_all`.
     - Some fetcher types redefine or ignore this key.
   * - selective_fetch_all
     - :py:class:`bool`
     - ``fetch_all`` skips sources that lack a required placeholder (after mapping).
     -
   * - identifiers
     - :py:class:`Sequence[str] <typing.Sequence>`
     - Hierarchical identifiers for the fetcher.
     - Based on source file if not given.
   * - optional
     - :py:class:`bool`
     - If ``True``, discard on :attr:`~id_translation.types.HasSources.sources`-resolution crash.
     - Auxiliary files only. See :ref:`Optional fetchers` for details.

The keys listed above are for the :class:`~id_translation.fetching.AbstractFetcher` class, which every fetcher created
by the default :attr:`~id_translation.toml.TranslatorFactory.FETCHER_FACTORY` inherits. Additional parameters vary based
on the chosen implementation. See the :mod:`id_translation.fetching` module for choices.

The ``AbstractFetcher`` uses a :class:`~id_translation.mapping.Mapper` to bind actual
:attr:`placeholder <id_translation.types.HasSources.placeholders>` names in
:attr:`~id_translation.types.HasSources.sources` to desired
:attr:`placeholder names <id_translation.offline.Format.placeholders>` requested by the calling ``Translator`` instance.
See: :ref:`Subsection: Mapping` for details. For all mapping operations performed by the ``AbstractFetcher``, context =
:attr:`source <id_translation.types.SourceType>`.

.. hint::

   Custom fetchers may be initialized by using sections with fully qualified type names in single quotation marks. For
   example, a ``[fetching.'my.library.SuperFetcher']``-section would import and initialize a ``SuperFetcher`` from the
   ``my.library`` module.

   Under the hood, this will call :func:`~rics.misc.get_by_full_name` using ``name="my.library.SuperFetcher"``. With
   the default :attr:`~id_translation.toml.TranslatorFactory.FETCHER_FACTORY`, it must create an
   :class:`~id_translation.fetching.AbstractFetcher`, accepting the keyword arguments of
   :class:`~id_translation.fetching.AbstractFetcherParams` and passing them on. To use another kind of
   :class:`~id_translation.fetching.Fetcher`, set ``FETCHER_FACTORY`` to a function that creates it.

Multiple fetchers
~~~~~~~~~~~~~~~~~
Complex applications may require multiple fetchers. These may be specified in auxiliary config files, one fetcher per
file. These files may only contain a ``fetching`` section, including its
:ref:`[fetching.transform] <translator-config-transform>` subsections. A file's ``[fetching.mapping]`` and
``[fetching.cache]`` apply only to the fetcher declared in that file. If multiple fetchers are defined, a
:class:`~id_translation.fetching.MultiFetcher` is created. Fetchers defined this way are **hierarchical**. The input
order determines rank: when several fetchers claim a :attr:`source <id_translation.types.HasSources.sources>`, the
highest-ranked one serves it if ``on_source_conflict`` is ``'warn'`` or ``'ignore'``. The default, ``'raise'``, rejects
the configuration when sources are discovered. For example, for a ``Translator`` created by running

>>> from id_translation import Translator
>>> extra_fetchers=["primary-fetcher.toml", "secondary-fetcher.toml"]
>>> Translator.from_config("translation.toml", extra_fetchers=extra_fetchers)

a source claimed by several fetchers is served by the one in `translation.toml` (if there is one), then
`primary-fetcher.toml` and finally `secondary-fetcher.toml`, in that order of preference, when conflicts are allowed.

.. list-table:: Section keys: ``[fetching.MultiFetcher]`` (main config only)
   :header-rows: 1

   * - Key
     - Type
     - Description
   * - max_workers
     - ``int``
     - Maximum number of individual child fetchers to call in parallel.
   * - on_source_conflict
     - `raise | warn | ignore`
     - Action for disputes during :meth:`source discovery <.Fetcher.initialize_sources>`.
   * - fetcher_discarded_log_level
     - ``int | str``
     - Log level used when an :attr:`~.Fetcher.optional` fetcher is discarded, e.g. because
       :meth:`source discovery <.Fetcher.initialize_sources>` failed or higher-ranked fetchers serve all its sources.

.. _optional-fetchers:

Optional fetchers
~~~~~~~~~~~~~~~~~
:meth:`Optional <.Fetcher.optional>` fetchers are allowed to raise when :meth:`.Fetcher.initialize_sources` is called,
for example because a database is down. Configuration errors and broken implementations (a
:class:`~id_translation.mapping.exceptions.MappingError`,
:class:`~id_translation.fetching.exceptions.DuplicateSourceError` or
:class:`~id_translation.fetching.exceptions.ImplementationError`, a source missing a required placeholder, such as an ID
column, or an override naming a column the source lacks) still raise.
Only fetchers in auxiliary files may be optional; a fetcher in the main file with ``optional = true`` raises.
Fetchers should **not** raise when imported or initialized. To suppress init errors (e.g. :class:`ModuleNotFoundError`),
the config file must specify ``optional = true`` in the class init args:

.. code-block:: toml

   [fetching."my_module.MyFetcher"]
   optional = true

The :envvar:`ID_TRANSLATION_SUPPRESS_OPTIONAL_FETCHER_INIT_ERRORS` variable must also be ``true``. The
:class:`~id_translation.toml.TranslatorFactory` will always use the ``ERROR`` level for fetchers that are discarded this
way.

.. warning::

   Using ``ID_TRANSLATION_SUPPRESS_OPTIONAL_FETCHER_INIT_ERRORS=true`` can and often will hide configuration errors
   (e.g. misspelled argument names) or broken packages.

A fetcher takes its :ref:`[fetching.transform]-sections <translator-config-transform>` with it whenever it is
discarded.

.. note::

   ``optional = true`` covers an unavailable *data source*, not an unreadable file: the file must parse, and its
   sections are still checked, including the shape of its ``[fetching.transform]``-section. Its transformers are only
   built if the fetcher constructs, so a discarded fetcher takes them with it even if they could not be imported.

Caching
~~~~~~~
A fetcher can have one :class:`.CacheAccess`, declared in the same file as the fetcher by a
``[fetching.cache.'<type>']`` section. Like fetchers and transformers, the section is keyed by the fully qualified type
name, and its keys are passed to the constructor as-is:

.. code-block:: toml

   [fetching.SqlFetcher]
   connection_string = "postgresql://localhost/db"

   [fetching.cache.'my.library.MyCacheAccess']
   ttl = 3600  # Cache timeout in seconds

This is equivalent to ``SqlFetcher(connection_string=..., cache_access=MyCacheAccess(ttl=3600))``.

.. _choosing-a-cache:

Choosing a caching strategy
^^^^^^^^^^^^^^^^^^^^^^^^^^^
Before implementing a :class:`.CacheAccess`, check whether a simpler built-in mechanism already fits. All three avoid
re-fetching translation data; they differ in scope, lifetime, and storage.

.. list-table::
   :header-rows: 1

   * - Mechanism
     - Scope
     - Lifetime
     - Storage
     - Use when
   * - :meth:`~.Translator.go_offline`
     - Whole :class:`.Translator`
     - In-process; discards the fetcher
     - Memory
     - Required IDs are known in advance.
   * - :meth:`~.Translator.go_offline` with `path`, then :meth:`~.Translator.restore`
     - Whole :class:`.Translator`
     - Cross-process; until it is replaced
     - Disk (:mod:`pickle`)
     - The cache should be shared or reused between processes.
   * - :class:`.CacheAccess`
     - Per source
     - User-defined
     - User-defined
     - You need per-source control, or want to avoid the others' trade-offs.


Implementing ``CacheAccess``
^^^^^^^^^^^^^^^^^^^^^^^^^^^^
This library does not provide any ``CacheAccess`` implementations.

Instead, users may implement the :class:`.CacheAccess` interface to define their own caching logic. The
:class:`.AbstractFetcher` will then call :meth:`.CacheAccess.load` and :meth:`.CacheAccess.store` when appropriate.

.. seealso::

   The :ref:`on-disk <caching_example>` and :ref:`in-memory <in_memory_caching_example>` ``CacheAccess`` examples.


.. _translator-config-mapping:

Subsection: Mapping
-------------------
Mapping binds names to sources in ``[translator.mapping]``, and placeholders to source columns in
``[fetching.mapping]``; ``*`` below stands for either. The :ref:`mapping-primer` explains the procedure and the terms it
uses (values, candidates and context).

.. list-table:: Section keys: ``[*.mapping]``
   :header-rows: 1

   * - Key
     - Type
     - Description
     - Comments
   * - score_function
     - :attr:`~id_translation.mapping.types.ScoreFunction`
     - Compute value/candidate-likeness
     - See built-in :mod:`~id_translation.mapping.score_functions`.
   * - min_score
     - :py:class:`float`
     - Minimum score for a match.
     - Default ``0.90``.
   * - on_unmapped
     - `raise | warn | ignore`
     - Handle unmatched values.
     -
   * - on_unknown_user_override
     - `raise | warn`
     - Handle an override function returning an unknown candidate.
     -
   * - cardinality
     - :class:`~id_translation.mapping.Cardinality`
     - Determine how many candidates to map a single value to.
     - E.g. `'1:1'` or `'N:1'`.

* External functions may be used by putting fully qualified names in single quotation marks. Names which do not contain
  any dot characters (``'.'``) are assumed to refer to functions in the appropriate ``id_translation.mapping`` submodule.
* ``[translator.mapping]`` has scoring disabled unless ``score_function`` is set (see :ref:`override-only-mapping`), and
  :ref:`heuristics <translator-config-heuristics>` there require one. ``[fetching.mapping]`` starts from the fetcher's
  default scoring, and heuristics given without a ``score_function`` add to it.

Filter functions
~~~~~~~~~~~~~~~~
Filters are given in ``[[*.mapping.filter_functions]]`` **list**-subsections. These may be used to remove undesirable
matches, for example SQL tables which should not be used or a ``DataFrame`` column that should not be translated.
Filters also apply to names given as a string or list (``names=["a", "b"]``): one that is filtered out raises
:class:`~id_translation.mapping.exceptions.UnmappedExplicitNamesError`. A dict, ``names={name: source}``, bypasses them.

.. list-table:: Section keys: ``[[*.mapping.filter_functions]]``
   :header-rows: 1

   * - Key
     - Type
     - Description
     - Comments
   * - function
     - :py:class:`str`
     - Function name.
     - See built-in :mod:`~id_translation.mapping.filter_functions`.

.. note::

   Additional keys depend on the chosen function implementation.

As an example, the next snippet ensures that only names ending with an ``'_id'``-suffix will be translated by using a
:func:`~id_translation.mapping.filter_functions.filter_names`-filter.

.. code-block:: toml

    [[translator.mapping.filter_functions]]
    function = "filter_names"
    regex = ".*_id$"
    remove = false  # The default.

A name that passes the filter must still match a source by override or by name (see above).

Score function
~~~~~~~~~~~~~~
Some score functions (:attr:`~id_translation.mapping.types.ScoreFunction`) take additional keyword arguments, given in a
``[*.mapping.score_function.<name>]``-subsection instead of the ``score_function`` key. At most one may be given:

.. code-block:: toml
   :caption: Arguments for the :func:`~id_translation.mapping.score_functions.modified_hamming` scorer.

   [translator.mapping.score_function.modified_hamming]
   add_length_ratio_term = false

See :mod:`id_translation.mapping.score_functions` for options.

.. _translator-config-heuristics:

Score function heuristics
~~~~~~~~~~~~~~~~~~~~~~~~~
Heuristics may be used to aid an underlying `score_function` to make more difficult matches. There are two types of
heuristic functions: alias functions (:attr:`~id_translation.mapping.types.AliasFunction`), and short-circuiting
functions such as :func:`~id_translation.mapping.heuristic_functions.short_circuit`, which are filter functions whose
returned candidates win outright (score +∞, others −∞); the score function still runs first.

Heuristics are given in ``[[*.mapping.score_function_heuristics]]`` **list**-subsections (note the double brackets) and
are applied in the order in which they are given by the :class:`~id_translation.mapping.HeuristicScore` wrapper
class.

.. list-table:: Section keys: ``[[*.mapping.score_function_heuristics]]``
   :header-rows: 1

   * - Key
     - Type
     - Description
     - Comments
   * - function
     - :py:class:`str`
     - Function name.
     - See built-in :mod:`~id_translation.mapping.heuristic_functions`.
   * - mutate
     - :py:class:`bool`
     - Keep changes made by `function`.
     - Disabled by default.

.. note::

   Additional keys depend on the chosen function implementation.

As an example, the next snippet lets us match table columns such as `animal_id` to the `id` placeholder by using a
:func:`~id_translation.mapping.heuristic_functions.value_fstring_alias` heuristic.

.. code-block:: toml

    [[fetching.mapping.score_function_heuristics]]
    function = "value_fstring_alias"
    fstring = "{context}_{value}"

.. hint::

   For difficult matches, consider using :ref:`overrides <Subsection: Overrides>` instead of match scores.

Subsection: Overrides
---------------------
Overrides pin a mapping by hand, bypassing scoring: a name to a source in ``[translator.mapping.overrides]``, or a
placeholder to a column in ``[fetching.mapping.overrides]``.

.. code-block:: toml

   [translator.mapping.overrides]       # name -> source
   created_by = "staff"

   [fetching.mapping.overrides.staff]   # placeholder -> column, for the 'staff' source only
   id = "staff_id"

Overrides are implemented by the :class:`~rics.collections.dicts.InheritedKeysDict` class. Top-level items in a
``[*.overrides]``-section are shared, while a ``[*.overrides.<context-name>]`` subsection holds context-specific items.

.. note::

   The type of ``context`` is determined by the class that owns the overrides. For fetchers, it is the source: each
   source has its own columns, so placeholder overrides may differ per source. The ``Translator`` has no context,
   since a name is matched against every source at once; its overrides must be top-level, and a subsection raises
   :class:`~id_translation.toml.exceptions.ConfigFileError`.

The same structure supplies placeholder values for unknown IDs. This next snippet is from :doc:`another example
<examples/notebooks/sql-translation/SqlFetcher>`. For unknown IDs, the `name` placeholder is set to `'Name
unknown'` for the `'name_basics'` source and `'Title unknown'` for the `'title_basics'` source. Both inherit the `from`
and `to` placeholders, which are set to `'?'`.

.. code-block:: toml

    [unknown_ids.overrides]
    from = "?"
    to = "?"

    [unknown_ids.overrides.name_basics]
    name = "Name unknown"
    [unknown_ids.overrides.title_basics]
    name = "Title unknown"

.. warning::

   Overrides have no fixed keys, and the keys are not validated, so errors may be silent. The
   :attr:`mapping process <id_translation.mapping.Mapper.apply>` provides detailed information in debug mode, which may
   be used to discover issues.

.. hint::

   Overrides may also be used to `prevent` mapping certain values: override them to ``"_"``.

Preventing unwanted mappings
~~~~~~~~~~~~~~~~~~~~~~~~~~~~
For example, assume that a SQL source table called `title_basics` has two columns, `title` and `name`, with
identical contents. We would like to use a format ``'[{title}. ]{name}'`` to output translations such as
`'Mr. Astaire'`. To avoid output such as `'Top Hat. Top Hat'` for movies, we may add

.. code-block:: toml

  [fetching.mapping.overrides.title_basics]
  title = "_"

to the fetcher configuration.

An override to ``"_"`` blocks the match, so the fetcher does not fetch `title` for the `title_basics` source (TOML `does
not have <https://github.com/toml-lang/toml/issues/30>`__ a ``null``-type). The ``id`` cannot be blocked:
:meth:`~.Fetcher.initialize_sources` raises. Other required placeholders cannot be blocked either: translating raises,
and :meth:`~.Fetcher.fetch_all` skips the source when ``selective_fetch_all=True`` (the default).

.. _translator-config-transform:

Section: Transformations
------------------------
For more information about transformer behavior, chaining, and programmatic registration, please refer to the
:ref:`transformation-primer` page.

Transformers are declared in one of two scopes. Subsection keys are passed directly to the ``__init__``-method of the
chosen transformer type.

* ``[fetching.transform.'<source>'.'<transformer-type>']`` belongs to the fetcher declared in the same file, main or
  auxiliary. It applies only to sources that fetcher serves, so it goes with the fetcher when that fetcher is discarded
  or loses a source conflict. A section for a source the fetcher never discovers is dropped with a warning.
* ``[transform.'<source>'.'<transformer-type>']`` is allowed in the main file only. It belongs to the ``Translator``
  and may transform any source. In an auxiliary file, it raises.

For example, to configure a :class:`.BitmaskTransformer` for a ``permissions`` source, add a section on the form
``[transform.'<source>'.BitmaskTransformer]`` to the main configuration file. The ``overrides`` are a list of
tables because TOML keys must be strings:

.. code-block:: toml

   [transform.permissions.BitmaskTransformer]
   joiner = " AND "
   overrides = [
       { id = 0, override = "NOT_SET" },
       { id = 0b1000, override = "OVERFLOW" },
   ]

.. hint::

   Custom transformers may be initialized by using sections with fully qualified type names. For example, a
   ``[transform.'<source>'.'my.library.SuperTransformer']``-section would import and initialize a ``SuperTransformer``
   from the ``my.library`` module.

For one `source`, transformers are :ref:`chained <transformation-primer-chaining>` in this order: those the fetcher
provides, then its ``[fetching.transform]`` section, then the main file's ``[transform]`` section.

Sections are keyed by type, so a transformer type may appear at most once per section. To chain two of the same type,
use both scopes, or :ref:`register them in code <transformation-primer>`.

Meta configuration
------------------
The ``metaconf.toml``-file must be placed next to the main TOML configuration file, and determines how other files are
processed by the factory. See :class:`~id_translation.toml.meta.Metaconf` for internal representation.

You rarely need this file: environment-variable interpolation (``${VAR}`` / ``${VAR:default}``) is **on by default**.
Add a ``metaconf.toml`` only to *change* that default. See :class:`.ConfigMetadata` for details.

Interpolation replaces ``${VAR}`` in the text of the file before it is parsed, so the value becomes part of the TOML.
Put interpolated strings in single quotes, which TOML reads literally:

.. code-block:: toml

   read_path_format = '${DATA_DIR}/{}.csv'

In double quotes, a backslash or double quote in the value is read as TOML syntax: ``C:\temp\new`` would become a tab
and a newline, and ``C:\data`` fails to parse. Outside quotes, the value is parsed as TOML, so
``return_all = ${RETURN_ALL:false}`` gives a boolean. Comments are interpolated too, so an unset variable that only a
comment mentions still raises.

.. list-table:: The ``metaconf.toml`` file format.
   :header-rows: 1
   :widths: 20 20 60

   * - Top-level section
     - Type
     - Description
   * - ``[env]``
     - :class:`~id_translation.toml.meta.EnvConf`
     - Control environment-variable interpolation; ``${VAR}`` or ``${VAR:default}``. Keys: ``allow_interpolation``
       (default ``true``), ``allow_blank`` (default ``false``: raise if a variable resolves to an empty string, as
       ``${VAR:}`` does when ``VAR`` is unset), and ``allow_nested`` (default ``false``).
   * - ``[equivalence]``
     - :class:`~id_translation.toml.meta.EquivalenceConf`
     - Determines how equivalence between configuration files is determined. See :class:`.ConfigMetadata`.

The ``metaconf.toml``-file is read as-is, without any preprocessing.

Custom TOML initialization
--------------------------
All TOML configuration is interpreted by the :class:`.TranslatorFactory` class. To customize how different components
are created, set the all-caps factory attributes to plain functions on a subclass, or on the class itself. An instance
attribute is ignored. For example, you may overwrite the :attr:`.TranslatorFactory.FETCHER_FACTORY` attribute with your
own implementation to customize how fetcher instances are created. Likewise, set
:attr:`.TranslatorFactory.MAPPER_FACTORY` to use custom :class:`.Mapper` implementations.

If your use case is not covered, consider opening an issue in the repository: https://github.com/rsundqvist/id-translation/issues
