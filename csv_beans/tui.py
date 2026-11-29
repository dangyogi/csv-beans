# tui.py

import argparse

from tui_app import tui
from tui_app.menu_screen import menu_screen
from csv_app import action
from . import database
from . import actions    # somebody has to import this to get the module initialized


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", "-t", action="store_true", default=False)
    args = parser.parse_args()

    tui.init_logging()      # before loading, so the load is logged too
    database.load_database(exclusive=not args.test)
    tui.start(database.Tables, menu_screen(action.Actions, title="Action Menu"), testing=args.test)


if __name__ == "__main__":
    run()
