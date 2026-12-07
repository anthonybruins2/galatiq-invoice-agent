# Reviewer demonstration

This walkthrough uses the synthetic fixtures first, then the twenty public case invoices. The offline path needs no API key. Grok Live is optional and uses the reviewer's own authorized credentials. Do not treat the recorded website session as a substitute for running the offline demo yourself. Run the commands from the repository root.

## Install

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe demo.py
```

`demo.py` should report 6 of 6: four payments, one `stock_mismatch` rejection, and one duplicate.

Obtain the case invoices at revision `2f150152b962ccd24b35e515e56b04f673d410bc`:

```powershell
git clone https://github.com/galatiq-ai/galatiq-case-invoices.git $env:TEMP\galatiq-case-invoices
git -C $env:TEMP\galatiq-case-invoices checkout 2f150152b962ccd24b35e515e56b04f673d410bc
New-Item -ItemType Directory -Force data\invoices | Out-Null
Copy-Item $env:TEMP\galatiq-case-invoices\data\invoices\* data\invoices\
```

## Offline website

```powershell
.\.venv\Scripts\python.exe -m streamlit run streamlit_app.py
```

Leave **Offline Demonstration** selected. Upload the files below from `data\invoices`, or start with `data\fixtures\clean.txt` and `data\fixtures\mismatch.json`. Read the processing order, then choose **Process Invoices** once.

Use a fresh runtime directory in the sidebar when you want an empty ledger. The default `runtime` folder may already contain a local smoke-test payment.

## What to inspect

| File | Disposition to confirm | Where to look |
|---|---|---|
| `invoice_1001.txt` | Simulated payment | Evidence quotes, inventory within stock, approval and critique, receipt |
| `invoice_1002.txt` | Rejected for stock mismatch | Inventory requested quantity above available stock, no receipt |
| `invoice_1003.txt` | Held, partial zero stock | Inventory shows FakeItem requested 100 and available 0. Evidence leaves the due date unresolved. No receipt |
| `invoice_1008.txt` | Rejected for an unknown item | Inventory shows the item is absent. No receipt |
| `invoice_1009.json` | Held, partial negative quantity | Inventory shows WidgetA requested -5 and available 15. Vendor, amount, and due date stay unresolved. No receipt |
| `invoice_1004_revised.json` | Held for an unauthorized revision | Process it after `invoice_1004.json` has been paid. Payment panel explains the revision hold |
| `invoice_1011.txt` after `invoice_1011.pdf` | Duplicate receipt | The text file returns the PDF receipt and adds $0 |
| `invoice_1012.txt` after `invoice_1012.pdf` | Duplicate receipt | Same pattern as INV-1011 |
| `invoice_1014.xml` | Held for unsupported currency | Reason code `unsupported_currency`. Any visible stock lines are partial and do not pay |

Then open the batch ledger. Seven paid obligations should sum to $36,300.00 when the full set has been processed on an empty ledger in filename order. A partial upload will show a smaller ledger. That is expected.

Download the JSON and CSV results from the batch screen. Those downloads are the website's own exports. `scripts/heldout_eval.py score-website` compares a completed run with an evaluation reference. Exact formal scoring requires the privately preserved reference, which is not in this repository. The offline demonstration does not need that comparison.

## Optional Grok Live

Use the configuration procedure in the README. The accepted website session used:

- Model `grok-4.7`
- Minimum interval 6 seconds
- 10 requests per 60-second window
- Token cap unset
- Backoff 30 seconds, cap 60 seconds
- Timeout 30 seconds
- Document deadline 180 seconds
- At most 8 model calls
- High-value threshold $10,000

Paste the printed configuration path into **Config file**. Leave the runtime box blank. Choose **Grok Live**, select the acknowledgment, and confirm the sidebar shows external evidence authorized and offline fallback disabled. This sends invoice text to xAI. The recorded live session does not need to be repeated to read the measured results in `docs/public_evaluation.md`. Keep the API key in the terminal environment. Do not put it in the configuration file.
