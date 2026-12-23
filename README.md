# Expense Tracker

A small command-line tool for recording expenses and seeing where the money goes.
It is written in Python, stores data in a local SQLite file and has no dependencies.

## Usage

Requires Python 3.9 or later.

```bash
python expense_tracker.py add 12.50 food --note "Lunch"
python expense_tracker.py add 30 transport --date 2026-12-01
python expense_tracker.py list --month 2026-12
python expense_tracker.py summary --month 2026-12
python expense_tracker.py export expenses.csv
python expense_tracker.py delete 1
```

Expenses are saved in `~/.expenses.db`. To use another file, put `--db PATH`
before the command or set the `EXPENSES_DB` environment variable.

## Design notes

- Amounts are stored as whole cents, which avoids floating-point rounding errors.
- Amounts have no currency, so use one currency per database.

## Tests

```bash
python -m unittest discover -s tests -t .
```

## License

MIT
