# Setup guide

You need Python 3.13 and MySQL 8 or newer. On a Mac, install MySQL from https://dev.mysql.com/downloads/mysql/.

1. **Open a terminal in the `finplan` folder** and install the Python packages:
   ```bash
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   ```
2. **Start the project's database.** This runs a separate MySQL on port 3307 with its files in `.mysql/`. It does not touch
   any MySQL you already have. The first start creates a random local password in `.env`, which git ignores.
   ```bash
   database/local_mysql.sh start
   ```
   If MySQL is not in `/usr/local/mysql/bin`, put `MYSQL_BIN=/your/path` in front of the command.
3. **Load the data.** The first run downloads 45 MB from UCI. After that it takes under a minute.
   ```bash
   .venv/bin/python -m src.data_processing.pipeline
   ```
4. **Run the financial model** and write the Excel file:
   ```bash
   .venv/bin/python -m src.load_finance
   ```
   ```bash
   .venv/bin/python -m src.reporting.excel_model
   ```
5. **Check it.** The Excel tests also need LibreOffice; without it they are skipped.
   ```bash
   .venv/bin/python -m pytest
   ```

6. **Open the app.** It appears at http://localhost:8501.
   ```bash
   .venv/bin/python -m streamlit run app.py
   ```

Optional:
```bash
.venv/bin/python -m src.validation
```
```bash
.venv/bin/python -m src.reporting.management_report 12
```
The number is the fiscal month to report on: 1 is December, 12 is November.

| Problem | Fix |
|---|---|
| `Can't connect to MySQL server` | Run step 2 again. The database stops when you restart your computer. |
| Checks says Excel checks were NOT RUN | A freshly built workbook has formulas but no saved results. Open it in Excel and save it once. |
| `Dataset checksum differs` | UCI changed the file, or the download broke. Delete `data/raw/uci_download` and retry. |

To stop the database: `database/local_mysql.sh stop`.
