"""KBTU schools and their teaching staff, read from data/kbtu_teaching_staff.json.

The file is a copy of the «Преподавательский состав» pages on https://kbtu.edu.kz/ru/shkoly.
To update it, edit the JSON and run `python manage.py seed_demo` again.
"""
import json
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "data" / "kbtu_teaching_staff.json"
COURSES_FILE = Path(__file__).resolve().parent / "data" / "kbtu_courses.json"


@lru_cache(maxsize=1)
def load_schools():
    """All schools in the order the KBTU site lists them: code, name, name_ru, source, professors."""
    with DATA_FILE.open(encoding="utf-8") as file:
        return json.load(file)["schools"]


def school_name(code):
    """English name of a school, or the code itself for a code that is not in the file."""
    names = {school["code"]: school["name"] for school in load_schools()}
    return names.get(code, code)


def school_order(code):
    codes = [school["code"] for school in load_schools()]
    return codes.index(code) if code in codes else len(codes)


@lru_cache(maxsize=1)
def load_courses():
    """KBTU courses from the curricula and the elective catalog: [{"code", "title", "schools"}]."""
    with COURSES_FILE.open(encoding="utf-8") as file:
        return json.load(file)["courses"]
