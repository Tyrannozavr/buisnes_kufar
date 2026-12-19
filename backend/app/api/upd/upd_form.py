"""UPD print form. Word paginates variable-height rows and updates page fields."""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.shared import Mm, Pt

from .schemas import CURRENCIES
from .word_table import Cell as C, Table, field, node, sheet_count


MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()
TITLE = "Универсальный передаточный документ"
WIDTHS = (74, 20, 115, 35, 23, 48, 40, 52, 56, 36, 30, 50, 63, 25, 46, 82, 25, 57, 68, 55)
NUMBERS = "А 1 1а 1б 2 2а 3 4 5 6 7 8 9 10 10а 11 12 12а 13 14".split()
HEADINGS = (
    "Код товара/работ, услуг", "№ п/п",
    "Наименование товара (описание выполненных работ, оказанных услуг), имущественного права",
    "Код вида товара", "код", "условное обозначение (национальное)",
    "Количество (объем)", "Цена (тариф) за единицу измерения",
    "Стоимость товаров (работ, услуг), имущественных прав без налога - всего",
    "В том числе сумма акциза", "Налоговая ставка", "Сумма налога, предъявляемая покупателю",
    "Стоимость товаров (работ, услуг), имущественных прав с налогом - всего",
    "цифровой код", "краткое наименование",
    "Регистрационный номер декларации на товары или регистрационный номер партии товара, подлежащего прослеживаемости",
    "код", "условное обозначение",
    "Количество товара, подлежащего прослеживаемости, в количественной единице измерения товара, используемой в целях осуществления прослеживаемости",
    "Стоимость товара, подлежащего прослеживаемости, без налога на добавленную стоимость, в рублях",
)
GROUPS = {
    4: "Единица измерения", 13: "Страна происхождения товара",
    16: "Количественная единица измерения товара, используемая в целях прослеживаемости",
}


def amount(value, digits=2):
    rounded = Decimal(str(value)).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    return f"{rounded:,.{digits}f}".replace(",", "\u00a0").replace(".", ",")


def initials(name):
    parts = name.split()
    if len(parts) < 2 or "." in name:
        return name
    return parts[0] + " " + "".join(part[0] + "." for part in parts[1:])


