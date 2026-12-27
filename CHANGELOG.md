# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Set `ID_TRANSLATION_SKIP_FETCH=true` to make online `translate()` calls use `default_fmt` for every mapped ID
  without fetching translations.

## [1.5.0] - 2026-11-07

### Added
- Python `3.15` support.
- `PandasFetcher(return_all=...)`, and readers derived for Excel, ORC, `.pq`, `.arrow` and `.ndjson`.
- The `AbstractFetcher.config_file` property (TOML source).
- `logging.enable_verbose_debug_messages()` returns an `UndoLogging`, which also undoes a call made without `with`.
- `types.ExplicitNames`, the type of a `names` argument that may also be a `{name: source}` mapping; any `Mapping` is accepted.
- `load_persistent_instance(max_age=<int>)`, a number of seconds.
- `ConfigurationChangedError.cache_dir`, and a hint to recreate the cache.
- `dio.exceptions.RegistryReentryError`, raised when an entrypoint module uses the IO registry at import.

### Deprecated
Each emits a `FutureWarning`.
- Omitting `return_all` (`MemoryFetcher`, `PandasFetcher`) or `enable_uuid_heuristics` (`TranslationMap`, `MagicDict`,
  `FormatApplier.apply`): the defaults change from `True` to `False` in 2.0.
- The `[translator]` keys `default_fmt`, `default_fmt_placeholders` and `transformers`, a fetcher's `mapper` and
  `cache_access` keys, and `score_function_kwargs` under `[*.mapping]`, which 2.0 rejects.
- A `FETCHER_FACTORY` set on a `TranslatorFactory` instance, and overriding `AbstractFetcher.default_mapper_kwargs()` or
  `default_score_function()`, which 2.0 ignores.
- A `FETCHER_FACTORY` that is called with the `TranslatorFactory` first; 2.0 calls it as a plain function.
- Deriving `PandasFetcher`'s `read_function` from a known suffix that is not a suffix of the file name, e.g.
  `'data.csv/{}'` or `'export.parquet_{}'`, which 2.0 rejects.
- Deriving `PandasFetcher`'s `read_function` from a URL's path where its query or fragment makes 2.0 derive another
  reader or raise, e.g. `'https://host/{}.csv?raw=1'`.

### Fixed
- Translation:
  * Missing values in `dask` (`NaN`), `polars` and `pyarrow` (null, `NaN`; in a polars `Object` column also `pd.NA`)
    were counted by `max_fails`, and could be fetched.
  * `PolarsIO(fast=True)` did not translate an `Object` column.
  * A `pandas` object or `str` column that mixed IDs with missing values raised `TypeError` under pandas 3. Under
    pandas 2, `None` was fetched as the ID `'None'`, and `int` IDs in the column no longer matched.
  * In-place translation of an object `Series` failed every ID under pandas 2, and in-place `pandas` and `polars`
    translation changed the process-wide warnings filters.
  * Verification (`max_fails`, `DEBUG` logging) crashed on IDs with braces, and counted correct UUID-like reverse
    translations as failed.
  * Mapped names without IDs (e.g. an all-null column) returned the input itself, not a copy, and left
    `translated_names()` unchanged online; offline, an empty or all-missing `pandas` Series raised.
  * A `DataFrame` with `MultiIndex` columns raised `KeyError` for any column that was not translated, and a sequence
    that repeated a name kept only the last element's IDs.
  * An integration that called `register()` at import hung the process; it now raises `RegistryReentryError`.
  * `Translator.restore()` raised `TypeError` for a subclass's snapshot, a non-`dict` `Mapping` as inline data raised
    `TypeError`, and an offline `copy()` lost the snapshot's `fmt` and names.
  * `extract_names()` ran source discovery, so a fetcher that was down made it raise.
  * Inline `{id: name}` data with e.g. numpy `int` IDs was read as columns.
  * Verification log records with numpy `bool` sample IDs were not JSON serializable.
  * `TranslationHelper.apply()` raised `ValueError` before any translation, e.g. with `ID_TRANSLATION_DISABLED`.
- Mapping:
  * `Mapper` wrote `task_id` into the caller's kwargs dicts.
  * `smurf_columns` returned a mixed-case column lowercased, so it never matched.
- Fetching:
  * `PandasFetcher` read `.jsonl` without `lines=True`, derived `read_function` from a directory name even when the file
    name had a known suffix, and used the first known suffix instead of the last (`'{}.csv.parquet'` was read as CSV).
  * With UUID heuristics, `SqlFetcher` missed dashed UUIDs in SQLite `CHAR(36)` columns. Its source
    order varied between runs.
  * For fetchers that return every column, such as `MemoryFetcher`, swapped placeholder overrides formatted the wrong
    columns, an `id` override lost to a literal `id` column, and several names mapped to one column kept only one. The
    fetched data was renamed in place.
  * `MemoryFetcher(return_all=False)` filtered on the wrong column with an `id` override, and ignored UUID heuristics.
  * A ready-made `PlaceholderTranslations` given to `MemoryFetcher` under another source name kept its own.
  * An unpickled `MultiFetcher` could not find its children, and `close()` ran discovery and stopped at the first child
    that failed to close.
  * A `CacheAccess` that skipped `super().__init__()` raised `AttributeError`, and one shared by two fetchers
    a bare `RuntimeError`.
  * A `PartialCacheHit` never covered IDs cached as strings under UUID heuristics.
- TOML:
  * A TOML date or time literal crashed `from_config()`.
  * The JSON schema allowed `cardinality = "N:N"`, rejected the `Cardinality` names, and
    did not require `MemoryFetcher` data.
  * A single `extra_fetchers` path was read one character per path, and `~` in a config path was expanded only
    for the fingerprint.
  * A plain function set as `FETCHER_FACTORY` on a subclass raised `TypeError`.
  * An unparsable `metadata.json`, or a missing or torn `translator.pkl`, made `load_persistent_instance()` raise on
    every call. Both files are now replaced atomically.
