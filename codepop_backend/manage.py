#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""

import os
import sys


def main():
    # `manage.py test` always uses the test settings, so it runs without a .env file.
    default = "codepop_backend.settings.test" if "test" in sys.argv[1:2] else "codepop_backend.settings.dev"
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", default)
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Activate the virtual environment and run "
            "`python -m pip install -r requirements/dev.txt` from the repo root."
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
