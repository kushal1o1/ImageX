import importlib
import pkgutil
from pathlib import Path

REGISTRY: dict[str, dict] = {}


def _register(module):
    name = getattr(module, "NAME", None)
    description = getattr(module, "DESCRIPTION", "")
    run_func = getattr(module, "run", None)
    ask_args_func = getattr(module, "ask_args", None)
    needs_output = getattr(module, "NEEDS_OUTPUT_MODE", True)
    # Batch features take every selected file at once and write one output
    # (e.g. a multi-page PDF) instead of one output per file.
    batch_func = getattr(module, "run_batch", None)
    output_name = getattr(module, "OUTPUT_NAME", None)

    if name and run_func:
        REGISTRY[name] = {
            "name": name,
            "description": description,
            "run": run_func,
            "run_batch": batch_func,
            "output_name": output_name,
            "ask_args": ask_args_func,
            "needs_output": needs_output,
            "module": module.__name__,
        }


_features_dir = Path(__file__).parent
for _finder, _name, _ispkg in pkgutil.iter_modules([str(_features_dir)]):
    if _name != "__init__":
        _module = importlib.import_module(f".{_name}", __package__)
        _register(_module)


def get_features() -> dict[str, dict]:
    return dict(REGISTRY)