- Documentation: the name-to-source mapping diagram, the on-disk caching example, and docstrings that
  misstated 1.x behaviour.

## [1.4.2] - 2026-10-10

### Fixed
- Documentation: a large correction pass over the primers, the migration guide, the configuration reference and the
  docstrings, which misstated how mapping, caching, interpolation, multiple fetchers and thread safety behave.
- Persistent `Translator` caches never expiring: `max_age` was compared against the creation time instead of now.
- `Translator.copy()` dropping the `config_metadata` of a `Translator` created by `from_config()`.
- `TranslationMap.to_translations()` returning another source's translations for a source that is also a mapped name.
- `Metaconf.from_dict()` emptying the given dict.
- `fetch_all()` logging extras that were not JSON-serializable, and `Mapper.copy()` dropping its `logger`.
- `ImplementationError` was documented on `Fetcher.fetch()` but never raised; a `PartialCacheHit` on a fetch-all and a
  cache/fetcher layout mismatch now raise it.
- Typing of `reverse` in the catch-all `translate()` overloads, which defaulted to `True` against a runtime `False`.
- Verification (`max_fails`, `DEBUG` logging) failing on a source the call did not translate.
- The wrong-type error for a TOML section printing every constructor argument, including interpolated secrets.
- Reverse translation of a pandas vector with unknown values turning every integer ID into a float.
- `cache_access` on a copied or unpickled fetcher without a cache not raising `CacheAccessNotAvailableError`.
- `TranslationHelper` raising `TypeError` for a `Format` user param, which `UserParams` allows.

## [1.4.1] - 2026-10-04

### Fixed
- `SqlFetcher` raising `AttributeError` on SQLAlchemy 2.1.

## [1.4.0] - 2026-09-06

### Added
- `exceptions.IdTranslationWarning`, the common base of every warning in the suite. One
  `warnings.filterwarnings(..., category=IdTranslationWarning)` covers all of them.
