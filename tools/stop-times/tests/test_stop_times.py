"""stop_times.py on small hand-made scan files.

The files are written here, in the final-NN format, so the tool's tests need
nothing from the pipeline's tests/ or scripts/ beyond what the tool imports.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stop_times as st  # noqa: E402

RIGA = "Рига-пасс."


# ------------------------------------------------------------------ builders
def book_table(rows, header_count=1):
    """A table in the final-NN format: aligned cells, "=" under the head."""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    w = [max(len(r[i]) for r in rows) for i in range(width)]

    def line(r):
        return "| " + " | ".join(c.ljust(x) for c, x in zip(r, w)) + " |"

    rule = "|" + "|".join("=" * (x + 2) for x in w) + "|"
    return "\n".join([line(r) for r in rows[:header_count]] + [rule]
                     + [line(r) for r in rows[header_count:]])


def suburban_table(stations, *trains):
    """trains: per train, (arr, dep) per station. Numbered 6001, 6003, ..."""
    rows = [["№ поездов"], ["Разд. пункты"]]
    for k in range(len(trains)):
        rows[0] += [str(6001 + 2 * k), ""]
        rows[1] += ["приб.", "отпр."]
    for i, station in enumerate(stations):
        rows.append([station] + [c for t in trains for c in t[i]])
    return book_table(rows, header_count=2)


def scan_file(scan, halves, folios):
    """Text of scan-NN.md. halves: [(shape, [paragraph or table])]."""
    out = ["---", f"scan: {scan}", f"kind: {'spread' if len(halves) == 2 else 'cover'}",
           f"folios: [{', '.join(map(str, folios))}]",
           f"shapes: [{', '.join(s for s, _ in halves)}]", "---", ""]
    for (_, parts), folio in zip(halves, folios):
        out += [f"## page {folio}", ""]
        for p in parts:
            out += [p, ""]
    return "\n".join(out)


ALL_MARKS = ["Д", "ДР", "*", "**", "***", "вых", "ДИЗ", "П", "w…"]


def marks_md(*rows):
    """A book's marks.md: a title, a line, then the table (first row on line 7)."""
    return ("# Marks\n\nWhat they mean.\n\n| mark | meaning |\n| ---- | ------- |\n"
            + "".join(f"| {m} | {t} |\n" for m, t in rows))


@pytest.fixture
def write_book(tmp_path):
    """Write one scan file into a book's attempts/normalized-01, next to a
    marks.md with every code; return the dir."""
    d = tmp_path / "books" / "b" / "attempts" / "normalized-01"
    d.mkdir(parents=True)
    tool = tmp_path / "books" / "b" / "tools" / "stop-times"
    tool.mkdir(parents=True)
    (tool / "marks.md").write_text(marks_md(*[(f"`{m}`", f"means {m}") for m in ALL_MARKS]))

    def write(scan, halves, folios=None):
        folios = folios or [2 * scan - 4, 2 * scan - 3][:len(halves)]
        (d / f"scan-{scan:02d}.md").write_text(scan_file(scan, halves, folios))
        return d
    return write


# ------------------------------------------------------------------ helpers
def rows_of(d, station=RIGA):
    rows, errors = st.stop_times(d, station)
    assert errors == []
    return rows


def errors_of(d, station=RIGA):
    rows, errors = st.stop_times(d, station)
    assert errors
    return errors


def two_way(caption, rows):
    head = ["Прибытие", "Отправление", "Раздельные пункты", "Прибытие", "Отправление"]
    return ("two-way", [caption, book_table([head] + rows)])


def distance(caption, rows):
    head = ["Раздельные пункты", "Расстояние км", "приб.", "отпр.", "приб.", "отпр."]
    return ("distance", [caption, book_table([head] + rows)])


# ------------------------------------------------------------------ cells
@pytest.mark.parametrize("text,kind", [
    ("07.44,5", "time"), ("24.00", "time"), ("24.01", "bad"), ("71.54", "bad"),
    ("0,52", "bad"), ("06.31,2", "bad"), ("—", "pass"), ("", "blank"),
    ("Вецаки", "note"), ("До Саласпилс", "note"),
])
def test_cell_kind(text, kind):
    assert st.cell_kind(text) == kind


