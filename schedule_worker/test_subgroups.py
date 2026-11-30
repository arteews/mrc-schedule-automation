"""Explicit subgroup selection controls real lesson times and all downstream outputs."""
import copy
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

import parser
import worker

first = "Практика 1 подгруппа\n09:50-15:20\nПреподаватель А\nауд 103"
second = "Практика 2 подгруппа\n08:30-13:30\nПреподаватель Б\nкорпус 7 ауд 504"
columns = list(range(0, 801, 100))
image = Image.new("L", (800, 120), 255)


class Page:
    width, height = 800, 120

    def crop(self, bounds):
        return SimpleNamespace(extract_text=lambda: first if bounds[0] == 100 else second)


with patch.object(parser, "_cell_boundaries", return_value=[100, 450, 800]), \
        patch.object(parser, "_cell_vertical_span", return_value=(20, 100)):
    lessons = parser._parse_row(Page(), image, 20, 100, columns)
assert len(lessons) == 1, "Only the configured second subgroup must remain"
practice = lessons[0]
assert practice.subgroup == 2
assert (practice.start, practice.end) == ("08:30", "13:30")
assert (practice.period, practice.last_period, practice.half) == (1, 3, None)
assert practice.teacher == "Преподаватель Б" and practice.room == "корпус 7 ауд 504"

for title in ("Практика 2-я подгруппа", "Практика подгруппа 2", "Практика 2 подгруппы",
              "Практика 2 п/г", "Практика II подгруппа"):
    parsed = parser._parse_lesson(f"{title}\n08:30-13:30\nПреподаватель Б\n504", 4, 7)
    assert parsed.subgroup == 2, title
    assert (parsed.period, parsed.last_period) == (1, 3), title

# Explicit short/half lessons belong to their actual time, rather than the
# unrelated table column used to position the subgroup's label.
short = parser._parse_lesson("2 подгруппа: Семинар\n13:40-14:00\nПреподаватель Б\n204", 6, 6)
assert (short.period, short.last_period, short.half) == (4, 4, 1)
second_half = parser._parse_lesson("2 подгруппа: Семинар\n14:35-15:20\nПреподаватель Б\n204", 6, 6)
assert (second_half.period, second_half.last_period, second_half.half) == (4, 4, 2)

general = parser._parse_lesson("Предмет\nПреподаватель В\n301", 5, 5)
assert general.subgroup is None
assert (general.start, general.end) == parser.PERIODS[4]
with patch.object(parser, "_cell_boundaries", return_value=[100, 450, 800]), \
        patch.object(parser, "_cell_vertical_span", return_value=(20, 100)):
    selected_first = parser._parse_row(Page(), image, 20, 100, columns, subgroup=1)
    assert len(selected_first) == 1 and selected_first[0].subgroup == 1
    all_groups = parser._parse_row(Page(), image, 20, 100, columns, subgroup=None)
    assert len(all_groups) == 2
    with patch.object(Page, "crop", return_value=SimpleNamespace(extract_text=lambda: "Предмет\nПреподаватель В\n301")):
        shared = parser._parse_row(Page(), image, 20, 100, columns, subgroup=2)
        assert len(shared) == 2 and all(lesson.subgroup is None for lesson in shared)

schedule = {"date": "2030-10-15", "group": "1К0000", "lessons": [practice.to_dict()]}
payload = worker.calendar_payload(schedule)
assert payload["start"].endswith("T08:30:00+03:00")
assert payload["end"].endswith("T13:30:00+03:00")
assert "09:50" not in worker.format_tomorrow_html(schedule)
assert "15:20" not in worker.format_tomorrow_html(schedule)
assert worker.lesson_breaks(schedule["lessons"]) == []
assert len(worker.reminder_candidates(schedule["lessons"], datetime(2030,10,15,13,15,tzinfo=worker.TZ))) == 1
assert worker.reminder_candidates(schedule["lessons"], datetime(2030,10,15,15,5,tzinfo=worker.TZ)) == []

# Changes to the excluded subgroup must not affect change detection.
with patch.object(parser, "_cell_boundaries", return_value=[100, 450, 800]), \
        patch.object(parser, "_cell_vertical_span", return_value=(20, 100)):
    first = first.replace("ауд 103", "ауд 999")
    updated = copy.deepcopy(schedule)
    updated["lessons"] = [lesson.to_dict() for lesson in parser._parse_row(Page(), image, 20, 100, columns)]
assert worker.notification_signature(schedule) == worker.notification_signature(updated)

print("subgroup selection, times, calendar and reminders: ok")
