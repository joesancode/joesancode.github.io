"""Build the plain, ATS-friendly CV from index.html.

Reads the Profile content (name, contacts, summary, certification, experience,
education, languages, interests) straight from the site, so the plain CV can
never drift from it. Leaves out everything that belongs to the Punctum app:
buttons, Fit Score, ratings, jokes, photo, branding.

Writes assets/Joe_San_CV_plain.pdf (one A4 page, real text, one column) and
assets/Joe_San_CV_plain.docx. Usage: python tools/make_plain_cv.py [--html out.html]
"""
import asyncio, html, pathlib, sys
from bs4 import BeautifulSoup

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "index.html"
OUT_PDF = ROOT / "assets/Joe_San_CV_plain.pdf"
OUT_DOCX = ROOT / "assets/Joe_San_CV_plain.docx"


def text(el):
    return " ".join(el.get_text(" ", strip=True).split()) if el else ""


def extract():
    s = BeautifulSoup(SRC.read_text(encoding="utf-8"), "html.parser")
    pf = s.select_one("#view-profile")
    idc = pf.select_one(".id-card")
    contacts = []
    for li in idc.select(".contacts li"):
        a = li.find("a")
        if a and a.get("data-copy"):
            contacts.append(a["data-copy"])
        elif a and a.get("href", "").startswith("http"):
            url = a["href"].split("://", 1)[1].removeprefix("www.")
            if "instagram.com" not in url:  # art account: not for applicant tracking systems
                contacts.append(url)
        else:
            contacts.append(text(li))
    head = pf.select_one(".headline")
    cert = pf.select_one(".cert")
    jobs = []
    for j in pf.select(".exp-card .job"):
        meta = [m.strip() for sp in j.select(".meta span") for m in text(sp).split("·")]
        jobs.append({
            "title": text(j.h3),
            "company": meta[0],
            "about": ", ".join(meta[1:-2]),
            "place": meta[-2],
            "dates": meta[-1].replace("–", "–"),
            "body": " ".join(text(p) for p in j.select("p")),
        })
    edu = pf.select_one(".edu")
    return {
        "name": text(idc.h2),
        "title": text(head.h2),
        "contacts": contacts,
        "summary": " ".join(text(p) for p in head.select("p")),
        "cert": {"name": text(cert.strong), "by": cert.img.get("alt", ""), "year": text(cert.select_one(".y"))},
        "jobs": jobs,
        "edu": {"name": text(edu.h4), "where": text(edu.select_one(".label"))},
        "langs": [f'{li.contents[0].strip()} ({text(li.em)})' for li in pf.select(".lang li")],
        "interests": [text(b) for b in pf.select(".interest")],
        "skills": [(text(r.select_one(".sk-k")), [text(li) for li in r.select(".sk-chips li")]) for r in pf.select(".skills-card .sk-row")],
        "soft": [text(b) for b in s.select('.panel-inner[data-for="profile"] .skills b')],
    }


CSS = """
@page{size:A4;margin:16mm 18mm}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:Arial,'Liberation Sans',Helvetica,sans-serif;font-kerning:none;font-size:10.5pt;line-height:1.45;color:#1b1b22}
h1{font-size:22pt;font-weight:600;line-height:1.1}
.role{font-size:12pt;margin-top:2pt}
.contact{margin-top:6pt;color:#444}
h2{font-size:10.5pt;font-weight:700;
   margin:14pt 0 5pt;padding-bottom:3pt;border-bottom:.75pt solid #c8c8d0}
.job{margin-bottom:9pt}
.job h3{font-size:11pt;font-weight:600}
.job .m{color:#555}
.job p{margin-top:2pt}
ul.plain{list-style:none}
"""