@pytest.mark.parametrize("arr,dep,status", [
    ("10.00", "10.05", "stops"), ("—", "10.05", "stops"), ("10.00", "", "stops"),
    ("—", "—", "passes"), ("Вецаки", "", "note"), ("", "", None),
])
def test_status(arr, dep, status):
    assert st.status_of(arr, dep) == status


@pytest.mark.parametrize("arr,dep", [("—", ""), ("Вецаки", "10.00"), ("Вецаки", "—")])
def test_status_without_a_rule(arr, dep):
    with pytest.raises(st.Reject):
        st.status_of(arr, dep)


# ------------------------------------------------------------------ trains
@pytest.mark.parametrize("text,caption,want", [
    ("6501", False, ("6501", "", set())),
    ("6501 Д", False, ("6501", "", {"Д"})),
    ("6481 ДР", False, ("6481", "", {"ДР"})),
    ("6317* Д", False, ("6317", "", {"*", "Д"})),
    ("6431**", False, ("6431", "", {"**"})),
    ("6633/6644", False, ("6633", "6644", set())),
    ("6305***", False, ("6305", "", {"***"})),
    ("6311б", False, ("6311б", "", set())),
    ("6602б*", False, ("6602б", "", {"*"})),
    ("6325б***", False, ("6325б", "", {"***"})),
    ("По выходным дням 6848 ДР", False, ("6848", "", {"weekends", "ДР"})),
    ("п. № 606", True, ("606", "", set())),
    ("Пригородный п. № 6805* ДР", True, ("6805", "", {"Пригородный", "*", "ДР"})),
    ("п. № 698/6314", True, ("698", "", set())),
    ("п. № 6874/670", True, ("670", "", set())),
    ("п. № 898 ДР «СНЕЖОК»", True, ("898", "", {"ДР"})),
    ("Пригородный п. № 6805* ДР (По особому назначению)", True,
     ("6805", "", {"Пригородный", "**", "ДР"})),
])
def test_parse_train(text, caption, want):
    assert st.parse_train(text, caption) == want


@pytest.mark.parametrize("text,caption", [
    ("", False), ("Д", False), ("6501 Д x", False), ("6501Д", False),
    ("6501****", False), ("6501бб", False),
    ("п. № 898 ДР (По заявкам)", True), ("п. № 898 «СНЕЖОК» ДР", True),
    ("Пригодный п. №", True), ("606", True),
])
def test_parse_train_rejects(text, caption):
    with pytest.raises(st.Reject):
        st.parse_train(text, caption)


# ------------------------------------------------------------------ suburban
def test_suburban_rows_in_book_order(write_book):
    stations = ["Огре", RIGA, "Засулаукс"]
    t = suburban_table(stations,
                       [("—", "10.00"), ("10.30", "10.35"), ("10.45", "—")],
                       [("—", "10.10"), ("—", "—"), ("10.25", "—")],
                       [("", ""), ("", ""), ("", "")],
                       [("—", "11.00"), ("Вецаки", ""), ("", "")])
    d = write_book(3, [("suburban", [t]), ("suburban", [t])])
    rows = rows_of(d)
    assert [(r["page"], r["column"], r["number"], r["status"]) for r in rows] == [
        ("2", "1", "6001", "stops"), ("2", "2", "6003", "passes"),
        ("3", "1", "6001", "stops"), ("3", "2", "6003", "passes")]
    first = rows[0]
    assert (first["arrival"], first["departure"]) == ("10.30", "10.35")
    assert (first["from"], first["to"]) == ("Огре", "Засулаукс")


