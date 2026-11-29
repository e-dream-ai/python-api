# src/edream_sdk/__init__.py
"""Old name of the infinidream package, kept so existing imports work.

Importing ``edream_sdk.<anything>`` gives the matching ``infinidream``
module itself (the same object, not a copy). Modules are mapped only when
imported. New code should import ``infinidream`` instead.
"""
import importlib
import importlib.abc
import importlib.util
import sys

_PREFIX = __name__ + "."
_RENAMED = {
    "edream_sdk.client.edream_client": "infinidream.client.infinidream_client",
}


def _target(fullname):
    return _RENAMED.get(fullname, "infinidream." + fullname[len(_PREFIX):])


class _AliasLoader(importlib.abc.Loader):
    def __init__(self, target):
        self._target = target

    def create_module(self, spec):
        return importlib.import_module(self._target)

    def exec_module(self, module):
        pass  # already executed under its infinidream name


class _AliasFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if not fullname.startswith(_PREFIX):
            return None
        real = _target(fullname)
        if importlib.util.find_spec(real) is None:
            return None
        return importlib.util.spec_from_loader(fullname, _AliasLoader(real))


if not any(isinstance(f, _AliasFinder) for f in sys.meta_path):
    sys.meta_path.insert(0, _AliasFinder())


def __getattr__(name):
    # `import edream_sdk; edream_sdk.client` without importing the submodule.
    try:
        return importlib.import_module(_PREFIX + name)
    except ModuleNotFoundError:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
