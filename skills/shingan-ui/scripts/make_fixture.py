#!/usr/bin/env python3
"""Make small test files for upload steps. Usage: python3 scripts/make_fixture.py <kind> <variant> <out_dir> [tag]
kind: csv, xlsx, png, pdf, txt. variant: valid, bad_row (one broken row or corrupt content), empty (0 bytes or no rows), long.
Every text value starts with the tag (default 'shingan-test'; pass the run tag SHINGAN-TEST-<run id>) so test data is easy to find."""
import csv, io, os, struct, sys, zipfile, zlib

KINDS, VARIANTS = ("csv", "xlsx", "png", "pdf", "txt"), ("valid", "bad_row", "empty", "long")
HEADER = ["name", "specialty", "email"]

def rows(variant, tag="shingan-test"):
    if variant == "empty": return []
    n = 5000 if variant == "long" else 3
    out = [["%s Person %d" % (tag, i), "%s Cardiology" % tag, "test%d@example.test" % i] for i in range(1, n + 1)]
    if variant == "bad_row": out[1] = out[1][:2]
    return [HEADER] + out if out else []

def make_csv(variant, tag="shingan-test"):
    if variant == "empty": return b""
    b = io.StringIO(); csv.writer(b, lineterminator="\n").writerows(rows(variant, tag)); return b.getvalue().encode()

def esc(t): return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def make_xlsx(variant, tag="shingan-test"):
    cols = "ABC"
    body = "".join('<row r="%d">%s</row>' % (i, "".join('<c r="%s%d" t="inlineStr"><is><t>%s</t></is></c>' % (cols[j], i, esc(v)) for j, v in enumerate(r))) for i, r in enumerate(rows(variant, tag), 1))
    parts = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": '<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>%s</sheetData></worksheet>' % body}
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in parts.items(): z.writestr(k, v)
    return b.getvalue()

def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)

def make_png(variant, tag="shingan-test"):
    if variant == "empty": return b""
    n = 1500 if variant == "long" else 8
    raw = b"".join(b"\x00" + b"\x20\x80\xc0" * n for _ in range(n))
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    return png[:40] + b"garbage" if variant == "bad_row" else png

def make_pdf(variant, tag="shingan-test"):
    if variant == "empty": return b""
    if variant == "bad_row": return b"%PDF-1.4\n1 0 obj << /Type /Catalog"
    pages = 50 if variant == "long" else 1
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [%s] /Count %d >>" % (" ".join("%d 0 R" % (4 + 2 * i) for i in range(pages)), pages), "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i in range(pages):
        txt = "BT /F1 18 Tf 72 720 Td (%s page %d) Tj ET" % (tag, i + 1)
        objs += ["<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents %d 0 R /Resources << /Font << /F1 3 0 R >> >> >>" % (5 + 2 * i), "<< /Length %d >>\nstream\n%s\nendstream" % (len(txt), txt)]
    out, offs = b"%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out)); out += ("%d 0 obj\n%s\nendobj\n" % (i, o)).encode()
    x = len(out)
    out += ("xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)).encode() + b"".join(("%010d 00000 n \n" % o).encode() for o in offs)
    return out + ("trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x)).encode()

def make_txt(variant, tag="shingan-test"):
    if variant == "empty": return b""
    if variant == "bad_row": return tag.encode() + b" \xff\xfe broken bytes\n"
    return b"".join(tag.encode() + b" line %d\n" % i for i in range(1, 5001 if variant == "long" else 4))

MAKERS = {"csv": make_csv, "xlsx": make_xlsx, "png": make_png, "pdf": make_pdf, "txt": make_txt}

def make(kind, variant, out, tag="shingan-test"):
    if kind not in MAKERS: raise ValueError("kind must be one of %s" % ", ".join(KINDS))
    if variant not in VARIANTS: raise ValueError("variant must be one of %s" % ", ".join(VARIANTS))
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, "shingan-test-%s.%s" % (variant.replace("_", "-"), kind))
    open(path, "wb").write(MAKERS[kind](variant, tag)); return path

if __name__ == "__main__":
    print(make(*sys.argv[1:5]))
