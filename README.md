# Extra Import Check

Read-only audit for a package's documented optional installation paths. Given a PEP 621 pyproject.toml, selected extras, and explicitly selected Python modules, report unconditional module-body imports whose import distributions are not directly declared. This can catch a documented dataset module importing an unlisted framework.

Requires Python 3.11+.

    python -m pip install -r requirements.txt
    python extra_import_check.py path/to/pyproject.toml path/to/module.py --extra datasets --map sklearn=scikit-learn
    python -m unittest -v

Use --extra multiple times, --map IMPORT=DISTRIBUTION for differing names (for example sklearn=scikit-learn), --local for additional local package names, and --json for structured results. Self-referencing extras such as project[extra] are expanded with cycle detection. Environment markers are evaluated for the running Python environment and selected extra.

Exit 0: no missing direct declarations. 1: findings. 2: invalid input. Tested with Python 3.14.10 and packaging 26.4 on Windows.

This is **not** an import runner, full dependency resolver, package installation test or guarantee that a direct declaration is required. Transitive dependencies may provide an import; package availability and version compatibility still need an isolated installation test. It examines only explicit, unconditional statements in the module body and skips nested, guarded, relative and standard-library imports. Supply correct import-name mappings; it assumes the import root and distribution names match otherwise. It never imports inspected code or modifies projects.
