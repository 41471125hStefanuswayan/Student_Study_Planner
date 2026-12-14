import tkinter as tk

from database import (
    create_table,
    create_history_table,
    create_challenge_tables,
    ensure_daily_challenges
)

from gui import StudyPlannerApp


def main():

    # Initialize database tables
    create_table()
    create_history_table()
    create_challenge_tables()
    ensure_daily_challenges()

    # Create application window
    root = tk.Tk()

    # Initialize GUI
    app = StudyPlannerApp(root)

    # Start application
    root.mainloop()


if __name__ == "__main__":
    main()