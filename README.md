# Expense Tracker (Offline-First Desktop App)

A fast, minimal, offline-first expense tracker built for daily personal use.

- **Instant entry** (keyboard-first)
- **SQLite** as the source of truth (reliable local storage)
- **Live Excel (.xlsx) sync** via `openpyxl` (Excel-friendly, no cloud)
- **Windows-first desktop app** using **Python + PyQt6**

![Expense Tracker UI](screenshot-entry.png.png)

## Why This App

This project is designed to feel like a lightweight native app instead of a spreadsheet:

- Open the app and start typing immediately
- Save an expense in a few seconds
- Works fully offline
- Keeps clean, structured data and exports to a usable Excel workbook

## Core Features

- **Add Expense**: date, category, sub-category (optional), amount, payment method, vendor (optional), notes (optional)
- **Fast repeated entry**: smart defaults + no heavy dialogs
- **Transactions page**:
  - search/filter (text + category + payment + has-notes)
  - sortable columns
  - edit by selecting a row
  - duplicate selected transaction
  - undo delete
- **Summary page**:
  - month picker (last 24 months)
  - month totals + previous-month comparison
  - budgets per category (on track / over / no budget)
  - top categories (Top 6/12/24)
  - payment method breakdown
  - recent month totals

![Summary UI](screenshot-summary-budgets.png.png)

## Keyboard Shortcuts

- `Alt+1` Entry
- `Alt+2` Transactions
- `Alt+3` Summary
- `Ctrl+N` New entry / exit edit mode
- `Ctrl+F` Focus transaction filter
- `Ctrl+Shift+D` Duplicate selected transaction
- `Ctrl+Z` Undo last delete (after deleting an entry)
- `Ctrl+E` Export Excel
- `Ctrl+O` Open live Excel
- `Ctrl+Shift+O` Choose live Excel file
- `Ctrl+L` Manage lists (categories, sub-categories, payment methods)
- In the entry form:
  - `Enter` saves from text fields
  - `Ctrl+Enter` saves from anywhere
  - `Esc` clears / exits edit

## Budgets

Budgets are **monthly per category**.

1. Open **Summary**
2. Pick a month from the dropdown (last 24 months)
3. Click **Edit Budgets...**
4. Enter budget amounts (empty or `0` clears a budget)

## How Excel Sync Works

- The **database (SQLite)** is the **source of truth**.
- The linked **Excel file** is kept in sync by rewriting the `Transactions` sheet from the database.
- If Excel is open/locked and sync fails:
  - the expense is still saved in the app
  - you'll see an error and can retry after closing Excel

- If the linked workbook structure/headers are changed manually:
  - the app will ask you to **Rebuild Live Workbook** (strict/safe by design)

### Excel file location

The app remembers the last linked workbook.
You can:

- `File -> Choose Live Excel File` to select the workbook
- `File -> Open Live Excel` to open it
- `File -> Open Workbook Folder` to open the containing folder
- `File -> Rebuild Live Workbook` if the workbook structure/headers are damaged

## Data Storage

- Local **SQLite** database stored in your OS app-data location (offline-first).
- Amounts are stored as integer cents to avoid float errors.
- Category/payment names are snapshotted into each transaction so older entries stay stable after renames/archiving.

## Build (Developers)

### Requirements

- Windows 10/11
- Python 3.13+ recommended

### Install & run (venv)

```powershell
cd "D:\Expense tracker"
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

### Run tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

### Build EXE + installer

This project uses **PyInstaller** and **Inno Setup**.

```powershell
.\build_installer.ps1
```

The installer EXE is produced in:

- `installer-dist\ExpenseTrackerSetup.exe`

## Project Structure

```text
src/expense_tracker/
  ui/          PyQt6 widgets (MainWindow, forms, tables, theme)
  services/    app logic (expenses, summary, export, maintenance, budgets)
  data/        SQLite connection, migrations, repositories
  models/      dataclasses used across layers
  utils/       small helpers (money, time, paths)
tests/         core/service tests
```

## Roadmap Ideas

- Vendor memory and better suggestions
- Budgets by category (simple “on track / over”)
- Deeper month/year reports (still lightweight, no heavy dashboards)
- Backup/restore UI wizard
- Tags and recurring templates
- CSV export/import (after defining clear column ownership rules)

## License

MIT License. See `LICENSE`.
