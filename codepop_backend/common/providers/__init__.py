"""Adapters for external services.

Services talk to these interfaces, never to a vendor SDK directly, so switching
from the offline fake to a real provider is a settings change, not a code change.
"""
