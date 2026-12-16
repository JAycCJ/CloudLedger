"""One invoice per vendor/id/currency. Payments are aggregated per invoice."""
import csv
import io
import re
import zipfile
from collections import defaultdict
from openpyxl import load_workbook

FIELDS = ['kind', 'invoice_id', 'vendor_id', 'currency', 'amount_cents', 'payment_ref']


def read_rows(data, name):
    if name.lower().endswith('.xlsx'):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(f.file_size for f in archive.infolist()) > 16_000_000:
                raise ValueError('Expanded workbook exceeds 16 MB.')
        book = load_workbook(io.BytesIO(data), read_only=True, keep_links=False)
        try:
            if len(book.sheetnames) != 1:
                raise ValueError('Use one worksheet.')
            sheet = book.active
            if (sheet.max_column or 0) > 6 or (sheet.max_row or 0) > 50001:
                raise ValueError('Expected six columns and at most 50,000 entries.')
            sheet.reset_dimensions()
            yield from sheet.iter_rows(max_col=6, values_only=True)
        finally:
            book.close()
    elif name.lower().endswith('.csv'):
        yield from csv.reader(io.StringIO(data.decode('utf-8-sig')), strict=True)
    else:
        raise ValueError('Choose a CSV or XLSX file.')


def parse(data, name, evidence=None):
    rows = read_rows(data, name)
    if list(next(rows, [])) != FIELDS:
        raise ValueError('Incorrect header. Download the template for the required columns.')
    groups = defaultdict(lambda: [[], []])
    refs = set()
    duplicates = set()
    for i, row in enumerate(rows, 2):
        if i > 50001 or len(row) != 6:
            raise ValueError(f'Row {i}: expected six columns and at most 50,000 entries.')
        kind, inv, vendor, cur, amount, ref = [
            str(x).strip() if x is not None else '' for x in row]
        ids = [inv, vendor] + ([ref] if kind == 'payment' else [])
        if (kind not in ('invoice', 'payment') or (kind == 'invoice' and ref)
                or not all(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}', x) for x in ids)
                or not re.fullmatch('[A-Z]{3}', cur)
                or not re.fullmatch('[0-9]{1,10}', amount)):
            raise ValueError(f'Row {i}: check type, identifiers, currency, integer cents and reference.')
        key = inv, vendor, cur
        if kind == 'payment':
            token = (vendor, cur, ref)
            if token in refs:
                duplicates.add(token)
            refs.add(token)
        if evidence is not None:
            evidence.setdefault(key, []).append(dict(row=i, kind=kind, cents=int(amount), reference=ref))
        groups[key][kind == 'payment'].append((int(amount), ref))
    if not groups:
        raise ValueError('Include at least one invoice or payment.')
    return groups, duplicates


def reconcile(parsed):
    groups, duplicates = parsed
    result = []
    for (inv, vendor, cur), (invoices, payments) in groups.items():
        expected = sum(a for a, _ in invoices)
        paid = sum(a for a, _ in payments)
        flags = []
        if not invoices:
            flags.append('Missing invoice')
        if not payments:
            flags.append('Unpaid')
        if len(invoices) > 1:
            flags.append('Duplicate invoice')
        if any((vendor, cur, ref) in duplicates for _, ref in payments):
            flags.append('Repeated reference')
        if invoices and payments and paid != expected:
            flags.append('Amount mismatch')
        result.append(dict(invoice=inv, vendor=vendor, currency=cur, expected=expected,
                           paid=paid, delta=paid-expected, status=' / '.join(flags) or 'Matched'))
    return result


def sample(n=120):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(FIELDS)
    for i in range(1, n+1):
        key = [f'INV-{4000+i}', f'VEN-{(i*7)%23+101}', 'AUD']
        amount = 12500 + i*7919 % 250000
        case = i % 20
        if case != 8:
            writer.writerow(['invoice', *key, amount, ''])
        if case != 2:
            payment = ['payment', *key, amount-3600 if case == 5 else amount, f'TX-{i}']
            writer.writerow(payment)
            if case == 11:
                writer.writerow(payment)
    return buf.getvalue().encode()


if __name__ == '__main__':
    from pathlib import Path
    Path('examples/ledger.csv').write_bytes(sample())
