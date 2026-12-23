"""A small command-line expense tracker backed by SQLite."""

import argparse
import csv
import os
import sqlite3
import sys
from contextlib import closing
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

DEFAULT_DB = Path.home() / ".expenses.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spent_on TEXT NOT NULL,
    cents INTEGER NOT NULL CHECK (cents > 0),
    category TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT ''
)
"""


def parse_amount(text):
    """Convert '12.50' to 1250. Whole cents avoid rounding errors."""
    try:
        cents = Decimal(text) * 100
        valid = cents.is_finite() and cents > 0 and cents == int(cents)
    except InvalidOperation:
        valid = False
    if not valid:
        raise argparse.ArgumentTypeError(
            f"{text!r} is not a positive amount with at most two decimals"
        )
    return int(cents)


def parse_date(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d").date().isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a YYYY-MM-DD date")


def parse_month(text):
    try:
        return datetime.strptime(text, "%Y-%m").strftime("%Y-%m")
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a YYYY-MM month")


def parse_category(text):
    category = text.strip().lower()
    if not category:
        raise argparse.ArgumentTypeError("category cannot be empty")
    return category


def format_amount(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def connect(path):
    db = sqlite3.connect(path)
    db.execute(SCHEMA)
    return db


def add_expense(db, cents, category, spent_on, note=""):
    with db:
        return db.execute(
            "INSERT INTO expenses (spent_on, cents, category, note) VALUES (?, ?, ?, ?)",
            (spent_on, cents, category, note),
        ).lastrowid


def list_expenses(db, month=None):
    return db.execute(
        "SELECT id, spent_on, cents, category, note FROM expenses "
        "WHERE ? IS NULL OR substr(spent_on, 1, 7) = ? ORDER BY spent_on, id",
        (month, month),
    ).fetchall()


def delete_expense(db, expense_id):
    with db:
        cursor = db.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        return cursor.rowcount > 0


def summarize(db, month):
    return db.execute(
        "SELECT category, SUM(cents) FROM expenses WHERE substr(spent_on, 1, 7) = ? "
        "GROUP BY category ORDER BY SUM(cents) DESC, category",
        (month,),
    ).fetchall()


def export_csv(db, path, month=None):
    rows = list_expenses(db, month)
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "date", "amount", "category", "note"])
        for id_, spent_on, cents, category, note in rows:
            writer.writerow([id_, spent_on, format_amount(cents), category, note])
    return len(rows)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--db",
        default=os.environ.get("EXPENSES_DB", DEFAULT_DB),
        help="database file (default: $EXPENSES_DB or ~/.expenses.db)",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="record an expense")
    add.add_argument("amount", type=parse_amount)
    add.add_argument("category", type=parse_category)
    add.add_argument("--note", default="")
    add.add_argument("--date", type=parse_date, default=date.today().isoformat())

    show = commands.add_parser("list", help="list expenses")
    show.add_argument("--month", type=parse_month)

    summary = commands.add_parser("summary", help="monthly totals by category")
    summary.add_argument(
        "--month", type=parse_month, default=date.today().strftime("%Y-%m")
    )

    delete = commands.add_parser("delete", help="delete an expense by id")
    delete.add_argument("id", type=int)

    export = commands.add_parser("export", help="export expenses to CSV")
    export.add_argument("file")
    export.add_argument("--month", type=parse_month)
    return parser


def run(args, db):
    if args.command == "add":
        id_ = add_expense(db, args.amount, args.category, args.date, args.note)
        print(f"Added #{id_}: {format_amount(args.amount)} for {args.category}")
    elif args.command == "list":
        rows = list_expenses(db, args.month)
        for id_, spent_on, cents, category, note in rows:
            line = f"{id_:>4}  {spent_on}  {format_amount(cents):>10}  {category:<14} {note}"
            print(line.rstrip())
        if not rows:
            print("No expenses found.")
    elif args.command == "summary":
        totals = summarize(db, args.month)
        if not totals:
            print(f"No expenses in {args.month}.")
            return 0
        print(f"Summary for {args.month}")
        for category, cents in totals + [("total", sum(c for _, c in totals))]:
            print(f"  {category:<14} {format_amount(cents):>10}")
    elif args.command == "delete":
        if not delete_expense(db, args.id):
            print(f"No expense with id {args.id}.", file=sys.stderr)
            return 1
        print(f"Deleted #{args.id}")
    elif args.command == "export":
        count = export_csv(db, args.file, args.month)
        print(f"Exported {count} expenses to {args.file}")
    return 0


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        with closing(connect(args.db)) as db:
            return run(args, db)
    except (OSError, sqlite3.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
