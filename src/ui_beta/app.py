from __future__ import annotations

import logging

import customtkinter as ctk

from .presenter import Presenter
from .view import AppView


def create_app() -> ctk.CTk:
    logging.basicConfig(level=logging.INFO)
    root = ctk.CTk()
    view = AppView(root)
    Presenter(view)
    return root


def main() -> None:
    create_app().mainloop()