- [Transformation primer](https://id-translation.readthedocs.io/en/stable/documentation/transformation-primer.html);
  the transformer lifecycle, chaining, and choosing between the fetcher, configuration and code routes.

### Changed
- Warnings that were plain `UserWarning` are now `TranslationWarning`, so their formatted text changes accordingly.
- The `MultiFetcher` no-fetchers warning and the `SqlFetcher` password-key warning are `FetcherWarning`s (were
  `UserWarning`).
- `MultiFetcher.initialize_sources()` propagates `force` to its children, instead of always passing `force=True`.

### Deprecated
Emits `FutureWarning` unless marked *(no warning)*; each entry says what `2.0.0` does.
- `TranslationWarning` and `MappingWarning` inheriting `UserWarning`, and `FetcherWarning` inheriting
  `RuntimeWarning` *(no warning)*; `2.0.0` drops the stdlib bases. Filter on `IdTranslationWarning` instead.
- `Fetcher.initialize_sources(force=...)` and `Translator.initialize_sources(force=...)` emit a `FutureWarning`
  whenever `force` is supplied, `False` included; both are removed in `2.0.0`.
- `dio.integration.dask.DaskIO` will require an explicit `DaskIO.register()` call in `2.0.0`.

## [1.3.0] - 2026-08-26

**Highlights**:
- Add chained `Transformer` support, and `Fetcher`-based registration.
- Add `PandasIO(ordered=..., observed=...)`; also improve performance (~1.5x) for large UUID inputs.
- Add `PartialCacheHit`; partial `CacheAccess.load()` support.
- Add [migration guide](https://id-translation.readthedocs.io/en/stable/documentation/migration-guide.html) for humans and LLMs.

### Added
- Transformers ([docs](https://id-translation.readthedocs.io/en/stable/documentation/translator-config.html#section-transformations)):
  * Add `Translator.register_transformer()`; register in code once sources are known, e.g. in a
    `create_translator()`-style factory function. Conflicts raise `TransformerConflictError`.
  * Add `TransformerStack`; chains multiple transformers per source.
  * Add `Fetcher.get_transformer()`; custom fetchers can provide transformers for the sources they serve. Sources
    are queried on the first discovery, and what they provide runs ahead of anything declared for the same source.
  * `Translator(transformers=...)` now accepts `Transformer` sequences as values.
  * Warn when a transformer is registered for a source that does not exist.
- Categorical `pandas` translation (`io_kwargs`):
  * Add `PandasIO(ordered=...)`; category order `'name'` (default) or `'id'`, or `False` for an unordered
    `CategoricalDtype`.
  * Add `PandasIO(observed=...)`; keep only categories present in the data, instead of every value the fetcher
    returned. Combining with `ordered='id'` is expensive for large frames.
- Configuration:
  * Add JSON Schemas for the TOML format (main, auxiliary fetcher, and `metaconf.toml`), published to versioned
    [Read the Docs](https://id-translation.readthedocs.io/en/stable/documentation/translator-config.html) URLs for
    editor and CI validation.
  * `[fetching.cache.'<type>']`; same name-as-section grammar as fetchers and transformers ([#420](https://github.com/rsundqvist/id-translation/issues/420)).
  * Add a [migration guide](https://id-translation.readthedocs.io/en/stable/documentation/migration-guide.html) for
    adopting `id-translation` in existing applications.
- Fetching:
  * `SqlFetcher(connection_string=...)` now accepts a `sqlalchemy.engine.URL`.
  * Add SQLAlchemy ORM fetcher example.
- `Translator.copy(fetcher=...)` takes a `FetcherCopyMode`: `'keep'`, `'copy'`, or `'auto'` (default: try, then warn and reuse).
- Warnings:
  * Add `add_skip_file_prefix()`; wrapper libraries can point warnings at their callers.
  * Add `id_translation.logging.EMIT_LOGGED_WARNINGS`.
  * Add `ConcurrentOperationWarning` and light-weight detection in relevant `AbstractFetcher` methods.
- Extension APIs (custom `Fetcher`/`CacheAccess`/`DataStructureIO` implementations):
  * Add `placeholder_attributes` property to `Format` and `FetchInstruction`.
  * Add `PartialCacheHit`; lets `CacheAccess.load()` request fetching of only the missing IDs.
  * Add `MagicDict.enable_uuid_heuristics`; tells consumers that join against `MagicDict.real` to cast their keys.
  * Add `translator_typing.GoOfflineParams` typed dict.

### Changed
- Check before upgrading:
  * Repeated `[transform.'<source>']`-sections now chain instead of raising `ConfigurationError`. Auxiliary fetcher
    files run before the main file.
  * A discarded `optional` fetcher now takes its file's `[transform]`-section with it in the main configuration too,
    as it already did for auxiliary files.
  * Aborted translations emit `TranslationAbortedWarning` instead of `MappingWarning`, and are no longer logged.
  * `SqlFetcher` creates its engine on the first `initialize_sources()` call instead of in `__init__`; bad connection
    strings surface there rather than at construction.
  * `FetcherError`, `ConnectionStatusError`, and `TranslationError` now take `msg` as a real constructor argument
    (defaults to `""`) instead of forwarding it via `*args`.
  * `Translator(transformers=...)` no longer keeps a reference to the caller's dict; mutating the argument after
    construction has no effect. Use `Translator.register_transformer()` instead.
  * `deepcopy(MultiFetcher)` now raises for an uncloneable child; `Translator.copy()` then warns and shares the whole fetcher, not just that child.
- Transformers: `Translator.copy()` clones transformers per distinct instance rather than per source, so one
  registered for several sources stays a single instance in the copy.
- Performance: faster `Translator.translate()` for large `pandas` inputs (~1.6x; ~1.5x for `uuid.UUID`-typed vectors,
  neutral for `UUID`-like strings).
- Warnings: links in warnings and exceptions now point to the current docs version (instead of _'stable'_).
- Raise `DataStructureIOError` instead of generic `ValueError` in `DataStructureIO.get_rank()` for unregistered types.

### Deprecated
Emits `FutureWarning` unless marked *(no warning)*; each entry says what `2.0.0` does. See [#403](https://github.com/rsundqvist/id-translation/issues/403).
- `Translator.go_offline()` when already offline; will raise `ConnectionStatusError`.
- Passing anything but a `FetcherCopyMode` to `Translator.copy(fetcher=...)`; will raise. Use `'keep'`, or a new `Translator`.
- Custom `Fetcher.fetch()`/`fetch_all()` signatures without `placeholder_attributes`; will raise `TypeError`.
- A top-level `mapping` key in TOML configuration; will raise. Use `[translator.mapping]` or `[fetching.mapping]`.
- Ignoring bad `io_kwargs`, and `io_kwargs` without `translatable` in `Translator.fetch()`/`go_offline()`; will raise.
- `dio.get_resolution_order(real=True)`; the parameter goes away, always returning a copy.
- TOML: `[fetching.cache]` with a `type` key; will raise. Use `[fetching.cache.'<type>']`.
- Mutating the `Translator.transformers` dict *(no warning)*; becomes a read-only view. Use `register_transformer()`.
- Zero-argument `FetcherError()`/`ConnectionStatusError()`/`TranslationError()` *(no warning)*; `msg` becomes required.
- `MemoryFetcher(return_all=True)` default *(no warning)*; becomes `False`.
- `Format.DEFAULT = "{id}:{name}"` *(no warning)*; becomes `"{id!s:.8}:{name}"`.
- Differing `enable_uuid_heuristics` defaults for `Translator` and `TranslationMap` *(no warning)*; will be aligned.
- Positional `Translator()` arguments *(no warning)*; most become keyword-only.
- `UnmappedExplicitNamesError` not inheriting `UnmappedValuesError` *(no warning)*; it will.

### Fixed
- `Mapper`: score functions now receive candidates in caller order; `modified_hamming` tie-breaking no longer
  varies with `PYTHONHASHSEED`.
- Transformers: a falsy `Transformer` -- e.g. one that is also an empty `Sequence` -- is no longer half-applied:
  `update_ids()` ran, but `update_translations()` and `try_add_missing_key()` were skipped.
- `AbstractFetcher.__str__()` no longer triggers source discovery. Formatting a fetcher whose discovery raises used to
  re-raise, e.g. escaping the `MultiFetcher` optional-child discard handler. Uninitialized fetchers render as
  `sources=<uninitialized>` instead of `sources=<no sources>`.
- Fixed exit event keys in `AbstractFetcher.fetch_all()` and `Translator.go_offline()`.

## [1.2.1] - 2026-05-09

### Fixed
- Fix multiple crashes related to placeholder attributes and aliasing.
- Fix indexing in formats, e.g. `Format("{my_list[0]}")` or `Format("{obj.my_dict[key]}")`.
- Fix `stacklevel` for all emitted warnings.

## [1.2.0] - 2026-03-08

### Added
- Raise new `UnmappedExplicitNamesError` (before: generic `MappingError`) for unmapped user-provided names.
- Add `dio.pretty_io_name()` function.
- Add `Translator.extract_names()` method; derives `Mapper` input names from translatable.
- Add integration `ArrowIO` for `pyarrow` types.

### Changed
- Methods `Translator.go_offline()` and `fetch()` no longer raise when no derived names are mapped when called with data.
- Delay `load_integrations()` until first use.
- Explicit `DataStructureIO.register()` now forces non-negative priority (no change to entrypoint integrations).
- Switch to `uv` (including build backend).

### Fixed
- Fix multiple issues in `id_translation.translator_typing`.
- Fix `enable_verbose_debug_messages()` handling of "regular" level arguments (e.g. `logging.INFO`).
- The `load_integrations()` function will no longer suppress `ImportError` for circular imports.
- Various documentation issues.

## [1.1.0] - 2026-02-22

### Added
- Relevant `Translator` methods (e.g. `translate()` now accept an `io_kwargs` argument.
  * Valid *io_kwargs* depend on the IO type (e.g. `PandasIO`).
  * Invalid *io_kwargs* arguments are logged and suppressed.
- Added `io_kwargs` to `PandasIO`, `DaskIO` and `PolarsIO`. The default behavior has not changed.
  * `PandasIO`: added ***level=-1***, ***missing_as_nan=False***, and ***as_categories=False***. See
  [PandasIO](https://id-translation.readthedocs.io/en/stable/api/id_translation.dio.integration.pandas.html#id_translation.dio.integration.pandas.PandasIO)
  for details.
  * `DaskIO`: added ***missing_as_nan=False*** and ***as_categories=False***. Similar to `PandasIO`.
  * `PolarsIO`: added ***fast=False***; sacrifices flexibility (always) for speed (sometimes).

### Changed
- The `PlaceholderTranslations.from_dict()` method no longer attempts to delegate to `from_dataframe()`.
- Calling `Translator.cache` on an instance without offline data will now raise `RuntimeError`.
- The `PandasIO.extract()` method now returns builtin types (e.g. `int` instead of `numpy.int64`).
- Refactor `DaskIO.insert()`; now uses a more efficient strategy based on `map_partitions()`.

### Fixed
- Raise `NotInplaceTranslatableError` on PDEP-6 errors (e.g. when translating `pandas.Series[int]` with `copy=False`.
- Fix `pandas.DataFrame` translation when columns are `pandas.MultiIndex`.
- Fix `Translator.default_fmt` typehint (is never `None`).
- Fix inconsistent behavior of `Translator` instances that were initialized with `fetcher=TranslationMap`.
- Fix `Translator.copy()` handling of transformers.
- Various docstrings and log messages.

## [1.0.4] - 2026-01-07

### Fixed
- Fix `MultiFetcher.fetch_all` sometimes fetching nothing when explicit sources are given.
- Fix some missing `extra.task_id` in log messages.

## [1.0.3] - 2025-12-13

### Added
- Added sample output for `enable_verbose_debug_messages(style='rainbow')` to
  [docs](https://id-translation.readthedocs.io/en/stable/_static/logging/verbose-rainbow.html).

### Fixed
- The `MultiFetcher` will no longer warn twice for required children without sources.
- Fix indentation in `enable_verbose_debug_messages()` messages when using `style='rainbow`.  
- Add missing `extra.task_id` in several verbose log messages.

## [1.0.2] - 2025-12-03

### Fixed
- Various documentation issues.
- Fix logged ID count in the exit-message when the `Translator` is working offline.

## [1.0.1] - 2025-11-25

### Fixed
- The `MultiFetcher.fetch_all()` method now respects the `sources` argument.

## [1.0.0] - 2025-11-07

### Added
- Python `3.14` is now fully tested and supported in CI/CD.
- Add `extra.task_id` to more log messages.
- Log more statistics (e.g. performance counters and number of unique IDs translated).

### Changed
- The `enable_verbose_debug_messages()` function has received several improvements:
  * Add `level` argument (default=_'verbose'_, as before).
  * Allow using as a regular function to keep "temporary" logging config.
  * Add temporary handler when no handlers are found.
    * Set `use_custom_handler=True` to force.
    * Style options: _'minimal', 'basic', 'pretty' (**default**), 'rainbow'_.
    * Options _'pretty' & 'rainbow'_ display more information and color.

### Fixed
- The `AbstractFetcher` will no longer crash when placeholder types (source and format) are mixed.
- The `MultiFetcher.initialize_sources()` method is now a proper key event.

### Removed
- No longer adds a `NullHandler` to root logger on import.

## [0.15.4] - 2025-10-25

### Changed
- Log unmapped names only if `DEBUG` logging is enabled.
- Numerous documentation fixups and changes.

### Fixed
- Fix handling when `DataStructureIO.priority < 0` is set (e.g. for `PandasIO`).

## [0.15.3] - 2025-10-19

### Fixed
- Fix crash when factory functions are used in TOML config.
- Fix type of `types.ID` and `Format` default constants.

## [0.15.2] - 2025-09-14

### Fixed
- Fix `SqlFetcher.__str__` unintentionally truncating output.
- Fix a log message that wasn't JSON serializable.
- Fix some documentation issues (e.g. dead links).
- The `MultiFetcher` will now properly close children when `close()` is called.

## [0.15.1] - 2025-07-20

### Added
- New convenience method `Translator.initialize_sources()`.

### Fixed
- Fixed multiple issues in the `PandasFetcher`:
  * Fix _source_ names for some patterns.
  * Derive a `read_function` from the `read_path_format` (instead of assuming `pandas.read_csv`) when not given.

## [0.15.0] - 2025-07-13

### Added
- The `DataStructureIO.priority` property and 
  [document](https://id-translation.readthedocs.io/en/latest/documentation/translation-io.html#selection-process)
  the IO resolution procedure.
- The `id_translation.dio.default` module (exposes built-in `DataStructureIO` impls).
- The `mapping.matrix.ScoreMatrix` class.
  * Pure Python implementation.
  * Replaces `score: pd.DataFrame` in the API; e.g. `Translator.map_scores()` return type.
  * Convert using `ScoreMatrix.to_pandas()`.
- The `id_translation.logging` module.
- The `mapping.matrix` module and `ScoreMatrix`.

### Changed
- Both `pandas` and `SQLAlchemy` are now optional dependencies.
  * The `PandasFetcher` and `SqlFetcher` classes will raise if dependencies are missing
  * Moved `dio.default.PandasIO` to `dio.integration.pandas`.
- The `MemoryFetcher` and `PlaceholderTranslations` classes now prefer `tuple` to `list`.
- Logging has been overhauled. 
  * Default log level for `id_translation` is now `logging.WARNING` (lower level must be set explicitly).
  * Several key event messages have been moved to the `INFO` level.
  * Most `DEBUG` messages are now gated behind `id_translation.logging.ENABLE_VERBOSE_LOGGING`.
  * Several new key event messages have been added; others have been reworked.
- Moved and renamed `mapping.support.MatchScores` to `matrix.ScoreHelper`.
- Moved `mapping.support.enable_verbose_debug_messages()` to `id_translation.logging`.
  * Now also sets the log level to `DEBUG` temporarily.
- Overhauled a large number of log messages.

### Removed
- The `dio.register_io(sort)` parameter (now always done).
- The `mapping.support` module.
- The `settings` module (levels are now hard-coded).
- All module-specific `VERBOSE` flags; replaced by `id_translation.logging.ENABLE_VERBOSE_LOGGING`.
- The `Mapping.verbose_logging` init argument.

## [0.14.1] - 2025-06-14

### Fixed
- Fix crashes when using `python -OO` and some other docs issues.

## [0.14.0] - 2025-06-08
This release is a mostly focused on adding documentation and removing things to make the project less cumbersome to 
maintain. Concrete implementations for things like caching are being dropped and replaced by generic interfaces (the
[CacheAccess] pattern). This is part of the process of getting ready to release `1.0.0` sometime this year.

[CacheAccess]: https://id-translation.readthedocs.io/en/stable/api/id_translation.fetching.html#id_translation.fetching.CacheAccess

### Added
- Methods `MagicDict.real_get` and `real_contains`.
- New typehint `translator_typing.AbstractFetcherParams`.
- Added [concurrency and thread-safety](https://id-translation.readthedocs.io/en/stable/documentation/translation-concurrency.html)
  table to the documentation.

### Changed
- Make some `Transformer` method parameters `positional`-only.
- The `TranslatorFactory` can now discard _optional_ fetchers that raise when imported or initialized. Set
  `ID_TRANSLATION_SUPPRESS_OPTIONAL_FETCHER_INIT_ERRORS=true` to enable (not recommended).
- The `AbstractFetcher.map_placeholders` method no longer uses caching.
- Renamed init args:
  * `Mapper.unmapped_values_action` -> `on_unmapped`
  * `Mapper.unknown_user_override_action` -> `on_unknown_user_override`
  * `MultiFetcher.duplicate_source_discovered_action` -> `on_source_conflict`
  * `MultiFetcher.optional_fetcher_discarded_log_level` -> `fetcher_discarded_log_level`
- Replaced `ActionLevel` with `typing.Literal` in several places.

### Fixed
- The docs no longer incorrectly state that `max_fails` stops working when `default_fmt_placeholders` are in use.
- Fix `max_fails` check when transformers are in use.
- The `BitmaskTransformer` no longer uses missing IDs in decomposed bitmask translations.
- Fix `SqlFetcher.__init__`: Suppress exceptions from `create_engine()` if *optional*.

### Removed
- The `TransformerStop` class and associated functionality (it wasn't very useful).
- The `AbstractFetcher.get_placeholders` method.
- The `AbstractFetcher.concurrent_operation_action` option.
- The `AbstractFetcher.fetch_all_unmapped_values_action` option; manage automatically when `selective_fetch_all=True`.
- The `MultiFetcher.duplicate_translation_action` option; now managed automatically (fetch=warn, fetch_all=ignore).
- The `PandasFetcher(online)` init arg.
- Dropped deprecated `Translator.translate` arguments `inplace` and `maximal_untranslated_fraction`.

## [0.13.0] - 2025-04-05

### Added
- Parameter `Translator.load_persistent_instance(on_config_changed=recreate|raise)`.
- Method `PlaceholderTranslations.to_dataframe()`.
- Automatically load `DataStructureIO` integrations registered using the `'id_translation.dio'` entrypoint group.

### Changed
- Expose and document internal meta configuration objects (`id_translation.utils.Metaconf`).
- Move `Cardinality.ParseType` to `mapping.types.CardinalityType` (similar to `offline.types.FormatType`).
- Use proper typing in `Format.parse(cls)`.
- Refactor `AbstractFetcher` caching implementation. Add ABC `id_translation.fetching.CacheAccess`.

### Fixed
- Improve `names` extraction with `pandas.MultiIndex` types:
  * Use only the last level values if `DataFrame.columns` is a `MultiIndex`.
  * Ignore `None` values in `MultiIndex.names`.
- Fix crash when variable substitution (e.g. `${VAR}`) was used for non-string values in fetcher configs.
- The `AbstractFetcher` now uses the proper log level for the `FETCH_TRANSLATIONS.EXIT` event.
- Fix some ``__deepcopy__`` implementations for objects with reference cycles.

### Removed
- The `factory` submodule is gone. Functionality now lives in `id_translation.toml`.

## [0.12.2] - 2024-10-16

### Fixed
- Fix typehint in `Translator.translated_names()`.
- Fix `file` note in exceptions raised by `MultiFetcher` children.

## [0.12.1] - 2024-09-28

### Fixed
- Filter children by sources in `MultiFetcher.fetch_all()`.

## [0.12.0] - 2024-09-28

### Added
- Property `TranslationMap.len_per_source`.

### Changes
- Improve `PolarsIO` performance (~4x faster for large datasets).
- Typing updates (notably numpy `2.0`).
- Added `concurrent_operation_action=raise|ignore` to `AbstractFether`. Default is `ignore` for `MemoryFetcher`.
- Implementations that override `SqlFetcher.select_where()` no longer have to call the supermethod to ensure that IDs
  are filtered.

### Fixed
- The `Translator.go_offline(translatable=None)`-method now respects given names arguments.

### Removed
- The `AbstractFetcher` now longer provides a caching implementation. Provides overridable methods instead.

## [0.11.1] - 2024-06-17

### Fixed
- Fix crash when using `deepclone`d `MultiFetcher` instances (again).

## [0.11.0] - 2024-06-16

### Added
- Implemented `SqlFetcher.__deepclone__()`.

### Deprecated
- Parameter `inplace`; use `copy` instead.
- Parameter `maximal_untranslated_fraction`; use `max_fails` instead.

### Fixed
- Fix crash when using `deepclone`d `MultiFetcher` instances.
- Fix crash when object-type ID collections contain `NaN/None` values.

## [0.10.2] - 2024-05-28

### Fixed
- Fix crash on import with `rics>=4.1.0`.

## [0.10.1] - 2024-04-17

### Fixed
- Rewrite the [Override-only mapping](https://id-translation.readthedocs.io/en/stable/documentation/mapping-primer.html#override-only-mapping)
  subsection in the mapping primer. Improve clarity and fix some confusing sentences.
- Improved exception handling in the `MultiFetcher`; add notes to identify raising child.

## [0.10.0] - 2024-04-08

### Added
- Added integration for [polars.DataFrame](https://docs.pola.rs/py-polars/html/reference/dataframe/index.html).
- Added integration for [dask.DataFrame](https://docs.dask.org/en/stable/dataframe.html) and Series.

### Changed
- Consume `[transform]`-sections in auxiliary configuration files (#231).
- Added typehints to `dio.DataStructureIO` and other `id_translation.dio` classes and functions.
- Added functions and methods to make creating new `DataStructureIO` implementations easier.

### Fixed
- Verify top-level sections in auxiliary configuration files.

## [0.9.0] - 2024-03-28

### Added
- Added new utility `utils.translation_helper.TranslationHelper`.
- Added several new `TypedDict` types to `translator_typing`.
- Added `Translator.translate` overloads. Catch-all overload for `reverse=True`.
- Added many new in-line examples to class, function, and module docstrings. Updated and corrected or clarified several 
  docstrings which were poorly worded or outdated. 

### Changed
- Methods `Translator.fetch()` and `go_offline()` now expose arguments (such as 
  `maximal_untranslated_fraction`) that were previously limited to `translate()`.
- Improve when a `maximal_untranslated_fraction` is in use.
- The `Format` class is now callable for convenience (keyword only).

### Fixed
- Return copy in `TranslationMap.name_to_source` - consistent with similar properties.
- Handle `dict` names properly in `Translator.fetch()` and `go_offline()`.
- Untranslated IDs should now never be `None` - ensure a valid `Format` is always available.
- Raise `ValueError` when using positional placeholders in `Format`. This used to be a silent error.

## [0.8.0] - 2024-03-23

### Added
- Python `3.12` is now fully tested and supported in CI/CD.
- New module `translator_typing`. Useful especially users who which to extend the base `Translator` implementation.
- Added support for simplified `Translator.fetcher` arguments on the form `{source: {id: name}}`.

### Changed
- Python minimum version is now `3.11` (was `3.8`).
- Minimum `pandas` version is now `2.0.3` (was `1.1.0`).
- Minimum `sqlalchemy` version is now `2.0.5` (was `1.4.16`).
- Updated base exceptions for several `id_translation.*.exceptions`-members:
  * `DataStructureIOError`: `RuntimeError` -> `TypeError`
  * `ConfigurationError`: `ValueError` -> `TypeError`
  * `ConnectionStatusError`: `ValueError` -> `ConnectionError`
  * `TranslationError`: `ValueError` -> `Exception`
  * `MappingError`: `ValueError` -> `Exception`
- Make  `unmapped_values_action != 'ignore'` actions more specific: Raise new `UnmappedValuesError(MappingError)` or 
  warn `UnmappedValuesWarning(MappingWarning)` (used to raise parent types directly). Add hints to warning message.

## [0.7.1] - 2024-03-09

### Changed
- Heuristic functions that accept a `plural_to_singular`-argument now also accept a custom transformer.
- Expose read-only attributes `Translator.fmt` and `default_fmt`.

### Fixed
- Fixed an issue which sometimes caused a crash when verifying translations.
- Fixed an issue which sometimes caused a crash when one or more names were empty (zero IDs).
- Fixed plural-to-singular (`NounTransformer`) transforms of nouns such as _'languages'_, '_states_', and many others.
- Fixed a performance issue for large `pandas.Series` and `Index` objects.

## [0.7.0] - 2024-02-09

### Added
- New short-circuiting function `mapping.heuristic_functions.smurf_columns()`.
- New function `dio.register_io()`, allowing users to create their own custom IO implementations.
- New property `Translator.transformers`, allowing users to register new transformers after initialization.

### Changed
- Lower cache hit default log level from INFO to DEBUG.
- Rename `MultiFetcher.fetchers` -> `MultiFetcher.children`.

### Fixed
- Some cosmetic logging and documentation issues.
- The base cache path for fetcher data is now configurable using `CacheAccess.BASE_CACHE_PATH`.
- The `MultiFetcher` will no longer discard required fetchers for any reason.
- Fall back to fetcher reuse in `Translator.clone()` when `deepcopy(Translator.fetcher)` fails.

### Removed
- The ` Translator.get_transformer` method (redundant: use `Translator.transformers.get()` instead). 

## [0.6.0] - 2023-11-29

### Added
- The `Translate.translate()`-method now has overloads for improved typing.
- User-defined ID and translation transformation framework: `id_translation.transform`.
- Bitmask translation support: `id_translation.transform.BitmaskTransformer`.
- Serialization methods for `TranslationMap`: `to_dicts()`, `to_pandas()`, `from_pandas()`. Translations maps are
  returned by `Translator.fetch()` and the `cache` attribute.

### Changed
- Make `Translator.translated_names()` optionally return a mapping dict instead of just names.
- Caching data for the `AbstractFether` has been updated.
  * Reduce the amount of excess data stored (now: records only).
  * Store records per source instead of all sources in the same *.pkl*-file.
- Improve handling for `UUID`-like IDs. `Fetcher` implementations now respect `Translator` settings with regard to UUID 
  mitigations.
- Update `SqlFetcher`:
  * No longer uses table sizes. This could be expensive for large tables.
  * Simplify selection filtering; now only uses `SqlFetcher.select_where()` instead of two separate methods.
  * Add special handling of UUIDs when `SQLAlchemy<2`.
- Renamed `Translator.store()` -> `Translator.go_offline()`.
- Change `Translator.default_fmt` to `Format("<Failed: id={id!r}>")` (was `None`).

### Fixed
- Fixed issues in `Format`:
  - Fixed rendering of `{id}` when used in fallback format.
  - Fixed rendering of escaped curly brackets `{{literal-text}}`.
  - Convert optional blocks without placeholders to literal text.
- The `PandasFetcher` now properly handles remote filesystems.

### Removed
- Attribute translation is no longer support. `Translator.allow_name_inheritance` attribute as been removed, as well as
  the `Translator.translate(attribute)`-argument.
- The `Translator.from_config(clazz)`-argument (always use `cls` instead).

## [0.5.1] - 2023-07-01

### Fixed
- Fix crash in `SqlFetcher.__str__` with bad engine configs.
- Lower excessive log level used when discarding optional fetchers (configuration option added).

## [0.5.0] - 2023-06-29

### Added
- Add `Translator.translated_names()`. Returns the most recent names that were translated by calling instance.
- Ability to mark a fetcher as _optional_. In multi-fetcher mode, optional fetchers are discarded if they raise an error
  the first time a source/placeholder enumeration is requested.
- A name-to-source dict may now be passed in place of the names `'names'`-argument.
- Translation of `set`-type data is now supported.
- Add environment variable `ID_TRANSLATION_DISABLED` to globally disable translation. Emits `TranslationDisabledWarning`
  once.
- New exception type `MissingNamesError`. Raised when names cannot be derived (and not explicitly given) based on the
  data type instead of `AttributeError`.

### Changed
- Add handling of attributes of retrieved translation elements (e.g. `UUID.int`).
- The `AbstractFetcher.selective_fetch_all`-flag now restricts the columns retrieved by `SqlFetcher`.
- Extend `heuristic_functions.like_database_table` to handle more pluralization types.
- Explicit `names` may no longer combined with `ignored_names`.
- Improve support for translation of heterogeneous `dict` value types.

### Fixed
- Translation of `pandas.MultiIndex` is now properly supported (as indicated by not throwing `UntranslatableTypeError`).
- Preserve `format_spec` and `conversion` in `Format.positional_part`. This means that format strings such as 
  `'{uuid!s:.8}:{name!r}'` will now work as expected.
- Ensure deterministic match selection when scores are equal due to overrides.
- Ensure placeholders aren't fetched twice in the same query.
- Prevent crashing when using a non-translatable parent type with the `'attribute'`-argument.

### Removed
- The now unused module `fetching.support`, and the function `SqlFetcher.TableSummary.select_columns()`.

## [0.4.0] - 2023-06-16

### Added
- The `uuid.UUID`-type has been added to `IdType`s.
- Add the `Translator.enable_uuid_heuristics` flag (default=`False`).
- The `Translator.translate()`-method now accepts an optional `fmt`-argument (had to use 
  `Translator.copy(fmt=fmt).translate(...)` before).
- Improved support and added documentation for override-only mapping.

### Changed
- Clean up and rename a large number of heuristic and filter functions.
- Changed the default score function of the `Mapper` from `equality` to `disabled`.
- The `TranslatorFactory` now makes an effort to include the source file of config issues.

### Fixed
- Duplicate explicit names are now supported for most types (closes #4).
- Duplicate column names for the `pandas.DataFrame` translatable type are now supported.
- The `AbstractFetcher` class now uses a warning to inform the user about consequences when 
  `unmapped_values_action='raise'` is used.
- Instead of silently failing, the `SqlFetcher` now raises when ID column mapping fails for a whitelisted table.
- Fixed a performance issue when translating large `pandas.Series` instances (including `pandas.DataFrame` columns).

### Removed
- The `FormatApplier` class is no longer abstract. Removed `DefaultFormatApplier`.
- The `Mapper.context_sensitive_overrides` property. Plain overrides are now treated as shared/default overrides when a
  context is given. The type check in `AbstractFetcher` has been removed (config-based fetching will work as before).

## [0.3.1] - 2023-03-19

### Changed
- Convert `rics.mapping` into an internal package. ID translation now uses `id_translation.mapping`.
- Reduce the amount of records emitted in non-verbose mode.
- Structure mapping log messages by use case; `*.mapping.name-to-source` and `*.mapping.name-to-source.placeholders`.
- Fetchers inheriting from `AbstractFetcher` now include the primary cache key in the logger name (config filename).

## [0.3.0] - 2023-03-10
Release 0.3.0, require `rics>=3.0.0`. Add the [id-translation-project](https://github.com/rsundqvist/id-translation-project)
cookiecutter template.

### Added
- New optional `schema` argument for `SqlFetcher`.
- Finished `Translator.load_persistent_instance()` implementation (no longer experimental).
- The `SqlFetcher.finalize_statement()` method, used to customize fetching behavior programmatically.
- New INFO-level begin/end log messages for `Translator.translate()`.
- Raise `ConcurrentOperationError` in `AbstractFetchers.fetch()` to prevent race conditions.
- Limit `AbstractFetcher.fetch_all()` to sources that contain the required placeholders (after mapping) by default.
- A large number of new debug messages with `extra`-dict values set. These all have keys `event_key` and `event_stage`
  as well as an `executon_time` argument when `event_stage='EXIT'`. Additional extras depend on context.
- Caching logic to `AbstractFetcher`. Only active when explicitly enabled and `AbstractFetcher.online` is `False`.
- Environment variable interpolation is now possible anywhere TOML config files. Key points:
  * Cache logic does NOT consider actual values (only names)
  * By default, simple interpolation is enabled.
  * TOML config metaconfig can be placed in `metaconf.toml`, next to main config.
  * Interpolation can be configured under `[env]` in metaconf.

### Changed
- Improve error reporting for unmapped required placeholders; warn about potential override issues.
- Default `MultiFetcher.duplicate_source_discovered_action` increased from _'ignore'_ to _'warn'_.
- Allow specifying `MultiFetcher` init arguments from the main TOML configuration file.
- Set default value of `MultiFetcher.max_workers` to 1.
- Set default value of `SqlFetcher.include_views` to `False`.

### Fixed
- Minimum install requirement is now correctly set to `SQLAlchemy>=1.4`.
- Now correctly always fetches all placeholders when performing a _FETCH_ALL_-operation.
- Copy `allow_name_inheritance` in `Translator.copy()`.

### Removed
- Redundant alias `types.ExtendedOverrideFunction` and related code.
- The `PandasFetcher.read_function_args` init argument, since `read_function_kwargs` is much less error-prone.
- Custom handling of environment variables in `SqlFetcher`.

## [0.2.1] - 2023-02-04

### Added
- Now compatible with `SQLAlchemy>=2`. Typing has not been updated for SQLAlchemy v2, since this would break backwards
  compatibility with `SQLAlchemy<2`.

### Changed
- Improve some SQL Fetcher log messages.

## [0.2.0] - 2022-11-30

### Fixed
- Fixed a few documentation issues.

### Changed
- Bump requirement from `rics==1.0.0` to `rics>=2`.
- Switch `id_translation.ttypes` back to just `types`.

## [0.1.0] - 2022-11-26
- Branch from [rics@v1.0.0](https://github.com/rsundqvist/rics/blob/v1.0.0/CHANGELOG.md).

### Changed
- Move out of `rics` namespace.
- Switch to relative imports.
- Fix some intersphinx issues.

[Unreleased]: https://github.com/rsundqvist/id-translation/compare/v1.5.0...HEAD
[1.5.0]: https://github.com/rsundqvist/id-translation/compare/v1.4.2...v1.5.0
[1.4.2]: https://github.com/rsundqvist/id-translation/compare/v1.4.1...v1.4.2
[1.4.1]: https://github.com/rsundqvist/id-translation/compare/v1.4.0...v1.4.1
[1.4.0]: https://github.com/rsundqvist/id-translation/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/rsundqvist/id-translation/compare/v1.2.1...v1.3.0
[1.2.1]: https://github.com/rsundqvist/id-translation/compare/v1.2.0...v1.2.1
[1.2.0]: https://github.com/rsundqvist/id-translation/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/rsundqvist/id-translation/compare/v1.0.4...v1.1.0
[1.0.4]: https://github.com/rsundqvist/id-translation/compare/v1.0.3...v1.0.4
[1.0.3]: https://github.com/rsundqvist/id-translation/compare/v1.0.2...v1.0.3
[1.0.2]: https://github.com/rsundqvist/id-translation/compare/v1.0.1...v1.0.2
[1.0.1]: https://github.com/rsundqvist/id-translation/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/rsundqvist/id-translation/compare/v0.15.4...v1.0.0
[0.15.4]: https://github.com/rsundqvist/id-translation/compare/v0.15.3...v0.15.4
[0.15.3]: https://github.com/rsundqvist/id-translation/compare/v0.15.2...v0.15.3
[0.15.2]: https://github.com/rsundqvist/id-translation/compare/v0.15.1...v0.15.2
[0.15.1]: https://github.com/rsundqvist/id-translation/compare/v0.15.0...v0.15.1
[0.15.0]: https://github.com/rsundqvist/id-translation/compare/v0.14.1...v0.15.0
[0.14.1]: https://github.com/rsundqvist/id-translation/compare/v0.14.0...v0.14.1
[0.14.0]: https://github.com/rsundqvist/id-translation/compare/v0.13.0...v0.14.0
[0.13.0]: https://github.com/rsundqvist/id-translation/compare/v0.12.2...v0.13.0
[0.12.2]: https://github.com/rsundqvist/id-translation/compare/v0.12.1...v0.12.2
[0.12.1]: https://github.com/rsundqvist/id-translation/compare/v0.12.0...v0.12.1
[0.12.0]: https://github.com/rsundqvist/id-translation/compare/v0.11.1...v0.12.0
[0.11.1]: https://github.com/rsundqvist/id-translation/compare/v0.11.0...v0.11.1
[0.11.0]: https://github.com/rsundqvist/id-translation/compare/v0.10.2...v0.11.0
[0.10.2]: https://github.com/rsundqvist/id-translation/compare/v0.10.1...v0.10.2
[0.10.1]: https://github.com/rsundqvist/id-translation/compare/v0.10.0...v0.10.1
[0.10.0]: https://github.com/rsundqvist/id-translation/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/rsundqvist/id-translation/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/rsundqvist/id-translation/compare/v0.7.1...v0.8.0
[0.7.1]: https://github.com/rsundqvist/id-translation/compare/v0.7.0...v0.7.1
[0.7.0]: https://github.com/rsundqvist/id-translation/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/rsundqvist/id-translation/compare/v0.5.1...v0.6.0
[0.5.1]: https://github.com/rsundqvist/id-translation/compare/v0.5.0...v0.5.1
[0.5.0]: https://github.com/rsundqvist/id-translation/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/rsundqvist/id-translation/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/rsundqvist/id-translation/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/rsundqvist/id-translation/compare/v0.2.1...v0.3.0
[0.2.1]: https://github.com/rsundqvist/id-translation/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/rsundqvist/id-translation/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/rsundqvist/id-translation/compare/v0.0.0...v0.1.0
