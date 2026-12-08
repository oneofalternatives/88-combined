# stop-times

Lists every train's arrival and departure at one station, in book order. One
md table, one row per printed train column. See `SPEC.md`.

    B=books/1988-1989-workdays
    python3 tools/stop-times/stop_times.py $B/attempts/normalized-NN --dest $B/tools/stop-times/output/normalized-NN.md
    python3 tools/stop-times/stop_times.py $B/attempts/normalized-NN --dest $B/tools/stop-times/output/normalized-NN-ogre.md --station "Огре" --no2

The station name must match the cell exactly. `--station` defaults to `Рига-пасс.`.
Add `--table`, `--column` or `--train` to get the table number, the column
number or the raw train-number cell as a column. The no2 column (second
number, `6633/6644`) is hidden; a row with one fails, unless `--no2`.

Output goes in `books/<book>/tools/stop-times/output/`, one file per input
dir, named after it. For another station, add its name. Files there are
generated: run the tool again after correcting the book, don't edit them by
hand.

## Reject

If any cell can't be read, the tool writes nothing. It lists every such cell
and exits 1. A cell is named the way `validate.py` names it: `Огре (r4c6)` is
body row 4, cell 6, both counted from 0.

On `final-NN` the book's misprinted times are rejected. Run it on
`normalized-NN`, where they are fixed.

The tool reads every table in the book, to find runs that go on in a table
without the station. A merge mark `⟨…⟩` anywhere in the book rejects it.

## Notes

- Suburban pages: the train number comes from the header cell. Two-way and
  distance pages: from the caption.
- Caption parts without `№` (routes, `ЕЖЕДНЕВНО`) are skipped. `ДИЗЕЛЬНЫЙ`
  and a weekday note `(по вторникам, …)` mark every train on the page.
- Marks are short codes (`П`, `ДИЗ`, `вых`, `w2467`). Weekdays are digits,
  1 = Mon … 7 = Sun. The legend is at the end of the output.
- Each book lists its marks and what they mean in
  `books/<book>/tools/stop-times/marks.md`. The legend shows only those,
  with where the mark is printed and what it means. A mark not in the list
  rejects the book.
- A `б` after the number (бис, `6311б`) stays in `no`: a second train with
  that number on the same day.
- The marks mean what the book says they mean, and the books differ (`**`).
  `marks.md` quotes the book, or says the meaning isn't in it.
- A train name in `«…»` is dropped. `(По особому назначению)` gives `**`,
  in place of a printed `*`.
- Of a 3+4-digit pair (`6874/670`) only the 3-digit local number is kept,
  the one on the board.
- A column whose station cells are both blank gives no row.
- A train that goes round the station gives no row: a text note at the
  station (`До Саласпилс`), no time on one side of it, or `—/—` between the
  two ends of a bypass link (`BYPASSES`, for Riga `Яняварты` and `Ошкалны`).
- `from` and `to` are the first and last stop with a time in the column.
  If the run goes on in a table without the station (same number, starts
  with the stops the column ends with, same times there), they take its far
  end: 6413 is `Айзкраукле`—`Слока`, not `Лиелварде`—`Слока` (scans 48, 49),
  6868 is `Рига-пасс.`—`Лимбажи`, not `Звейниекциемс` (scans 60, 75). A table
  split over two pages, with the caption on both, is followed the same way:
  698 is `Рига-пасс.`—`Бигосово` (scan 95). Two tables with the station are
  never linked.
- Direction comes from the times. The printed `приб.`/`отпр.` order holds
  for bottom-up trains too.

Tests: `pytest tools/stop-times`.
