# 1. Parsing and figure regions

## What it does
Parsing turns a source file into a list of elements in reading order. Each element keeps its page (a 0-based index and the printed label), its section path and its kind (text, table or figure). The FAA handbook is a PDF, read with PyMuPDF and our own layout rules. A heading is found by font and size: 16 pt or more is a chapter, bold Helvetica near 12 pt is a section, bold Helvetica near 10 pt (60 characters or fewer) is a subsection. Figures are the hard part. 57 of the 73 figures in the two spike chapters are vector drawings, so there is no image to extract. The parser finds each caption ("Figure N-M."), picks the drawings that belong to it, takes the union, and renders that region at 130 DPI. The 10-Ks are HTML, parsed by hand with BeautifulSoup. Pages are rebuilt from CSS page-break markers, and the printed label comes from the footer line (1 to 3 digits, "F-7" or a roman numeral).

## Where it lives
- `src/multimodal_doc_rag/parsing/handbook_pdf.py::heading_level`
- `src/multimodal_doc_rag/parsing/handbook_pdf.py::reading_order`
- `src/multimodal_doc_rag/parsing/handbook_pdf.py::find_captions`
- `src/multimodal_doc_rag/parsing/handbook_pdf.py::assign_owners`
- `src/multimodal_doc_rag/parsing/handbook_pdf.py::figure_region`
- `src/multimodal_doc_rag/parsing/handbook_pdf.py::HandbookPdfParser`
- `src/multimodal_doc_rag/parsing/edgar.py::EdgarHtmlParser`
- `src/multimodal_doc_rag/parsing/edgar.py::_split_pages`
- `src/multimodal_doc_rag/parsing/edgar.py::_footer_label`
- `src/multimodal_doc_rag/types.py::Element`
- `src/multimodal_doc_rag/types.py::Figure`

## What was chosen and why
ADR 0006. EDGAR HTML is parsed by hand with BeautifulSoup and lxml, because the structure is already in the markup and a library would add little we could not explain. For the PDF, a spike ran PyMuPDF and Docling on Chapters 8 and 11 (73 figures) before the choice. PyMuPDF found 73 of 73 figures and linked 73 of 73 figure numbers. Docling found 71 (3 of them false), misread 2 figure numbers, and rendered instrument dial faces blank (Figs. 8-22, 8-24, 8-32), which destroys the information a question needs. PyMuPDF also ran in 2 to 6 seconds per chapter against 14 to 75 seconds for Docling, and needs no PyTorch. The price is that we own the layout rules. Both parsers sit behind one `Parser` protocol, so the chunker does not care which one produced the elements.

## Options rejected
| Option | Why rejected | When it would win |
|---|---|---|
| Docling (IBM) for the PDF | Blank instrument dials in crops, every heading flattened to level 1, 109 packages including PyTorch, 14 to 75 s per chapter | If other chapters made our layout rules unmanageable, or the source were scanned pages with no text layer |
| Docling headings plus PyMuPDF crops (hybrid) | Two dependencies and two structures to reconcile | If heading accuracy became the bottleneck and the crops were already fine |
| Deciding on paper, no spike | We did not know the raster/vector mix, and it turned out to be mostly vector | Never for a fact this cheap to measure |
| `edgartools` for 10-Ks | Hides the logic, and page-number handling still needs our own code | If we needed many filing types and did not care about page-level citations |
| Extracting embedded images only | Misses the 57 of 73 vector figures | A corpus that is all raster photos |

## Evidence
- Spike table in ADR 0006: 73/73 figures and 73/73 figure numbers (PyMuPDF) against 71 with 3 false positives (Docling). About 3 of 73 PyMuPDF crops were visibly wrong (for example 8-38 merged with 8-37). About 21 headings were missed before the "Sample Problem" rule was added.
- Real ingest, `reports/ingest/20261109T162956Z-ingest.md`: 25 documents ingested, 496 FAA figures found.
- Not measured yet: heading accuracy across all 17 chapters (the spike judged 2 chapters by eye). To measure it, hand-label the headings of three more chapters and score `heading_level` against them. Page-label accuracy on the full corpus is also unmeasured.

