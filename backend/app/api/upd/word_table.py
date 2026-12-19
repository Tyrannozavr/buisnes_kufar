"""Fixed-width Word tables. Column boundaries are thousandths of the printable area."""
from dataclasses import dataclass

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt
from docx.text.paragraph import Paragraph


def node(parent, tag, **attrs):
    element = OxmlElement("w:" + tag)
    for key, value in attrs.items():
        element.set(qn("w:" + key), str(value))
    parent.append(element)
    return element


def field(p, name, cached="1"):
    node(p.add_run()._r, "fldChar", fldCharType="begin")
    node(p.add_run()._r, "instrText").text = f" {name} "
    node(p.add_run()._r, "fldChar", fldCharType="separate")
    p.add_run(cached)
    node(p.add_run()._r, "fldChar", fldCharType="end")


def sheet_count(p, cached_suffix):
    field(p, "NUMPAGES")
    p.add_run(" ")
    node(p.add_run()._r, "fldChar", fldCharType="begin")
    node(p.add_run()._r, "instrText").text = " IF "
    field(p, "NUMPAGES")
    node(p.add_run()._r, "instrText").text = ' = 1 "листе" "листах" '
    node(p.add_run()._r, "fldChar", fldCharType="separate")
    # Writer updates NUMPAGES but may use the cached result of the nested IF.
    p.add_run(cached_suffix)
    node(p.add_run()._r, "fldChar", fldCharType="end")


@dataclass
class Cell:
    width: int
    text: object = ""
    edges: str = ""
    align: str = "left"
    size: float = 7
    bold: bool = False
    merge: str = ""


class Table:
    """Build a common Word grid for rows with different horizontal spans."""

    def __init__(self):
        self.rows = []
        self.boundaries = {0}

    def row(self, *cells, height=0, repeat=False):
        end = 0
        for cell in cells:
            end += cell.width
            self.boundaries.add(end)
        if end != 1000:
            raise ValueError(f"Invalid UPD row width: {end}")
        self.rows.append((cells, height, repeat))

    def write(self, parent):
        tbl = node(parent, "tbl")
        props = node(tbl, "tblPr")
        node(props, "tblW", w=Mm(267).twips, type="dxa")
        node(props, "tblLayout", type="fixed")
        margins = node(props, "tblCellMar")
        for edge in ("top", "left", "bottom", "right"):
            node(margins, edge, w=0, type="dxa")
        grid = node(tbl, "tblGrid")
        points = sorted(self.boundaries)
        indices = {x: i for i, x in enumerate(points)}
        widths = {x: round(Mm(267).twips * x / 1000) for x in points}
        for left, right in zip(points, points[1:]):
            node(grid, "gridCol", w=widths[right] - widths[left])
        for cells, height, repeat in self.rows:
            row = node(tbl, "tr")
            props = node(row, "trPr")
            node(props, "cantSplit")
            if height:
                node(props, "trHeight", val=Pt(height).twips, hRule="atLeast")
            if repeat:
                node(props, "tblHeader")
            left = 0
            for c in cells:
                right = left + c.width
                tc = node(row, "tc")
                props = node(tc, "tcPr")
                node(props, "tcW", w=widths[right] - widths[left], type="dxa")
                node(props, "gridSpan", val=indices[right] - indices[left])
                left = right
                if c.merge:
                    node(props, "vMerge", val=c.merge)
                borders = node(props, "tcBorders")
                for edge in ("top", "left", "bottom", "right"):
                    key = edge[0]
                    if key in c.edges.lower():
                        node(borders, edge, val="single", sz=10 if key.upper() in c.edges else 4)
                node(props, "vAlign", val="center")
                if isinstance(c.text, Table):
                    c.text.write(tc)
                p = Paragraph(node(tc, "p"), None)
                pp = p._p.get_or_add_pPr()
                node(pp, "spacing", before=0, after=0, line=Pt(c.size + 1).twips, lineRule="exact")
                node(pp, "ind", left=28, right=28)
                node(pp, "jc", val=c.align)
                if callable(c.text):
                    c.text(p)
                elif not isinstance(c.text, Table):
                    run = p.add_run(str(c.text))
                    run.font.size = Pt(c.size)
                    run.bold = c.bold