class Form:
    def __init__(self, data):
        self.data = data
        self.edits = data.get("overrides", {})
        self.number = self.value("number", str(data["number"]).zfill(6))
        day = date.fromisoformat(str(data["date"]))
        self.date = self.value("date", f"{day.day:02} {MONTHS[day.month - 1]} {day.year} г.")
        self.title = f"{self.text(TITLE)} № {self.number} {self.text('от')} {self.date}"

    def text(self, label):
        return self.edits.get(label, label)

    def value(self, path, default=None):
        if default is None:
            default = self.data.get(path, "")
        return self.edits.get(path, str(default))

    def party(self, side, key):
        return self.value(f"{side}.{key}", self.data[side][key])

    def header(self):
        t = Table()
        s = self.text
        dash = s("--")
        for index, (label, number, day, stamp) in enumerate((
            ("Счет-фактура №", self.number, self.date,
             "Приложение № 1 к постановлению Правительства Российской Федерации от 26 декабря 2011 г. № 1137"),
            ("Исправление №", self.value("correction", dash), self.value("correction_date", dash),
             "(в редакции постановления Правительства Российской Федерации от 23 января 2026 г. № 26)"),
        )):
            t.row(C(74, "" if index else s(TITLE), "R", size=6.5, merge="continue" if index else "restart"),
                  C(102, s(label)), C(90, number, "b", "center"), C(25, s("от"), align="center"),
                  C(124, day, "b", "center"), C(30, s("(1а)" if index else "(1)")),
                  C(555, s(stamp), align="right", size=6), height=12)

        code = self.data.get("currency", "643")
        currency = self.value("currency", f"{CURRENCIES[code][1]}, {code}")
        seller = (
            ("Продавец:", self.party("seller", "name"), "(2)"),
            ("Адрес:", self.party("seller", "address"), "(2а)"),
            ("ИНН/КПП продавца:", self.party("seller", "inn_kpp"), "(2б)"),
            ("Грузоотправитель и его адрес:", self.value("shipper"), "(3)"),
            ("Грузополучатель и его адрес:", self.value("consignee"), "(4)"),
            ("К платежно-расчетному документу №", self.value("payment", f"{dash} {s('от')} {dash}"), "(5)"),
            ("Документ об отгрузке:", self.value("shipment", f"{s(TITLE)}, № {self.number} {s('от')} {self.date}"), "(5а)"),
        )
        buyer = (
            ("Покупатель:", self.party("buyer", "name"), "(6)"),
            ("Адрес:", self.party("buyer", "address"), "(6а)"),
            ("ИНН/КПП покупателя:", self.party("buyer", "inn_kpp"), "(6б)"),
            ("Валюта: наименование, код", currency, "(7)"),
        )
        for i, (label, value, marker) in enumerate(seller):
            if i < 2:
                left = [C(49, s("Статус:"), align="right", merge="restart" if not i else "continue"),
                        C(19, self.value("status"), "tblr", "center", 9, True, "restart" if not i else "continue"),
                        C(6, edges="R")]
            else:
                note = s("1 – счет-фактура и передаточный документ (акт)") + "\n" + s("2 – передаточный документ (акт)")
                left = [C(74, note if i == 2 else "", "R", size=6, merge="restart" if i == 2 else "continue")]
            if i < 4:
                name, item, num = buyer[i]
                right = [C(120, s(name), bold=not i), C(265, item, "b"), C(25, s(num))]
            else:
                merge = "restart" if i == 4 else "continue"
                name = "Идентификатор государственного контракта, договора (соглашения) (при наличии):"
                right = [C(200, s(name) if i == 4 else "", merge=merge),
                         C(185, self.value("government") if i == 4 else "", "b", merge=merge),
                         C(25, s("(8)") if i == 4 else "", merge=merge)]
            t.row(*left, C(165, s(label), bold=not i), C(326, value, "b"), C(25, s(marker)), *right, height=10)
        advance = ("К счету-фактуре (счетам-фактурам), выставленному (выставленным) при получении оплаты, "
                   "частичной оплаты или иных платежей в счет предстоящих поставок товаров (выполнения работ, "
                   "оказания услуг), передачи имущественных прав №")
        details = self.value("advance", f"{dash} {s('от')} {dash}, {s('исправление №')} {dash} {s('от')} {dash}")
        t.row(C(74, edges="R"), C(901, f"{s(advance)} {details}", size=6.5),
              C(25, s("(5б)")))
        return t

    def columns(self, table):
        upper, lower = [], []
        for i, width in enumerate(WIDTHS):
            edges = "tblR" if i == 0 else "tblr"
            label = self.text(HEADINGS[i])
            if i in GROUPS:
                upper.append(C(width + WIDTHS[i + 1], self.text(GROUPS[i]), edges, "center", 6))
            if i in GROUPS or i - 1 in GROUPS:
                lower.append(C(width, label, edges, "center", 6))
            else:
                upper.append(C(width, label, edges, "center", 6, merge="restart"))
                lower.append(C(width, "", edges, "center", 6, merge="continue"))
        table.row(*upper, height=49, repeat=True)
        table.row(*lower, height=49, repeat=True)
        table.row(*(C(w, self.text(n), "tblr", "center", 6.5) for w, n in zip(WIDTHS, NUMBERS)),
                  height=10, repeat=True)

    def product(self, table, index, item):
        rate = Decimal(str(item["vat_rate"]))
        values = [
            ("article", item["article"]), ("index", index + 1), ("name", item["name"]),
            ("kind", self.text("--")), ("unit_code", item["unit_code"]), ("unit", item["unit"]),
            ("quantity", amount(item["quantity"], 3)), ("price", amount(item["price"])),
            ("subtotal", amount(item["subtotal"])), ("excise", amount(item["excise"])),
            ("vat_rate", "Без НДС" if self.data["status"] == 2 else f"{rate.normalize():f}%".replace(".", ",")),
            ("vat", amount(item["vat"])), ("total", amount(item["total"])),
            ("country_code", ""), ("country", ""), ("declaration", ""), ("tracking_code", ""),
            ("tracking_unit", ""), ("tracking_quantity", ""), ("tracking_cost", ""),
        ]
        cells = []
        for i, (width, (key, value)) in enumerate(zip(WIDTHS, values, strict=True)):
            text = self.value(f"items.{index}.{key}", value)
            align = "left" if i in (0, 2) else "right" if 6 <= i <= 12 else "center"
            cells.append(C(width, text, "tblR" if not i else "tblr", align, 6.5))
        table.row(*cells, height=10)

    def footer(self, t):
        s = self.text

        def total(key, width):
            return C(width, self.value(key, amount(self.data[key])), "tblr", "right", 7, True)

        t.row(C(74, edges="tblR"), C(333, s("Всего к оплате (9)"), "tblr", bold=True),
              total("subtotal", 56), C(66, s("Х"), "tblr", "center", bold=True),
              total("vat", 50), total("total", 63), C(358, edges="tblr"), height=11)

        def pages(p):
            p.add_run(s("Документ составлен на") + " ")
            # Four short rows fit on the first sheet in Writer. Use the
            # invariant abbreviation if wrapping makes the suffix uncertain.
            items = self.data["items"]
            suffix = "листах" if len(items) > 4 else "листе"
            if len(items) <= 4 and (len(items) > 1 or any(
                len(str(v)) > 40 or "\n" in str(v)
                for obj in (self.data["seller"], self.data["buyer"], self.edits, *items)
                for v in obj.values()
            )):
                suffix = "л."
            sheet_count(p, suffix)

        ip = self.data.get("is_ip")
        director = self.value("director", initials(self.data.get("director", "")))
        accountant = self.value("accountant", initials(self.data.get("accountant", "")) or director)
        signature, fio = s("(подпись)"), s("(ф.и.о.)")
        t.row(C(74, pages, "R", merge="restart"),
              C(180, s("Руководитель организации или иное уполномоченное лицо")),
              C(115, self.value("director_signature"), "b"), C(10),
              C(135, self.value("empty_director") if ip else director, "b", "center"),
              C(165, s("Главный бухгалтер или иное уполномоченное лицо")),
              C(115, self.value("accountant_signature"), "b"), C(10),
              C(196, self.value("empty_accountant") if ip else accountant, "b", "center"), height=19)
        t.row(C(74, edges="R", merge="continue"), C(180), C(115, signature, align="center", size=5.5),
              C(10), C(135, fio, align="center", size=5.5), C(165), C(115, signature, align="center", size=5.5),
              C(10), C(196, fio, align="center", size=5.5))
        t.row(C(74, edges="R", merge="continue"),
              C(180, s("Индивидуальный предприниматель или иное уполномоченное лицо")),
              C(115, self.value("ip_signature"), "b"), C(10), C(135, director if ip else self.value("empty_ip"), "b", "center"),
              C(28), C(458, self.value("ogrnip", self.data.get("ogrnip", "") if ip else ""), "b", "center"), height=18)
        registration = "(основной государственный регистрационный номер индивидуального предпринимателя и дата присвоения такого номера)"
        t.row(C(74, edges="R", merge="continue"), C(180, edges="B"),
              C(115, signature, "B", "center", 5.5), C(10, edges="B"), C(135, fio, "B", "center", 5.5),
              C(28, edges="B"), C(458, s(registration), "B", "center", 5.5))
        for label, key, number, note in (
            ("Основание передачи (сдачи) / получения (приемки)", "contract", 10, "(договор; доверенность и др.)"),
            ("Данные о транспортировке и грузе", "transport", 11,
             "(транспортная накладная, поручение экспедитору, экспедиторская / складская расписка и др. / масса нетто/брутто груза, если не приведены ссылки на транспортные документы, содержащие эти сведения)"),
        ):
            width = 250 if number == 10 else 170
            t.row(C(width, s(label)), C(970 - width, self.value(key), "b"), C(30, s(f"[{number}]")), height=12)
            t.row(C(width), C(970 - width, s(note), align="center", size=5.5), C(30))
        self.signatures(t)

    def signatures(self, t):
        s = self.text

        def pair(left, right, number=None, line=False, hint=False):
            cells = []
            for i, text in enumerate((left, right)):
                cells.extend([C(6, edges="L" if i else ""),
                              C(460, text, "b" if line else "", "center" if hint else "left", 5.5 if hint else 7),
                              C(34, s(f"[{number + i * 5}]") if number else "")])
            t.row(*cells, height=7 if hint else 11)

        def sign(key, number):
            for hint in (False, True):
                cells = []
                for side in (0, 1):
                    cells.append(C(6, edges="L" if side else ""))
                    labels = ("(должность)", "(подпись)", "(ф.и.о.)")
                    for i, width in enumerate((140, 140, 160)):
                        if i:
                            cells.append(C(10))
                        path = key if not side and i == 2 else f"{'buyer' if side else 'seller'}.{key}.{i}"
                        value = self.value(path)
                        cells.append(C(width, s(labels[i]) if hint else value, "" if hint else "b",
                                       "center", 5.5 if hint else 7))
                    cells.append(C(34, "" if hint else s(f"[{number + side * 5}]")))
                t.row(*cells, height=7 if hint else 11)

        pair(s("Товар (груз) передал/услуги, результаты работ, права сдал"),
             s("Товар (груз) получил / услуги, результаты работ, права принял"))
        sign("transferred_by", 12)
        pair(f"{s('Дата отгрузки, передачи (сдачи)')}     {self.date}",
             s("Дата получения (приемки)") + "     " + self.value("received_date", "«      » __________________ 20___ года"), 13)
        pair(s("Иные сведения об отгрузке, передаче"), s("Иные сведения о получении, приемке"))
        pair(self.value("seller.notes"), self.value("buyer.notes"), 14, line=True)
        pair(s("(ссылки на неотъемлемые приложения, сопутствующие документы, иные документы и т.п.)"),
             s("(информация о наличии/отсутствии претензии; ссылки на неотъемлемые приложения, и другие документы и т.п.)"), hint=True)
        responsibility = s("Ответственный за правильность оформления факта хозяйственной жизни")
        pair(responsibility, responsibility)
        sign("responsible", 15)
        entity = "Наименование экономического субъекта – составителя документа"
        pair(s(entity + " (в т.ч. комиссионера / агента)"), s(entity))
        pair(*(f"{self.party(side, 'name')}, {s('ИНН/КПП')} {self.party(side, 'inn_kpp')}"
               for side in ("seller", "buyer")), 16, line=True)
        hint = s("(может не заполняться при проставлении печати в М.П., может быть указан ИНН / КПП)")
        pair(hint, hint, hint=True)
        pair(s("М.П."), s("М.П."))


