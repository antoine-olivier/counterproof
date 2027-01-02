"""Offline verification engine behind ``reproduce.py``.

Each module checks one part of the audit and returns the matching section of
``data/reproduce-receipt.json``. A failed check always raises an exception.
"""
