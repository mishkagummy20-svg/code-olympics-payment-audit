# Payment Audit
**Code Olympics Winter 2026 · Sprint · v1.1**
Two exports can contain the same payment. This offline CLI distinguishes a consistent repeated ID, a conflicting ID, and a match worth reviewing when an ID is missing. It reports source rows without changing or deleting payments, and does not compute balances or connect to an account.

## Run the build
Unzip this archive and open a terminal in the extracted folder. Python 3.10+ with its standard library is the only requirement. No account, internet access, installation of packages, or real payment data is needed.

```sh
python payment_audit.py examples/left.csv examples/right.csv
python -m unittest -v
```

Use `python3` if needed (or `py -3` on Windows). The demo processes ten synthetic rows: one repeated ID group, one conflicting ID group, one missing-ID review group, four unmatched rows and zero invalid rows. Lines 2 in both files use different UTC offsets for the same instant. Lines 3 disagree on the amount, and lines 5 do not both have an ID.

## Decisions and limits
- CSV schema: `namespace,payment_id,booked_at,kind,currency,amount,reference`. Comma delimiter, UTF-8 with optional BOM, a fixed header, and up to 10,000 input records per file. `namespace` must identify the same known provider/account ID space on both sides. It cannot be inferred.
- Group first by namespace and non-empty ID. A repeat is consistent only if UTC instant, operation type, currency, amount and reference all agree. Parse amounts as integer minor units (positive KGS, USD or EUR with at most two decimal places), never floating point. Treat refunds as separate operations. Do not conflate repeated IDs when fields differ.
- Only suggest review for a group outside the strict ID groups if at least one ID is absent and all remaining comparison fields agree, including a non-empty reference. A suggestion is not proof. Unmatched rows are not guaranteed unique.
- Output JSON has row locations and reason categories. Return codes: 0 for valid input; 1 for a partial report containing invalid rows; 2 for input failures where no report is possible. Timestamps require a UTC offset, with hours 00–23 and minutes 00–59.
- The program is read-only, not an arbitrary bank-format importer. No network, credentials, payment execution, reconciliation totals or silent record deletion.

## AI use and reproduction
ChatGPT (NEXUS) assisted in writing the new source, tests, and documentation. An independent assistant (ARGUS) caught an invalid UTC-offset parsing case; v1.1 rejects it, with regression tests. All bundled examples are synthetic. No historical Project Autonomy code was copied into this entry. `read` validates CSV records, `parse` normalizes amounts and times, `inspect` groups records and `main` exposes the CLI. See [Russian notes](README.ru.md) for a fuller walkthrough. The owner must be able to explain the code before entering.
