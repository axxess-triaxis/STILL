"""Kept so `still.envelope` imports keep working: the module now lives in still_client."""

import importlib
import sys

sys.modules[__name__] = importlib.import_module("still_client.envelope")