## Interview questions
1. Most figures in the handbook are vector drawings. Why can you not just extract the images, and how does `figure_region` decide where a figure starts and ends?

**Your answer:**

A vector figure is a set of drawing commands on the page (lines, curves, text), not an embedded image, so there is nothing to extract. 57 of the 73 figures in the two spike chapters were like that (ADR 0006). `find_captions` locates each "Figure N-M." caption. `figure_region` then picks the column (full page for a caption wider than `FULL_WIDTH_CAPTION`, else the caption's own column) and sets a ceiling at the bottom of the lowest multi-line body paragraph above the caption, or at another figure's caption. It unions every drawing cluster or raster between the ceiling and the caption, then grows the box to take in small callout and axis labels, and renders that rectangle at 130 DPI.

2. Why did you hand-roll the EDGAR parser instead of using `edgartools`, and what does a printed page label cost you that a file page index would not?

**Your answer:**

The structure of a 10-K is already in the markup, and `edgartools` would hide the part I need to explain, which is how pages and citations are built. It would also still need my own code for page numbers (ADR 0006). The printed label costs me two coordinate systems. The page index is what I use for scoring (labels like "4-9" and "4-12" do not sort, and some pages have none), while the label is what the reader sees. Labels also need per-filer footer rules: Apple writes "Apple Inc. | 2026 Form 10-K | 23" and J&J uses a one-row table, which is why `_footer_label` requires "10-K" or "Annual Report" in the text. A page with no label, such as a cover, is cited by `idx + 1`.

3. The spike tested 2 of 17 chapters. What could go wrong on the other 15, and how would you find out cheaply?

**Your answer:**

The risks are layouts the two chapters did not show: multi-panel figures, figures with captions above, sidebars, tables the heading rules read as text, and heading styles the rules do not know (the "Sample Problem" rule was added after about 21 headings were missed). The full ingest found 496 figures (`reports/ingest/20261109T162956Z-ingest.md`), but "found" is not "cropped correctly", and I have not measured heading or page-label accuracy over all chapters. Cheap checks: hand-label the headings of three more chapters and score `heading_level` against them; check that figure numbers are sequential and unique within each chapter; and look at a random sample of about 30 crops next to their pages. About 3 of 73 spike crops were wrong, so a sample of 30 should show a similar rate if it holds.

4. PyMuPDF is AGPL. What does that mean for this project today, and for a closed-source deployment?

**Your answer:**

PyMuPDF is AGPL-3.0. That is fine for this public, open-source repo, and ADR 0006 says so. It is a problem for a closed-source deployment, because the AGPL asks anyone who offers the software over a network to give its users the source. The options would be a commercial licence from the vendor, or a different parser such as pypdfium2 or pdfminer, with the layout rules ported. The `Parser` protocol keeps that swap limited to one module. This is my reading, not legal advice, and I would check with a lawyer before a commercial deployment.

5. How do `assign_owners` and the ceiling rule keep two adjacent figures apart? Give the Fig 8-37 and 8-38 example.

**Your answer:**

`assign_owners` gives each drawing or image to exactly one caption before any crop is made. Rule 1: an item belongs to the nearest caption below it that shares horizontal space. Fig 8-38 sits in a right column and Fig 8-37 is a full-width picture whose left-column caption is lower on the page, so without this rule 8-38 reached up and swallowed 8-37. Rule 2: an item at least 80% inside a bigger item (`CONTAINED_FRACTION`) goes with the bigger item, so 8-37's labels and arrows stay with its photo. Then `figure_region` uses the ceiling, the bottom of another figure's caption above, so a crop cannot climb past it. About 3 of 73 crops were still wrong in the spike (8-38 merged with 8-37 was one), so this is better, not perfect.