@pytest.mark.parametrize("note", ["Вецаки", "До Саласпилс"])
def test_note_at_the_station_gives_no_row(write_book, note):
    # A route note in the station's time cell: the train goes round the
    # station, it neither stops nor passes through.
    t = suburban_table(["Огре", RIGA, "Ошкалны"],
                       [("—", "11.00"), (note, ""), ("11.30", "—")],
                       [("—", "12.00"), ("12.30", "—"), ("", "")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    assert [r["number"] for r in rows_of(d)] == ["6003"]


def test_dashes_outside_the_timed_run_give_no_row(write_book):
    # Riga printed first, the train timed only below it: it starts beyond
    # Riga (Ошкалны) or comes in on a link that skips it.
    t = suburban_table([RIGA, "Ошкалны", "Браса"],
                       [("—", "—"), ("—", "09.10"), ("09.14", "—")],
                       [("—", "—"), ("—", "—"), ("—", "—")],
                       [("—", "10.00"), ("10.05", "10.06"), ("10.10", "—")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    assert [r["number"] for r in rows_of(d)] == ["6005"]


def test_dashes_between_bypass_ends_give_no_row(write_book):
    # Яняварты is printed above Riga, Ошкалны below; the link between them
    # skips Riga. Another pair of ends is a real run through Riga.
    t = suburban_table(["Яняварты", RIGA, "Ошкалны"],
                       [("—", "04.20"), ("—", "—"), ("04.28", "—")])
    u = suburban_table(["Засулаукс", RIGA, "Ошкалны"],
                       [("—", "04.20"), ("—", "—"), ("04.28", "—")])
    d = write_book(3, [("suburban", [t]), ("suburban", [u])])
    assert [(r["page"], r["status"]) for r in rows_of(d)] == [("3", "passes")]


def test_station_never_matches_a_substring(write_book):
    t = suburban_table(["Рига Пречу", "Рига-пасс. 2"], [("10.00", "10.01"), ("10.05", "—")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    assert rows_of(d) == []
    assert rows_of(d, "Рига Пречу")[0]["arrival"] == "10.00"


def test_marks_and_renumbering_from_the_header(write_book):
    rows = [["№ поездов", "6633/6644", "", "По выходным дням 6848 ДР", ""],
            ["Разд. пункты", "приб.", "отпр.", "приб.", "отпр."],
            [RIGA, "—", "10.00", "—", "11.00"]]
    d = write_book(3, [("suburban", [book_table(rows, header_count=2)])], folios=[2])
    a, b = rows_of(d)
    assert (a["number"], a["number2"], a["marks"]) == ("6633", "6644", "")
    assert (b["number"], b["number2"], b["marks"]) == ("6848", "", "ДР, вых")
    assert b["train"] == "По выходным дням 6848 ДР"


def test_times_kept_as_printed(write_book):
    # Across midnight; the column is long enough for the direction fit to
    # see one wrap down the page against several up it.
    t = suburban_table(["Икшкиле", "Саулкалне", "Саласпилс", "Доле", RIGA],
                       [("23.55,5", "23.56"), ("23.59,5", "24.00"),
                        ("00.03,5", "00.04,5"), ("00.06", "00.06,5"),
                        ("00.30", "00.40,5")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    r = rows_of(d)[0]
    assert (r["arrival"], r["departure"], r["to"]) == ("00.30", "00.40,5", RIGA)


def test_blank_time_becomes_a_dash(write_book):
    t = suburban_table(["Доле", RIGA], [("09.50", "09.51"), ("10.00", "")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    r = rows_of(d)[0]
    assert (r["arrival"], r["departure"], r["status"]) == ("10.00", "—", "stops")


# ------------------------------------------------------------------ whole runs
def test_run_goes_on_in_a_table_without_the_station(write_book):
    # As scans 48, 49: Лиелварде—Айзкраукле printed apart from Riga. 6001
    # goes on (same times at Лиелварде), 6003 is another train by that
    # number (times don't match), 6005 comes in from Айзкраукле.
    riga = suburban_table([RIGA, "Огре", "Лиелварде"],
                          [("—", "10.00"), ("10.30", "10.31"), ("11.00", "—")],
                          [("—", "12.00"), ("12.30", "12.31"), ("13.00", "—")],
                          [("15.00", "—"), ("14.30", "14.31"), ("—", "14.00")])
    far = suburban_table(["Лиелварде", "Скривери", "Айзкраукле"],
                         [("11.00", "11.01"), ("11.20", "11.21"), ("11.30", "—")],
                         [("17.00", "17.01"), ("17.20", "17.21"), ("17.30", "—")],
                         [("13.59", "14.00"), ("13.40", "13.41"), ("—", "13.30")])
    write_book(3, [("suburban", [riga])], folios=[2])
    d = write_book(4, [("suburban", [far])], folios=[4])
    assert [(r["number"], r["from"], r["to"]) for r in rows_of(d)] == [
        ("6001", RIGA, "Айзкраукле"), ("6003", RIGA, "Лиелварде"),
        ("6005", "Айзкраукле", RIGA)]


def test_run_goes_on_in_a_table_that_overlaps_it(write_book):
    # As scans 60, 75: Riga—Звейниекциемс, then Саулкрасты—Лимбажи printed
    # apart, two stops shared, Кишупе passed in both. 6003 shares the stops
    # but not the times: another train.
    riga = suburban_table([RIGA, "Саулкрасты", "Кишупе", "Звейниекциемс"],
                          [("—", "09.18"), ("10.14", "10.15"), ("—", "—"), ("10.20,5", "10.21")],
                          [("—", "12.00"), ("12.30", "12.31"), ("—", "—"), ("12.40", "—")])
    far = suburban_table(["Саулкрасты", "Кишупе", "Звейниекциемс", "Лимбажи"],
                         [("10.14", "10.15"), ("—", "—"), ("10.20,5", "10.21"), ("11.09", "—")],
                         [("13.30", "13.31"), ("—", "—"), ("13.40", "13.41"), ("14.30", "—")])
    write_book(3, [("suburban", [riga])], folios=[2])
    d = write_book(4, [("suburban", [far])], folios=[4])
    assert [(r["number"], r["to"]) for r in rows_of(d)] == [
        ("6001", "Лимбажи"), ("6003", "Звейниекциемс")]


def test_tables_with_the_station_are_never_linked(write_book):
    # Елгава—Riga and Riga—Лиелварде in two chapters: each row as printed,
    # only Лиелварде—Айзкраукле, without Riga, extends one. There only the
    # departure agrees: still the same train.
    a = suburban_table(["Елгава", RIGA], [("—", "09.00"), ("09.50", "10.00")])
    b = suburban_table([RIGA, "Лиелварде"], [("09.50", "10.00"), ("11.00", "11.02")])
    c = suburban_table(["Лиелварде", "Айзкраукле"], [("11.01", "11.02"), ("11.30", "—")])
    write_book(3, [("suburban", [a]), ("suburban", [b])])
    d = write_book(4, [("suburban", [c])], folios=[6])
    assert [(r["page"], r["from"], r["to"]) for r in rows_of(d)] == [
        ("2", "Елгава", RIGA), ("3", RIGA, "Айзкраукле")]


def test_table_split_over_two_pages(write_book):
    # As scan 95: Рига—Бигосово on pages 186, 187, the caption printed on
    # both, no stop shared. The bottom-up train goes on to the page before.
    cap = "п. № 698/6314 · ДИЗЕЛЬНЫЙ · п. № 6311/697"
    a = distance(cap, [
        [RIGA, "922,8", "—", "16.55", "10.16", "—"],
        ["Ниедрица", "451,1", "21.40", "21.43", "05.35", "05.36"],
    ])
    b = distance(cap, [
        ["Индра", "459,3", "21.51", "21.54", "05.24", "05.27"],
        ["Бигосово", "472,8", "22.10", "—", "—", "05.05"],
    ])
    d = write_book(3, [a, b], folios=[186, 187])
    assert [(r["number"], r["from"], r["to"]) for r in rows_of(d)] == [
        ("698", RIGA, "Бигосово"), ("697", "Бигосово", RIGA)]


def test_page_without_the_caption_is_not_linked(write_book):
    a = distance("п. № 698 · п. № 697", [
        [RIGA, "922,8", "—", "16.55", "10.16", "—"],
        ["Ниедрица", "451,1", "21.40", "—", "—", "05.36"],
    ])
    b = distance("п. № 698 · п. № 697 · Рига—Бигосово", [
        ["Индра", "459,3", "21.51", "—", "—", "05.27"],
    ])
    d = write_book(3, [a, b], folios=[186, 187])
    assert [r["to"] for r in rows_of(d)] == ["Ниедрица", RIGA]


def test_run_going_on_in_two_columns_rejects(write_book):
    a = suburban_table([RIGA, "Лиелварде"], [("—", "10.00"), ("11.00", "—")])
    b = suburban_table(["Лиелварде", "Айзкраукле"], [("11.00", "11.01"), ("11.30", "—")])
    write_book(3, [("suburban", [a])], folios=[2])
    d = write_book(4, [("suburban", [b]), ("suburban", [b])])
    assert "train 6001 goes on in 2 columns" in errors_of(d)[0]


# ------------------------------------------------------------------ captions
def test_two_way_caption_and_bottom_up_train(write_book):
    page = two_way("Пригородный п. № 6802 ДР · п. № 6801 ДР", [
        ["—", "04.30", RIGA, "06.30", "—"],
        ["04.34", "04.35", "Ваг. парк", "06.23,5", "06.25"],
        ["04.41", "—", "Яняварты", "—", "06.16"],
    ])
    d = write_book(3, [page], folios=[2])
    down, up = rows_of(d)
    assert (down["number"], down["marks"]) == ("6802", "ДР, П")
    assert (down["from"], down["to"]) == (RIGA, "Яняварты")
    assert (up["number"], up["marks"]) == ("6801", "ДР")
    assert (up["from"], up["to"]) == ("Яняварты", RIGA)
    assert (up["arrival"], up["departure"]) == ("06.30", "—")


def test_distance_caption_marks_every_train_diesel(write_book):
    page = distance("п. № 698/6314 · ДИЗЕЛЬНЫЙ · п. № 6311/697\n\nРига—Бигосово · Бигосово—Рига", [
        [RIGA, "922,8", "—", "16.55", "10.16", "—"],
        ["Огре", "888,5", "17.30", "17.31", "09.40", "09.41"],
    ])
    d = write_book(3, [page], folios=[2])
    a, b = rows_of(d)
    assert (a["number"], a["number2"], a["marks"]) == ("698", "", "ДИЗ")
    assert (b["number"], b["number2"], b["marks"]) == ("697", "", "ДИЗ")
    assert b["from"] == "Огре"


def test_weekday_note_marks_every_train_on_the_page(write_book):
    # As page 192: the days under the route name, the train numbers in the
    # table head. The days come last in the marks, as digits.
    t = suburban_table([RIGA, "Елгава"], [("—", "06.36"), ("07.13", "—")],
                       [("21.47", "—"), ("—", "21.10")]).replace("6001 ", "6001 Д")
    cap = "Рига—Вентспилс\n\n(через Елгаву, Тукумс)\n\n(по вторникам, четвергам, субботам, воскресеньям)"
    d = write_book(3, [("suburban", [cap, t])], folios=[2])
    assert [(r["number"], r["marks"]) for r in rows_of(d)] == [
        ("6001", "Д, w2467"), ("6003", "w2467")]


def test_route_note_is_not_a_weekday_note(write_book):
    t = suburban_table([RIGA], [("—", "06.36")])
    d = write_book(3, [("suburban", ["Рига—Вентспилс · (через Слоку, Тукумс)", t])], folios=[2])
    assert [r["marks"] for r in rows_of(d)] == [""]


@pytest.mark.parametrize("note", ["(по вторникам, праздникам)", "(по четвергам"])
def test_weekday_note_with_a_word_not_a_day_rejects(write_book, note):
    t = suburban_table([RIGA], [("—", "06.36")])
    d = write_book(3, [("suburban", [note, t])], folios=[2])
    assert errors_of(d) == [f"scan 3, page 2, table 1: not a weekday note: {note}"]


def test_two_weekday_notes_reject(write_book):
    t = suburban_table([RIGA], [("—", "06.36")])
    d = write_book(3, [("suburban", ["(по средам) · (по пятницам)", t])], folios=[2])
    assert "2 weekday notes in the caption" in errors_of(d)[0]


def test_caption_skips_pairs_without_times(write_book):
    head = ["Раздельные пункты", "Расстояние км"] + ["приб.", "отпр."] * 3
    page = ("distance", ["п. № 606 · п. № 605", book_table([head] + [
        [RIGA, "922,8", "—", "15.20", "", "", "09.10", ""],
        ["Огре", "888,5", "15.54", "15.55", "", "", "08.21", "08.23"],
    ])])
    d = write_book(3, [page], folios=[2])
    assert [(r["column"], r["number"]) for r in rows_of(d)] == [("1", "606"), ("3", "605")]


def test_caption_count_mismatch_rejects(write_book):
    page = two_way("п. № 6802", [["—", "04.30", RIGA, "—", "07.10"]])
    d = write_book(3, [page], folios=[2])
    assert "caption names 1 trains" in errors_of(d)[0]


# ------------------------------------------------------------------ rejects
def test_every_bad_cell_is_listed(write_book):
    t = suburban_table(["Огре", RIGA], [("0,52", "10.00"), ("71.54", "—")],
                       [("10.00", "10.01"), ("Вецаки", "11.00")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    errs = errors_of(d)
    assert len(errs) == 3
    assert "Огре (r0c1): «0,52» is not a time" in errs[0]
    assert "«71.54» is not a time" in errs[1]
    assert "no rule for this pair" in errs[2]


def test_leftover_train_text_rejects(write_book):
    page = two_way("п. № 898 ДР (По заявкам) · п. № 6806 ДР",
                   [["—", "07.10", RIGA, "—", "08.25"]])
    d = write_book(3, [page], folios=[2])
    assert errors_of(d) == ['scan 3, page 2, table 1, column 1: left over '
                            '"(По заявкам)" in train cell "п. № 898 ДР (По заявкам)"']


def test_merge_mark_rejects(write_book):
    t = suburban_table([RIGA], [("—", "⟨10.00 ¦ 10.08⟩")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    assert any("merge mark ⟨10.00 ¦ 10.08⟩" in e for e in errors_of(d))


def test_unknown_shape_rejects(write_book):
    t = suburban_table([RIGA], [("—", "10.00")])
    d = write_book(3, [("odd", [t])], folios=[2])
    assert "no rule for it" in errors_of(d)[0]


# ------------------------------------------------------------------ main
def test_main_writes_an_aligned_table(write_book, tmp_path):
    t = suburban_table(["Огре", RIGA], [("—", "10.00"), ("10.30", "—")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    dest = tmp_path / "out.md"
    assert st.main([str(d), "--dest", str(dest)]) == 0
    text = dest.read_text()
    table = [ln for ln in text.split("\n\n")[2].splitlines()]
    assert len({len(ln) for ln in table}) == 1
    assert set(table[1]) <= set("|=")
    assert table[0].split("|")[3].strip() == "no"
    assert table[2].split("|")[3].strip() == "6001"


def marks_file(d):
    return d.parent.parent / "tools" / "stop-times" / "marks.md"


def legend(dest):
    """[(mark, placement, meaning)] after the legend's head."""
    head, legend = dest.read_text().split("## Marks\n\n")
    lines = legend.splitlines()
    assert len({len(ln) for ln in lines}) == 1
    assert [c.strip() for c in lines[0].split("|")[1:-1]] == ["mark", "placement", "meaning"]
    return [tuple(c.strip() for c in ln.split("|")[1:-1]) for ln in lines[2:]]


def test_main_ends_with_the_marks_legend(write_book, tmp_path):
    t = suburban_table(["Огре", RIGA], [("—", "10.00"), ("10.30", "—")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    dest = tmp_path / "out.md"
    assert st.main([str(d), "--dest", str(dest)]) == 0
    assert [m for m, _, _ in legend(dest)] == ALL_MARKS


def test_legend_holds_the_first_table_in_legend_order(write_book, tmp_path):
    t = suburban_table(["Огре", RIGA], [("—", "10.00"), ("10.30", "—")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    marks_file(d).write_text(
        "# Marks\n\n| mark  | source  | meaning       |\n|-|-|-|\n"
        "| `***` | scan 04 | when needed   |\n| ДР    |         | diesel        |\n"
        "| `w…`  |         | on these days |\n\n## Notes\n\n"
        "| mark | meaning |\n| - | - |\n| `Д` | not this one |\n")
    dest = tmp_path / "out.md"
    assert st.main([str(d), "--dest", str(dest)]) == 0
    assert legend(dest) == [
        ("ДР", "`ДР` after the train number", "diesel"),
        ("***", "`***` after the train number", "when needed"),
        ("w…", "`(по вторникам, …)` in the caption", "on these days")]


def test_mark_not_in_marks_md_writes_nothing(write_book, tmp_path, capsys):
    rows = [["№ поездов", "6001***", "", "6003", ""],
            ["Разд. пункты", "приб.", "отпр.", "приб.", "отпр."],
            [RIGA, "—", "10.00", "—", "11.00"]]
    d = write_book(3, [("suburban", [book_table(rows, header_count=2)])], folios=[2])
    marks_file(d).write_text(marks_md(("`*`", "one"), ("`**`", "two")))
    dest = tmp_path / "out.md"
    assert st.main([str(d), "--dest", str(dest)]) == 1
    assert not dest.exists()
    assert ("scan 3, page 2: train 6001 has mark ***, not in marks.md"
            in capsys.readouterr().err)


def test_weekday_mark_checked_as_w(write_book, tmp_path, capsys):
    t = suburban_table(["Огре", RIGA], [("—", "10.00"), ("10.30", "—")])
    d = write_book(3, [("suburban", ["(по вторникам, субботам)", t])], folios=[2])
    marks_file(d).write_text(marks_md(("`*`", "one")))
    dest = tmp_path / "out.md"
    assert st.main([str(d), "--dest", str(dest)]) == 1
    assert "has mark w…, not in marks.md" in capsys.readouterr().err


@pytest.mark.parametrize("text, error", [
    (marks_md(("`*`", "one"), ("`****`", "four")), "marks.md:8: «****» is not a mark code"),
    (marks_md(("`*`", "one"), ("`**`", "")), "marks.md:8: no meaning for **"),
    (marks_md(("`*`", "one"), ("`*`", "again")), "marks.md:8: * listed twice"),
    (marks_md(("`*`", "one")) + "| `**` | two | three |\n", "marks.md:8: 3 cells, the head has 2"),
    ("# Marks\n\nnone yet\n", "marks.md: no table"),
    ("| code | text |\n| - | - |\n| `*` | one |\n", "marks.md:1: no mark and meaning columns"),
])
def test_bad_marks_md_writes_nothing(write_book, tmp_path, capsys, text, error):
    t = suburban_table(["Огре", RIGA], [("—", "10.00"), ("10.30", "—")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    marks_file(d).write_text(text)
    dest = tmp_path / "out.md"
    assert st.main([str(d), "--dest", str(dest)]) == 1
    assert error in capsys.readouterr().err


def test_no_marks_md_writes_nothing(write_book, tmp_path, capsys):
    t = suburban_table(["Огре", RIGA], [("—", "10.00"), ("10.30", "—")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    marks_file(d).unlink()
    dest = tmp_path / "out.md"
    assert st.main([str(d), "--dest", str(dest)]) == 1
    assert not dest.exists()
    assert "no marks.md for this book" in capsys.readouterr().err


@pytest.mark.parametrize("flags, head", [
    (["--train"], ["sc", "pg", "train", "no"]),
    (["--table"], ["sc", "pg", "table", "no"]),
    (["--column", "--table"], ["sc", "pg", "table", "column", "no"]),
])
def test_main_flags_add_columns(write_book, tmp_path, flags, head):
    t = suburban_table(["Огре", RIGA], [("—", "10.00"), ("10.30", "—")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    dest = tmp_path / "out.md"
    assert st.main([str(d), "--dest", str(dest), *flags]) == 0
    table = [ln for ln in dest.read_text().splitlines() if ln.startswith("|")]
    assert [c.strip() for c in table[0].split("|")[1:len(head) + 1]] == head


def test_main_hides_no2_unless_asked(write_book, tmp_path):
    t = suburban_table(["Огре", RIGA], [("—", "10.00"), ("10.30", "—")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    dest = tmp_path / "out.md"
    for flags, head in [([], ["sc", "pg", "no", "marks"]),
                        (["--no2"], ["sc", "pg", "no", "no2"])]:
        assert st.main([str(d), "--dest", str(dest), *flags]) == 0
        table = [ln for ln in dest.read_text().splitlines() if ln.startswith("|")]
        assert [c.strip() for c in table[0].split("|")[1:5]] == head


def test_main_no2_without_the_flag_writes_nothing(write_book, tmp_path, capsys):
    rows = [["№ поездов", "6633/6644", ""],
            ["Разд. пункты", "приб.", "отпр."],
            [RIGA, "—", "10.00"]]
    d = write_book(3, [("suburban", [book_table(rows, header_count=2)])], folios=[2])
    dest = tmp_path / "out.md"
    dest.write_text("old")
    assert st.main([str(d), "--dest", str(dest)]) == 1
    assert dest.read_text() == "old"
    assert "train 6633 has no2 6644, add --no2 to show it" in capsys.readouterr().err
    assert st.main([str(d), "--dest", str(dest), "--no2"]) == 0


def test_main_on_reject_writes_nothing(write_book, tmp_path, capsys):
    t = suburban_table([RIGA], [("—", "0,52")])
    d = write_book(3, [("suburban", [t])], folios=[2])
    dest = tmp_path / "out.md"
    dest.write_text("old")
    assert st.main([str(d), "--dest", str(dest)]) == 1
    assert dest.read_text() == "old"
    assert "«0,52» is not a time" in capsys.readouterr().err