def build_html(d):
    e = html.escape
    jobs = "".join(
        f'<div class="job"><h3>{e(j["title"])}</h3>'
        f'<div class="m">{e(j["company"])} ({e(j["about"])}), {e(j["place"])} | {e(j["dates"])}</div>'
        f'<p>{e(j["body"])}</p></div>' for j in d["jobs"])
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>{e(d["name"])} – CV</title><style>{CSS}</style></head><body>
<h1>{e(d["name"])}</h1>
<div class="role">{e(d["title"])}</div>
<div class="contact">{" | ".join(e(c) for c in d["contacts"])}</div>
<h2>SUMMARY</h2><p>{e(d["summary"])}</p>
<h2>EXPERIENCE</h2>{jobs}
<h2>SKILLS</h2>{"".join(f'<p><b>{e(k)}:</b> {", ".join(e(t) for t in v)}</p>' for k, v in d["skills"] + [("Soft Skills", d["soft"])])}
<h2>CERTIFICATION</h2><p>{e(d["cert"]["name"])}, {e(d["cert"]["by"])} | {e(d["cert"]["year"])}</p>
<h2>EDUCATION</h2><p>{e(d["edu"]["name"])}, {e(d["edu"]["where"]).replace(" · ", " | ")}</p>
<h2>LANGUAGES</h2><p>{", ".join(e(l) for l in d["langs"])}</p>
<h2>INTERESTS</h2><p>{", ".join(e(i) for i in d["interests"])}</p>
</body></html>"""


def build_docx(d):
    from docx import Document
    from docx.shared import Pt, Mm
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.top_margin = sec.bottom_margin = Mm(16)
    sec.left_margin = sec.right_margin = Mm(18)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = "Arial", Pt(10)
    st.paragraph_format.space_after = Pt(2)

    def para(t, size=None, bold=False, after=None):
        p = doc.add_paragraph()
        r = p.add_run(t)
        r.bold = bold
        if size: r.font.size = Pt(size)
        if after is not None: p.paragraph_format.space_after = Pt(after)
        return p

    def heading(t):
        p = para(t.upper(), 10, True, 3)
        p.paragraph_format.space_before = Pt(10)

    para(d["name"], 20, True, 0)
    para(d["title"], 12, after=2)
    para(" | ".join(d["contacts"]))
    heading("Summary"); para(d["summary"])
    heading("Experience")
    for j in d["jobs"]:
        para(j["title"], 10.5, True, 0)
        para(f'{j["company"]} ({j["about"]}), {j["place"]} | {j["dates"]}', after=1)
        para(j["body"], after=6)
    heading("Skills")
    for k, v in d["skills"] + [("Soft Skills", d["soft"])]:
        para(f'{k}: {", ".join(v)}', after=1)
    heading("Certification"); para(f'{d["cert"]["name"]}, {d["cert"]["by"]} | {d["cert"]["year"]}')
    heading("Education"); para(f'{d["edu"]["name"]}, {d["edu"]["where"].replace(" · ", " | ")}')
    heading("Languages"); para(", ".join(d["langs"]))
    heading("Interests"); para(", ".join(d["interests"]))
    doc.core_properties.title = f'{d["name"]} – CV'
    doc.core_properties.author = d["name"]
    doc.save(OUT_DOCX)


async def build_pdf(page_html):
    from playwright.async_api import async_playwright
    tmp = ROOT / "tools/.plain_cv.html"
    tmp.write_text(page_html, encoding="utf-8")
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch()
            pg = await b.new_page()
            await pg.goto(tmp.as_uri())
            await pg.evaluate("document.fonts.ready")
            await pg.pdf(path=str(OUT_PDF), format="A4", prefer_css_page_size=True)
            await b.close()
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    d = extract()
    page = build_html(d)
    if "--html" in sys.argv:
        pathlib.Path(sys.argv[sys.argv.index("--html") + 1]).write_text(page, encoding="utf-8")
    asyncio.run(build_pdf(page))
    build_docx(d)
    from pypdf import PdfReader
    n = len(PdfReader(OUT_PDF).pages)
    print(f"plain CV: {n} page(s)")
    if n > 1:
        sys.exit("plain CV no longer fits on one page: shorten older roles")
