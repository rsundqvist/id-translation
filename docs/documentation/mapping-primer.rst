.. _mapping-primer:

Mapping primer
==============
Mapping matches the strings you have to the strings you need: the names in your data to translation sources, and the
placeholders in a format to the columns of a source. Both are done by the :class:`~id_translation.mapping.Mapper` class,
which uses the same procedure for :ref:`Name-to-source <Name-to-source mapping>` and :ref:`Placeholder <Placeholder
mapping>` mapping. The ``Mapper`` speaks of three things:

* **values**: What is being matched. Names in name-to-source mapping, placeholders in placeholder mapping.
* **candidates**: What values may match. Sources, or the columns of one source.
* **context**: What the match is scoped to. ``None`` for name-to-source mapping, the source for placeholder mapping.

.. seealso::
   If you haven't already, consider checking out the :ref:`translation-primer` before continuing.

There are two principal steps involved in the mapping procedure:

1. :ref:`Step 1/2: Scoring procedure` (:meth:`~.Mapper.compute_scores`), and the subsequent
2. :ref:`Step 2/2: Matching procedure` (:meth:`~.Mapper.to_directional_mapping`).

The :class:`.Translator` and :class:`.AbstractFetcher` classes use :meth:`.Mapper.apply`, which combines them.

Step 1/2: Scoring procedure
---------------------------
The ``Mapper`` first applies :ref:`Overrides and filtering`, after which the actual :ref:`Score computations` are
performed.

.. |caption| raw:: html

  <p style="text-align:right; font-style: italic;">Colours mapped by <br> spectral distance (RGB).</p>

.. figure:: ../_images/mapping.png
   :width: 220
   :align: right

   |caption|

Overrides and filtering
~~~~~~~~~~~~~~~~~~~~~~~
Overrides and filtering adhere to a strict hierarchy (the one presented below). Overrides take precedence over filters,
and runtime overrides take precedence over static overrides.

1. Runtime overrides (type: :attr:`~id_translation.mapping.types.UserOverrideFunction`); set ``score=∞`` for the chosen
   candidate, and ``score=-∞`` for others. These come from the ``override_function`` argument, e.g. of ``translate()``.

2. Static overrides (type: ``dict`` or :class:`~rics.collections.dicts.InheritedKeysDict`); set ``score=∞`` for the
   chosen candidate, and ``score=-∞`` for others. An override to ``"_"`` sets ``score=-∞`` for all, blocking the value.

3. Filtering (type: :attr:`~id_translation.mapping.types.FilterFunction`); set ``score=-∞`` for undesirable matches only.

.. hint::
   Score-based mapping trades precision for convenience. This may be undesirable, especially for fetching as this may
   incur additional costs. See the :ref:`Override-only mapping` section for details.

Score computations
~~~~~~~~~~~~~~~~~~
4. Compute value-candidate match scores (type: :attr:`~id_translation.mapping.types.ScoreFunction`). Higher is better.

5. If there are any Heuristics (type: :class:`~id_translation.mapping.HeuristicScore`), apply them in the order given:

    a. Short-circuiting (type: :attr:`~id_translation.mapping.types.FilterFunction`); reinterpret a ``FilterFunction``
       such that the returned candidates (if any) win outright (score +∞, others −∞).

    b. Aliasing (type: :attr:`~id_translation.mapping.types.AliasFunction`); try to improve ``ScoreFunction`` accuracy
       by applying heuristics to the ``(value, candidates)``-argument pairs.

    c. Finally, select the best score for each pair. Alias scores carry a small penalty per alias function before them.

The final output is a :class:`.ScoreMatrix`, which has been :meth:`converted <.ScoreMatrix.to_pandas>` to an equivalent
:class:`~pandas.DataFrame` below.

.. csv-table:: Partial mapping scores for the :ref:`dvdrental` example.
   :file: dvdrental-scores.csv
   :header-rows: 1
   :stub-columns: 1

Stars (★) mark the chosen matches. The ``'rental_date'``-value has only negative-infinity scores, since the example's
``filter_names`` filter (``regex = ".*_id$"``) removes every candidate for it.

.. hint::

   The :meth:`Translator.map_scores <id_translation.Translator.map_scores>`-method returns Name-to-source mapping scores.

Step 2/2: Matching procedure
----------------------------
Given precomputed match scores (see :ref:`Step 1/2: Scoring procedure`), make as many matches as possible given a
``Cardinality`` restriction. These may be summarized as:

* :attr:`~id_translation.mapping.Cardinality.OneToOne` = *'1:1'*: Each value and candidate may be used at most once.
* :attr:`~id_translation.mapping.Cardinality.OneToMany` = *'1:N'*: Values have exclusive ownership of matched candidate(s).
* :attr:`~id_translation.mapping.Cardinality.ManyToOne` = *'N:1'*: Ensure that as many values as possible are
  *unambiguously* mapped (i.e. to a single candidate). This is the **default** for new :class:`.Mapper` instances.
* :attr:`~id_translation.mapping.Cardinality.ManyToMany` = *'M:N'*: All matches at or above the score limit
  (``min_score``) are kept.

In theory, ``OneToMany`` and ``ManyToOne`` are equally restrictive. During mapping however, *the goal is usually to
find matches for values, not candidates*. With that in mind, the ordering above may be considered strictly decreasing
in preciseness.

Conflict resolution
~~~~~~~~~~~~~~~~~~~
When a single match out of multiple viable options must be chosen due to cardinality restrictions, matches are made
greedily, highest score first. This logic does `not` consider future matches.

