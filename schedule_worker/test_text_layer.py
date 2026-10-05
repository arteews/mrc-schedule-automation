"""Embedded PDF text avoids OCR confusion in Cyrillic course abbreviations."""
from unittest.mock import patch

from PIL import Image

import parser

image = Image.new("L", (200, 100), 255)
embedded = "КПиЯП\nПреподаватель А\n406а"
with patch.object(parser, "_ocr", return_value="Kina\nПреподаватель А\n406a") as ocr:
    raw = parser._cell_text(image, embedded)
    lesson = parser._parse_lesson(raw, 5, 5)
    assert lesson.subject == "КПиЯП"
    assert lesson.teacher == "Преподаватель А" and lesson.room == "406а"
    ocr.assert_not_called()

with patch.object(parser, "_ocr", return_value=embedded) as ocr:
    for invalid in ("", "  \n ", "(cid:17)(cid:34)", "КП\ufffdЯП", "\ue001\ue002", "406"):
        assert parser._cell_text(image, invalid) == embedded
    assert ocr.call_count == 6

short = parser._parse_lesson("13:10-13:30\nИнформац\nионный час\nПреподаватель Б\nа/з", 3, 3, half=2)
assert short.subject == "Информационный час"
assert (short.start, short.end, short.room) == ("13:10", "13:30", "а/з")
assert short.explicit_time
practice = parser._parse_lesson("Практика\n09:50-15:20\nПреподаватель В\n101", 2, 4)
assert practice.subject == "Практика" and (practice.start, practice.end) == ("09:50", "15:20")
print("PDF text layer and OCR fallback checks: ok")
