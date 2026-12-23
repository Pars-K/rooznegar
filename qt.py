"""Prefer PySide6. Ubuntu 24.04 and Debian 12 also ship PyQt6."""
try:
    from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
    Signal = C.Signal
except ImportError:
    from PyQt6 import QtCore as C, QtGui as G, QtWidgets as W
    Signal = C.pyqtSignal

Qt = C.Qt