>>> from id_translation.mapping import Mapper
>>> SCORES = {"v0": {"c0": 1.00, "c1": 0.95}, "v1": {"c0": 0.92, "c1": 0.00}}
>>> mapper = Mapper(
...     cardinality="1:1",
...     score_function=lambda value, candidates, _: [SCORES[value][c] for c in candidates],
... )
>>> mapper.compute_scores(["v0", "v1"], ["c0", "c1"]).to_pandas()
candidates    c0    c1
values
v0          1.00  0.95
v1          0.92  0.00
>>> mapper.apply(["v0", "v1"], ["c0", "c1"]).flatten()
{'v0': 'c0'}

Note that `v1` was left without a match, even though it could've been assigned to `c0` if the slightly weaker
matching `v0 → c1` had been chosen first.

.. note::
   The scores above are deliberately distinct. Tied scores may raise :class:`.AmbiguousScoreError` for any
   cardinality that requires a single value or candidate (e.g. `1:1` above).

.. _override-only-mapping:

Override-only mapping
---------------------
To make mapping fully manual, disable scoring and give every match as an override. Score-based mapping is a convenient
solution, especially for name-to-source mapping since the names (e.g. :attr:`pandas.DataFrame.columns`) that should be
translated have a tendency to change.

Column names in sources (e.g. SQL tables), on the other hand, tend to change a lot less. Scoring may then add an
unnecessary element of uncertainty. To ensure that mapping is done "manually", you may use the included
:func:`.score_functions.disabled`-function to disable the scoring logic.

.. note::

   Exact value-candidate matches are made without calling the score function; ``id = "id"`` overrides are not needed. To
   block a match, override the value to ``"_"``, e.g. ``title = "_"``. See :ref:`Preventing unwanted mappings`.

.. literalinclude:: override-only-fetching.toml
   :language: toml
   :caption: A conservative override-only mapping configuration for an ``SqlFetcher``.
   :linenos:

In strict mode (the default), a :class:`~id_translation.mapping.exceptions.ScoringDisabledError` is raised for any value
that reaches the score function, i.e. one that no override, exact match or :ref:`filter <overrides and filtering>` has
settled first. For name-to-source mapping, that includes columns which should not be translated at all; filter them out
or pass ``names``. In non-strict mode (``strict = false`` under ``[*.mapping.score_function.disabled]``, line 7 above),
any value that reaches the score function scores :math:`-\infty` against every candidate and is **silently discarded**,
unless ``score_function_heuristics`` are set: these wrap the score function in a
:class:`~id_translation.mapping.HeuristicScore` that still runs them, so a short-circuit may still match the value.

.. seealso::

  * The :mod:`.filter_functions` module.

Troubleshooting
---------------
Values that scoring leaves without a match are ignored by default, but the default score function,
:func:`.score_functions.disabled`, raises before that point. A fetcher given no ``mapper`` uses one that scores. If
mapping failure is not an acceptable outcome for your application, initialize the ``Mapper`` with
``on_unmapped='raise'`` to raise an error for unmapped values. A value that filters leave without candidates (only −∞
scores) is not reported.

Verbose logging
~~~~~~~~~~~~~~~
The mapper can emit per-combination mapping scores when matches are made or when values are left without a match. These
messages are gated behind :data:`~id_translation.logging.ENABLE_VERBOSE_LOGGING`; see :doc:`translation-logging` for how
to enable it.

The messages below are from a test case in a strange world where only one kind of animal (`cardinality=1:1`) is allowed
to have a specific number of legs.

.. code-block:: log
    :caption: A listing of matches that were rejected in favour of the current match.

    id_translation.mapping.Mapper: Accepted: 'dog' -> '4'; score=inf (short-circuit or
      override). This match supersedes 1 other matches:
        'cat' -> '4'; score=1.000 (superseded on candidate=4).

In the case above, `dog` was selected over `cat` because its match has an infinite score, from a short-circuit or an
override. Matches that would not have been made regardless (e.g. a score below `min_score`) are not shown.

.. code-block:: log
   :caption: Explanation of why a match was not made.

   id_translation.mapping.Mapper: Could not map value='cat'. Rejected matches:
        'cat' -> '4'; score=1.000 (superseded on candidate=4: 'dog' -> '4'; score=inf).
        'cat' -> '0'; score=0.000 < 0.9 (below threshold).
        'cat' -> '2'; score=0.000 < 0.9 (below threshold).
        'cat' -> '3'; score=0.000 < 0.9 (below threshold).

The severity of unmapped values is determined by the :attr:`.Mapper.on_unmapped` attribute. The
:data:`~id_translation.logging.ENABLE_VERBOSE_LOGGING` flag also enables detailed output from other loggers in the
`mapping` namespace.

.. code-block:: log
   :caption: Messages from the scoring procedure.

   id_translation.mapping.HeuristicScore: Heuristics scores for value='name': [
     'last_update': 0.06 -> 0.10 (+0.04), 'first_name': 0.14 -> 1.00 (+0.86),
     'email': 0.12 -> 0.12 (+0.00), 'address_id': -0.00 -> -0.00 (+0.00),
     'create_date': 0.06 -> 0.15 (+0.09), 'last_name': 0.17 -> 0.39 (+0.22),
     'store_id': -0.00 -> -0.00 (+0.00), 'active': 0.08 -> 0.08 (+0.00),
     'customer_id': -0.00 -> -0.00 (+0.00)]
   id_translation.mapping.filter_functions.filter_names: Do not translate name='return_date'; does not match
     pattern=re.compile('.*_id$', re.IGNORECASE).

The mapping procedure may emit a large amount of records in verbose mode.
