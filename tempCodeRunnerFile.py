from gui import StudyPlannerApp
import tkinter as tk

from database import (
    create_table,
    create_history_table
)


def main():

    create_table()
    create_history_table()

    root = tk.Tk()

    app = StudyPlannerApp(root)

    root.mainloop()


if __name__ == "__main__":
    main()