def render_docx(document: dict) -> bytes:
    form = Form(document)
    doc = Document()
    section = doc.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width, section.page_height = Mm(297), Mm(210)
    section.left_margin = section.right_margin = section.top_margin = Mm(15)
    section.bottom_margin = Mm(10)
    section.header_distance = Mm(10)
    section.different_first_page_header_footer = True
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(7)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.line_spacing = Pt(8)
    header = section.header.paragraphs[0]
    header.style = normal
    header.paragraph_format.tab_stops.add_tab_stop(Mm(250))
    header.add_run(form.title + "\t" + form.text("Лист") + " ")
    field(header, "PAGE", "2")
    node(doc.settings.element, "updateFields", val="true")

    body = doc._element.body
    form.header().write(body)
    # Separate tables so the product headings, not the invoice details, repeat.
    separator = doc.add_paragraph()
    separator.paragraph_format.line_spacing = Pt(1)
    body.append(separator._p)
    goods = Table()
    form.columns(goods)
    items = document["items"]
    # Keep the last item, totals and signatures inside one unsplittable outer row.
    last = Table()
    for i, item in enumerate(items):
        form.product(last if i == len(items) - 1 else goods, i, item)
    form.footer(last)
    goods.row(C(1000, last, size=0))
    goods.write(body)
    # Low-level table insertion appends after sectPr; Word requires it last.
    body.append(section._sectPr)
    stream = BytesIO()
    doc.save(stream)
    return stream.getvalue()
