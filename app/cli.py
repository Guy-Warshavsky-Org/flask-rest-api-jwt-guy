import os

from flask.cli import main as flask_main


def main() -> None:
    """
    Console-script entry point.

    Delegates to the Flask CLI while ensuring the application factory
    `app:create_app` is used as the FLASK_APP target.
    """
    os.environ.setdefault("FLASK_APP", "app:create_app")
    flask_main()

