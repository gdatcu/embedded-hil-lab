"""Testele de logica nu au nevoie de banc: nu mostenesc conftest-ul din teste/ (8.2)."""
import pathlib, sys

AICI = pathlib.Path(__file__).parent
sys.path[:0] = [str(AICI.parent / "teste"), str(AICI.parent)]
