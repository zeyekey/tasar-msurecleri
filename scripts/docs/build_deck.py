"""Final presentation on the master of the analysis deck.

usage: build_deck.py [ANALYSIS.pptx] [OUT.pptx]
"""
import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import nsdecls, qn
from pptx.util import Cm, Pt

REPO = Path(__file__).resolve().parents[2]
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "assets" / "GRUP_01_ANALIZ_SUNUM.pptx"
OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else REPO / "teslim" / "GRUP_01_TASARIM_UYGULAMA_SUNUM.pptx"
SHOTS, DIAG = REPO / "docs" / "screenshots", REPO / "docs" / "diagrams"

DARK_BG, CREAM = "123C3E", "F6F3EC"
INK, BODY, MUTED, ACCENT, ORANGE = "152A2C", "4A5F61", "7A8A8B", "1F7A6C", "C8642F"
MINT_T, PALE = "7FC4B6", "86A6A2"
CARD, CARD_LINE, HEAD = "FBFAF6", "D9D6CC", "E4E1DB"
BOX_DARK, BOX_LIGHT = "123C40", "F0F4F3"
TEAM, TEAM_LINE = "F9EDE6", "C46A4F"
HEAD_FONT, BODY_FONT = "DM Sans", "Inter"
X0, W0 = 2.26, 30.23
# The analysis deck's notes master has no body placeholder, so notes pages get one explicitly.
NOTES_BODY = (
    f'<p:sp {nsdecls("p", "a")}><p:nvSpPr><p:cNvPr id="3" name="Notes Placeholder 2"/>'
    '<p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr>'
    '<p:spPr><a:xfrm><a:off x="685800" y="4400550"/><a:ext cx="5486400" cy="3600450"/></a:xfrm></p:spPr>'
    '<p:txBody><a:bodyPr/><a:lstStyle/><a:p><a:endParaRPr lang="tr-TR"/></a:p></p:txBody></p:sp>'
)

prs = Presentation(str(SRC))
sld_ids = prs.slides._sldIdLst
for sld in list(sld_ids):
    prs.part.drop_rel(sld.get(qn("r:id")))
    sld_ids.remove(sld)
LAYOUT = next(l for l in prs.slide_layouts if l.name == "Title and body")


def rgb(h):
    return RGBColor.from_string(h)


# ---------------------------------------------------------------- primitives
def new_slide(dark=False, notes=""):
    s = prs.slides.add_slide(LAYOUT)
    for ph in list(s.placeholders):
        if ph.placeholder_format.idx != 0:
            ph._element.getparent().remove(ph._element)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = rgb(DARK_BG if dark else CREAM)
    if notes:
        ns = s.notes_slide
        if ns.notes_text_frame is None:
            ns.shapes._spTree.append(parse_xml(NOTES_BODY))
        ns.notes_text_frame.text = notes
    return s


def tb(s, x, y, w, h, paras, size=13, color=BODY, font=BODY_FONT, bold=False, align=None,
       anchor=MSO_ANCHOR.TOP, spacing=None):
    """paras: list of str or list of (text, {b, color, size, font}) runs."""
    box = s.shapes.add_textbox(Cm(x), Cm(y), Cm(w), Cm(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    for i, para in enumerate(paras if isinstance(paras, list) else [paras]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if align:
            p.alignment = align
        if spacing:
            p.space_after = Pt(spacing)
        runs = para if isinstance(para, list) else [(para, {})]
        for text, fmt in runs:
            r = p.add_run()
            r.text = text
            f = r.font
            f.name = fmt.get("font", font)
            f.size = Pt(fmt.get("size", size))
            f.bold = fmt.get("b", bold)
            f.color.rgb = rgb(fmt.get("color", color))
    return box


def rect(s, x, y, w, h, fill, line=None, shape=MSO_SHAPE.RECTANGLE):
    r = s.shapes.add_shape(shape, Cm(x), Cm(y), Cm(w), Cm(h))
    r.fill.solid()
    r.fill.fore_color.rgb = rgb(fill)
    if line:
        r.line.color.rgb = rgb(line)
        r.line.width = Pt(0.75)
    else:
        r.line.fill.background()
    r.shadow.inherit = False
    return r


def header(s, kicker, title, sub=None, dark=False):
    tb(s, X0, 2.26, W0, 0.66, kicker.upper(), size=12, bold=True, color=MINT_T if dark else ACCENT)
    t = s.shapes.title
    t.left, t.top, t.width, t.height = Cm(X0), Cm(3.17), Cm(W0), Cm(1.21)
    t.text_frame.text = title
    r = t.text_frame.paragraphs[0].runs[0]
    r.font.name, r.font.size, r.font.bold = HEAD_FONT, Pt(28), True
    r.font.color.rgb = rgb("F6F3EC" if dark else INK)
    if sub:
        tb(s, X0, 4.62, 27.5, 0.9, sub, size=16, color=PALE if dark else BODY)


def footnote(s, text, dark=False):
    tb(s, X0, 17.33, W0, 0.66, text, size=12, color=PALE if dark else MUTED)


def card(s, x, y, w, h, title, body, fill=CARD, line=CARD_LINE, title_color=INK, body_color=BODY, body_size=15):
    rect(s, x, y, w, h, fill, line)
    tb(s, x + 0.64, y + 0.64, w - 1.28, 0.8, title, size=16, bold=True, font=HEAD_FONT, color=title_color)
    tb(s, x + 0.64, y + 1.57, w - 1.28, h - 2.1, body, size=body_size, color=body_color, spacing=4)


def picture(s, path, x, y, w, h, border=True, align="center"):
    iw, ih = Image.open(path).size
    scale = min(w / iw, h / ih)
    pw, ph = iw * scale, ih * scale
    px = x + (w - pw) / 2 if align == "center" else x
    py = y + (h - ph) / 2
    pic = s.shapes.add_picture(str(path), Cm(px), Cm(py), Cm(pw), Cm(ph))
    if border:
        pic.line.color.rgb = rgb(CARD_LINE)
        pic.line.width = Pt(0.75)
    return px, py, pw, ph


def table(s, rows, x, y, col_w, row_h=0.95, size=12.5, first_bold=True, highlight=None):
    shape = s.shapes.add_table(len(rows), len(rows[0]), Cm(x), Cm(y), Cm(sum(col_w)), Cm(row_h * len(rows)))
    tbl = shape.table
    for j, w in enumerate(col_w):
        tbl.columns[j].width = Cm(w)
    for i, row in enumerate(rows):
        tbl.rows[i].height = Cm(row_h)
        for j, val in enumerate(row):
            c = tbl.cell(i, j)
            c.margin_left, c.margin_right = Cm(0.3), Cm(0.2)
            c.margin_top = c.margin_bottom = Cm(0.08)
            c.vertical_anchor = MSO_ANCHOR.MIDDLE
            c.fill.solid()
            fill = HEAD if i == 0 else CARD
            if highlight and highlight(i, j, val):
                fill = TEAM
            c.fill.fore_color.rgb = rgb(fill)
            tf = c.text_frame
            tf.word_wrap = True
            tf.paragraphs[0].text = ""
            r = tf.paragraphs[0].add_run()
            r.text = str(val)
            r.font.name, r.font.size = BODY_FONT, Pt(size)
            r.font.bold = i == 0 or (j == 0 and first_bold)
            r.font.color.rgb = rgb(BODY if i == 0 else (INK if j == 0 else BODY))
            if i > 0 and val in ("Çalışıyor", "Tamamlandı", "110/110 geçti", "Yapıldı"):
                r.font.color.rgb = rgb(ACCENT)
                r.font.bold = True
    return shape


def stat(s, x, y, w, big, label, sub, color=ORANGE):
    line = s.shapes.add_connector(1, Cm(x), Cm(y), Cm(x + w), Cm(y))
    line.line.color.rgb = rgb(CARD_LINE)
    tb(s, x, y + 0.39, w, 2.02, big, size=48, bold=True, font=HEAD_FONT, color=color)
    tb(s, x, y + 2.53, w, 1.4, label, size=15, bold=True, color=INK)
    tb(s, x, y + 3.95, w, 0.6, sub, size=12, color=BODY)


def team_tag(s, x, y, w, text, label="EKİP EKLEYECEK"):
    r = rect(s, x, y, w, 0.9, TEAM, TEAM_LINE)
    tb(s, x + 0.3, y + 0.15, w - 0.6, 0.6, [[(label + "  ", {"b": True, "color": "8A3B22"}), (text, {})]],
       size=11.5, color="8A3B22", anchor=MSO_ANCHOR.MIDDLE)
    return r


# ================================================================ slides
# 1 cover
s = new_slide(True, "Kendimizi ve konuyu kısaca tanıtın. Bu fazın sorusu: analizde tanımladığımız sistem nasıl "
                    "tasarlanır ve en riskli parçası doğru çalışıyor mu?")
tb(s, X0, 2.26, W0, 0.66, "ESOGÜ BİLGİSAYAR MÜHENDİSLİĞİ · TASARIM SÜREÇLERİ · 2026–2027 GÜZ", size=12, bold=True, color=MINT_T)
tb(s, X0, 6.62, W0, 0.86, "Tasarım ve Uygulama Fazı Sunumu", size=16, bold=True, color=MINT_T)
t = s.shapes.title
t.left, t.top, t.width, t.height = Cm(X0), Cm(7.94), Cm(W0), Cm(3.52)
t.text_frame.text = "Yapay Zekâ Destekli\nHukuk ve Süreç Asistanı Botu"
for p in t.text_frame.paragraphs:
    for r in p.runs:
        r.font.name, r.font.size, r.font.bold, r.font.color.rgb = HEAD_FONT, Pt(48), True, rgb("F6F3EC")
tb(s, X0, 14.70, W0, 0.76, "B şubesi, 1. grup · Aralık 2026 · Danışman Dr. Yıldıray Anagün", size=14, bold=True, color="F6F3EC")
tb(s, X0, 15.61, W0, 1.26, ["İbrahim Kütük 152120211162 · Sena Ülkü 152120231128 · Zeynep Kurt 152120231096",
                            "Mariam Saied Abdelhameed Mahmoud Ibrahim 152120231133 · Yousif Hussein Jabbar Al-Gburi 152120231144"],
   size=12, color=PALE)

# 2 overview
s = new_slide(notes="Bu fazın çıktılarının özeti. Yeşil olanlar çalışıyor ve test edildi. Kullanılabilirlik testi "
                    "yapıldı; sonucu son slaytlarda.")
header(s, "Tasarım · Özet", "Bu fazda ne ürettik?")
table(s, [
    ["Çıktı", "Durum", "İçerik"],
    ["Figma prototipi", "6 ekran", "Bilgilendirme ve yüklemeden adli yardım bilgisine kadar akış; dil modeli yalnız burada"],
    ["Kural motoru", "Çalışıyor", "Python; 3 belge türü, 9 süre kuralı (SG-SÜR), 7 uyarı koşulu (SG-UYR)"],
    ["Web arayüzü", "Çalışıyor", "Yerel; belge yükleme (OCR), üç adım, okuma ayarı, takvime ekleme (.ics), sesli okuma"],
    ["Veri tabanı", "Çalışıyor", "9 tablo, 4 tetikleyici; gerçek sistem için PostgreSQL tasarımı"],
    ["UML", "Tamamlandı", "Sınıf, sıra, durum ve E/R diyagramları; Strategy ve Chain of Responsibility"],
    ["Otomatik testler", "110/110 geçti", "Birim, veri tabanı, entegrasyon ve OCR; kod kapsamı %85"],
    ["Kullanılabilirlik testi", "Yapıldı", "5 katılımcı; OCR ile 5/5, elle girişte 1/5 doğru sonuç"],
], X0, 5.6, [7.0, 4.2, 18.1], row_h=1.18, size=13)
footnote(s, "Ayrıntılar: Tasarım ve Uygulama Fazı Raporu, Bölüm 4–5. Kod ve testler: deadline_engine/, tests/.")

# 3 deviation
s = new_slide(notes="Planlamada çalışan yazılım yazmayacağımızı söylemiştik. Neden fikrimizi değiştirdiğimizi anlatın. "
                    "Vurgu: kapsamı dar tuttuk; dil modeli prototipte yok.")
header(s, "Tasarım · Plandan sapma", "Neden Figma’nın yanına çalışan bir kural motoru?",
       "Planlamada yalnız Figma prototipi vardı. Son gün hesabını kodla yazdık; belge okuma prototipe eklendi, dil modeli Figma’da kaldı.")
for i, (ttl, body) in enumerate([
    ("Doğruluk ölçülebilir oldu", "FOG-04 uzman teyitli tüm senaryoların geçmesini istiyor. Figma bir tarihi yalnızca "
                                  "gösterir; bunu ancak çalışan bir hesap sınar."),
    ("En riskli parça bu", "Yanlış bir son gün kullanıcıya hak kaybettirebilir. Dokuz süre kuralı ve yedi uyarı "
                           "koşulunun birlikte doğru çalıştığını testle gösterdik."),
    ("Gerçek veri, gerçek test", "Tablolar, tetikleyiciler ve 110 test gerçekten çalıştırıldı. Kabul testinde "
                                 "katılımcılar gerçek bir sonuç görür."),
]):
    card(s, X0 + i * 10.02, 7.0, 9.3, 6.2, ttl, body, body_size=16)
footnote(s, "Kapsam: OCR veya elle girilen, onaylanan alanlardan son güne. Ders yönergesindeki iş tahmini 10–12 kişi-saat.")

# 4 figma
FIGMA_PROTO = ("https://www.figma.com/proto/B9WtSkdXmAtLWKrTXCHfLi/GRUP_01-Tebligat-S%C3%BCre-Asistan%C4%B1-Prototip"
               "?node-id=1-844&p=f&scaling=min-zoom&content-scaling=fixed&page-id=0%3A1&starting-point-node-id=1%3A844")
s = new_slide(notes="Figma akışı. Ana yol bir'den altıya: bilgilendirme, yükleme, açıklama, doğrulama, son gün ve adli "
                    "yardım. Üçüncü ekrandaki tebliğ tarihi kutusu tarih eksik ekranını açar; sistem tarih vermez. "
                    "Okuma ayarı her ekrandan açılıyor. Dört, beş ve altıncı ekranlar çalışan sitenin mobil hâli.")
header(s, "Tasarım · 4.1 Arayüzler", "Figma prototipi: altı ekranlık akış",
       "Ana yol 1 → 6; tarih eksikse 3 → 5b → 4. Okuma ayarı (7) her ekrandan açılır.")
picture(s, REPO / "docs" / "figma" / "png" / "figma_ekranlar_serit.png", X0, 5.3, W0, 10.6, border=False)
link = tb(s, X0, 16.25, W0, 0.6, [[("Prototip: ", {"b": True, "color": INK}), ("figma.com/proto/B9WtSkdXmAtLWKrTXCHfLi", {})]],
          size=12, color=ACCENT)
link.text_frame.paragraphs[0].runs[1].hyperlink.address = FIGMA_PROTO
footnote(s, "Ekranlar çalışan sitenin stil dosyasıyla hazırlandı. Sitede belge yükleme (OCR) veya elle giriş yapılır.")

# 5 web flow
s = new_slide(notes="Çalışan arayüz Figma’daki 4. ve 5. ekranın karşılığı. Soldaki adımda kullanıcı alanları onaylıyor; "
                    "sağda sonuç: son gün, iki bitiş saati, dayanak ve uyarı. Renk her zaman metinle birlikte.")
header(s, "Tasarım · Çalışan arayüz", "Önce bilgileri onayla, sonra son günü gör")
picture(s, SHOTS / "02_bilgileri_dogrula.png", X0, 5.4, 9.0, 11.6)
picture(s, SHOTS / "04_sonuc_sure_yaklasiyor.png", 11.9, 5.4, 11.6, 11.6)
tb(s, 24.3, 5.6, 8.2, 11.4, [
    [("Onay şart. ", {"b": True, "color": INK}), ("Tür, geliş şekli ve tarih onaylanmadan hesap yapılmaz (FG-07).", {})],
    [("Doğru tarih sorusu. ", {"b": True, "color": INK}),
     ("Soru geliş şekline göre değişir: teslim, e-adrese ulaşma, kapıya yapıştırma.", {})],
    [("İki bitiş saati. ", {"b": True, "color": INK}), ("Dairede mesai bitimi, UYAP’ta 23.59.", {})],
    [("Renk + metin. ", {"b": True, "color": INK}),
     ("Yeşil “Zamanınız var”, sarı “Süre yaklaşıyor”, kırmızı “Süre çok az”.", {})],
    [("Dayanak görünür. ", {"b": True, "color": INK}), ("Kural kodu, kanun maddesi ve kural sürümü (FG-10).", {})],
], size=13.5, spacing=10)

# 6 no date
s = new_slide(notes="Sistemin en önemli davranışı: emin olmadığında tarih vermemesi. Solda tebliğ tarihi yok, sağda "
                    "süre geçmiş. İkisinde de neden ve adli yardım bağlantısı var.")
header(s, "Tasarım · Tarih vermeme", "Emin değilse tarih vermiyor, nedenini söylüyor")
picture(s, SHOTS / "05_eksik_tarih.png", X0, 5.4, 14.6, 10.6)
picture(s, SHOTS / "06_sure_gecmis_yonlendirme.png", 17.9, 5.4, 14.6, 10.6)
tb(s, X0, 16.2, 14.6, 0.7, "Tebliğ tarihi yok: tarih sorulur, düzenleme tarihi kullanılmaz (SG-UYR-01, -02).", size=12.5)
tb(s, 17.9, 16.2, 14.6, 0.7, "Süre geçmiş veya 2 günden az: avukata ya da adli yardıma yönlendirme (SG-UYR-05).", size=12.5)

# 7 demo
s = new_slide(True, "Canlı demo. Sunucu: python -m deadline_engine serve. Adres sabit “bugün” ile açılır, böylece "
                    "sonuçlar her gün aynıdır. Üç belgeyi sırayla girin. Bağlantı yoksa 5. ve 6. slayttaki görüntüler yedektir.")
header(s, "Uygulama · Canlı demo", "Üç kurgusal belge, üç farklı sonuç", dark=True)
rect(s, X0, 5.6, W0, 1.4, "1A4A4C")
tb(s, X0 + 0.6, 5.6, W0 - 1.2, 1.4, [[("python -m deadline_engine serve   →   ", {"color": PALE}),
                                       ("http://127.0.0.1:8000/?today=2026-12-08", {"b": True, "color": "F6F3EC"})]],
   size=16, font="Consolas", anchor=MSO_ANCHOR.MIDDLE)
for i, (ttl, inp, out) in enumerate([
    ("Belge A · kambiyo ödeme emri", "Elden teslim 07.12.2026; 5. gün cumartesi", "14.12.2026 · “Süre yaklaşıyor” · 6 gün"),
    ("Belge B · tebliğ tarihi yok", "Yalnız düzenleme tarihi 02.12.2026", "Tarih yok · “Hesap için bilgi eksik”"),
    ("Belge C · e-Tebligat", "Ulaşma 01.12, okuma 03.12.2026", "14.12.2026 · okuma tarihi etkisiz"),
]):
    x = X0 + i * 10.02
    rect(s, x, 7.9, 9.3, 7.2, "1A4A4C")
    tb(s, x + 0.6, 8.5, 8.1, 1.4, ttl, size=16, bold=True, font=HEAD_FONT, color="F6F3EC")
    tb(s, x + 0.6, 10.3, 8.1, 1.4, inp, size=14, color=PALE)
    tb(s, x + 0.6, 12.2, 8.1, 2.4, out, size=17, bold=True, color=MINT_T)
footnote(s, "Belgeler kurgusaldır ve kullanılabilirlik testinde de kullanılır (K-2, K-3, K-4).", dark=True)

# 8 database
s = new_slide(notes="Kurallar koddan ayrı ve sürümlü. Veri tabanı kendisi korur: çakışan kural, yayımlanmış kuralı "
                    "değiştirme ve silme reddedilir. Sağdaki mesajlar veri tabanının gerçek çıktısıdır.")
header(s, "Tasarım · 4.2 Veri tabanı", "Kurallar koddan ayrı; yayımlanan kural değiştirilemez")
picture(s, DIAG / "er.png", X0, 5.3, 17.0, 11.6)
rows = [
    ("Çakışan geçerlilik aralığı", "reddedildi", "T-50"),
    ("Yayımlanmış kuralı değiştirme", "reddedildi", "T-52"),
    ("Yayımlanmış kuralı silme", "reddedildi", "T-53"),
    ("Eksik alana değer yazma", "reddedildi", "T-54"),
    ("Eski kuralı kapat, yeni sürüm ekle", "kabul edildi", "T-51"),
]
tb(s, 20.2, 5.4, 12.3, 0.8, "Veri tabanında denendi", size=16, bold=True, font=HEAD_FONT, color=INK)
for i, (a, b, t_) in enumerate(rows):
    y = 6.6 + i * 1.55
    rect(s, 20.2, y, 12.3, 1.35, CARD, CARD_LINE)
    tb(s, 20.6, y, 7.4, 1.35, a, size=13, color=INK, anchor=MSO_ANCHOR.MIDDLE)
    tb(s, 28.0, y, 2.9, 1.35, b, size=12.5, bold=True, color=ORANGE if b == "reddedildi" else ACCENT, anchor=MSO_ANCHOR.MIDDLE)
    tb(s, 30.9, y, 1.4, 1.35, t_, size=11.5, color=MUTED, anchor=MSO_ANCHOR.MIDDLE)
tb(s, 20.2, 14.6, 12.3, 2.3, "9 tablo, 4 tetikleyici. Belge görüntüsü veya tam metin hiçbir tabloda yok (FOG-07). "
                            "Gerçek sistemde aynı tablolar PostgreSQL’de dışlama kısıtıyla.", size=12.5)

# 9 patterns
s = new_slide(notes="İki kalıp. Zincir: her denetim bir halka, ilk başarısız olan sonucu belirler; sıra iş akışından. "
                    "Strateji: her tebliğ şekli tebliğ tarihini kendi kuralıyla bulur. Yeni bir şekil eklemek motoru değiştirmez.")
header(s, "Tasarım · 4.4 Yazılım tasarımı", "İki tasarım kalıbı: denetim zinciri ve tebliğ stratejisi")
tb(s, X0, 5.3, 18.6, 0.8, "Chain of Responsibility · ön denetimler (checks.py)", size=16, bold=True,
   font=HEAD_FONT, color=INK)
chain = [
    ("UnreadableFieldsCheck", "alan okunamadı → yeni görüntü (SG-UYR-07)"),
    ("DocumentTypeCheck", "tür bilinmiyor veya kapsam dışı → yönlendir"),
    ("PersonalAssessmentCheck", "strateji sorusu, usulsüz tebliğ şüphesi → yönlendir"),
    ("NotificationMethodCheck", "tebliğ şekli bilinmiyor → yönlendir"),
    ("EventDatePresentCheck", "tebliğ tarihi yok → tarihi sor (SG-UYR-01)"),
    ("FutureDateCheck", "tarih gelecekte → tarihi sor (FG-06)"),
    ("SuspiciousYearCheck", "tarih bir yıldan eski → yılı yeniden onaylat"),
    ("ConfirmationCheck", "kullanıcı onaylamadı → onay iste (FG-07)"),
]
for i, (cls, outcome) in enumerate(chain):
    y = 6.35 + i * 1.3
    rect(s, X0, y, 18.6, 1.15, CARD, CARD_LINE)
    tb(s, X0 + 0.35, y, 0.8, 1.15, str(i + 1), size=16, bold=True, font=HEAD_FONT, color=ORANGE, anchor=MSO_ANCHOR.MIDDLE)
    tb(s, X0 + 1.2, y, 6.6, 1.15, cls, size=12, bold=True, color=INK, anchor=MSO_ANCHOR.MIDDLE, font="Consolas")
    tb(s, X0 + 7.9, y, 10.5, 1.15, outcome, size=12.5, anchor=MSO_ANCHOR.MIDDLE)
tb(s, X0, 16.85, 18.6, 0.6, "İlk başarısız halka sonucu belirler; sonrakiler çalışmaz. Sıra T-33 ile test edildi.",
   size=12, color=MUTED)
tb(s, 21.9, 5.3, 10.6, 0.8, "Strategy · tebliğ şekli (notification.py)", size=16, bold=True, font=HEAD_FONT, color=INK)
for i, (cls, rule) in enumerate([
    ("StandardService", "Olağan tebliğ: teslim günü"),
    ("ElectronicService", "e-Tebligat: ulaşmadan sonraki 5. gün (SG-SÜR-07)"),
    ("DoorAffixService", "Kapıya yapıştırma: yapıştırma günü (SG-SÜR-08)"),
]):
    y = 6.35 + i * 2.45
    rect(s, 21.9, y, 10.6, 2.2, CARD, CARD_LINE)
    tb(s, 22.3, y + 0.3, 9.8, 0.6, cls, size=12, bold=True, color=ACCENT, font="Consolas")
    tb(s, 22.3, y + 1.0, 9.8, 1.0, rule, size=13, color=INK)
tb(s, 21.9, 13.8, 10.6, 3.0, "Her strateji tebliğ tarihini, ekrandaki etiketi ve açıklama notunu verir. Yeni bir "
                             "tebliğ şekli motoru değiştirmeden eklenir (T-34).", size=13)

# 10 sequence
s = new_slide(notes="Sıra diyagramı yüklemeden hesaba. Gri kutudaki dil modeli önerilen sistemde; prototipte "
                    "yükleme ve OCR çalışıyor. Model hiçbir zaman tarih hesaplamıyor.")
header(s, "Tasarım · 4.4 Sıra diyagramı", "Yükleme → OCR → onay → hesap")
picture(s, DIAG / "sequence.png", X0, 5.2, 11.0, 12.6, border=False)
tb(s, 14.6, 5.6, 17.9, 11.5, [
    [("1  Yükleme. ", {"b": True, "color": INK}), ("Okunamayan görüntüde yeni fotoğraf istenir (SG-UYR-07).", {})],
    [("2  Okuma. ", {"b": True, "color": INK}),
     ("OCR metni çıkarır; kişisel bilgiler maskelenir; dil modeli işlem, süre ifadesi ve tarih adaylarını önerir. "
      "Görüntü silinir.", {})],
    [("3  Onay. ", {"b": True, "color": INK}), ("Kullanıcı türü, tebliğ şeklini ve tarihi kontrol eder ve onaylar.", {})],
    [("4  Hesap. ", {"b": True, "color": INK}),
     ("Ön denetim zinciri → tebliğ stratejisi → yayımlanmış kural → tatil ve adli tatil → en az 2 gün kaldı mı?", {})],
    [("5  Sonuç. ", {"b": True, "color": INK}), ("Son gün, dayanak, uyarı ve adli yardım; isterse .ics.", {})],
    [("Gri kutu prototipte yok. ", {"b": True, "color": ORANGE}),
     ("Dil modeli öneri yapar; son günü her zaman kural motoru hesaplar (SG-SÜR-01).", {})],
], size=14, spacing=12)

# 11 state
s = new_slide(notes="Analizdeki iki durum formu: DF-01 tarih bekleniyor, DF-02 hesaplanabilir. Kullanıcı bir alanı "
                    "değiştirirse DF-01’e döner ve denetimler yeniden çalışır.")
header(s, "Tasarım · 4.4 Durum diyagramı", "DF-01 “tarih bekleniyor” → DF-02 “hesaplanabilir”")
picture(s, DIAG / "state.png", X0, 5.2, 19.5, 12.0, border=False)
tb(s, 22.8, 5.8, 9.7, 11.0, [
    [("DF-01’de kalır: ", {"b": True, "color": INK}), ("tarih eksik, gelecekte, şüpheli yılda veya onaysızsa.", {})],
    [("DF-02’ye geçer: ", {"b": True, "color": INK}), ("tarih geçerli ve kullanıcı onayladıysa.", {})],
    [("Geri döner: ", {"b": True, "color": INK}), ("kullanıcı bir alanı değiştirirse (FG-07).", {})],
    [("Tarih hiç gösterilmez: ", {"b": True, "color": ORANGE}), ("yeni görüntü veya yönlendirme durumlarında.", {})],
], size=14, spacing=12)

# 12 test design
s = new_slide(notes="Test tasarımı gereksinimlerden türetildi; her FG ve FOG bir seviyeye bağlı (rapor Ek F). "
                    "Beklenen tarihler kod çalışmadan önce takvimde elle hesaplandı.")
header(s, "Tasarım · 4.5 Test tasarımı", "Her gereksinim bir teste bağlı",
       "Test hedefleri FG-01–16 ve FOG-01–12’den türetildi. Beklenen tarihler önce takvimde elle hesaplandı.")
table(s, [
    ["Seviye", "Sayı", "Ne sınanır", "Gereksinimler"],
    ["Birim", "47", "Son gün, uç durumlar, tarih vermeme, kalıplar, takvim, .ics", "FG-03, 06–11, 16 · FOG-04, 06, 08"],
    ["Veri tabanı", "6", "Tetikleyiciler ve kısıtlar", "FOG-07, FOG-09"],
    ["Entegrasyon", "25", "Gerçek HTTP: API, .ics, hatalı istek, yerel erişim", "FG-07, 08, 11, 12 · FOG-07, 11"],
    ["OCR", "32", "Belge okuma ve alan çıkarımı", "FG-01–03"],
    ["Sistem", "7", "Tarayıcıda elle: okuma ayarı, kontrast, mobil, sesli okuma", "FG-12, FG-13, FOG-02"],
    ["Kabul", "6 görev", "5 katılımcı; ölçüt: 4/5 yardımsız", "FOG-01, FG-01, FG-14"],
], X0, 6.4, [5.2, 3.0, 12.6, 8.5], row_h=1.35, size=13)
footnote(s, "FG-02 (OCR) prototipte var; FOG-03 süresi ve gerçek fotoğraf doğruluğu (FOG-05) ölçülmedi.")

# 13 edge cases
s = new_slide(notes="Uç durumlar: eksik tarih, hafta sonu veya tatile düşen son gün, elektronik "
                    "tebligatta gün sonu. Her satırda elle hesap ve kodun sonucu aynı.")
header(s, "Tasarım · 4.5 Birim testleri", "Uç durumlar: elle hesap = kodun sonucu")
table(s, [
    ["Test", "Durum", "Elle hesap", "Sonuç"],
    ["T-20", "Tebliğ tarihi yok", "Hesap yapılamaz", "Tarih sorulur"],
    ["T-02", "Son gün cumartesi (kambiyo, 5 gün)", "07.12 + 5 = Cmt 12.12 → Pzt", "14.12.2026"],
    ["T-03", "Tatil + hafta sonu, yıl geçişi", "27.12 + 5 = 01.01 tatil → Cmt, Paz → Pzt", "04.01.2027"],
    ["T-05", "e-Tebligat, 5. gün sonu", "Ulaşma 01.12 → tebliğ 06.12; + 7 = Paz 13.12 → Pzt", "14.12.2026"],
    ["T-07", "İstinaf, adli tatil", "13.07 + 14 = 27.07 (tatilde) → 31.08 + 7", "07.09.2026"],
    ["T-11", "Çok günlü bayram", "20.05 + 7 = 27.05 Kurban → 28–31 → Pzt", "01.06.2026"],
    ["T-31", "2 günden az kaldı", "Son gün 16.12, bugün 15.12", "Yönlendirme"],
], X0, 5.5, [2.6, 9.4, 12.3, 5.0], row_h=1.3, size=13)

# 14 results
s = new_slide(notes="Sonuçlar. 110 testin hepsi geçti. Uzmanların teyit ettiği 10 sorunun hepsi en az bir testle karşılandı; "
                    "bu FOG-04. Karar mantığının kapsamı %100. Testler üç gerçek hata buldu.")
header(s, "Uygulama · 5.3 Gerçeklenen testler", "Testler geçti ve üç hata yakaladı")
stat(s, X0, 5.6, 9.45, "110 / 110", "otomatik test geçti", "birim 47 · VT 6 · entegrasyon 25 · OCR 32", color=ACCENT)
stat(s, 12.28, 5.6, 9.45, "10 / 10", "uzman sorusu testle karşılandı", "A1 ve A2 görüşmeleri · FOG-04", color=ACCENT)
stat(s, 22.30, 5.6, 9.45, "%100", "karar mantığı kapsamı", "engine, checks, notification, calendar · toplam %85", color=ORANGE)
rect(s, X0, 11.6, W0, 4.9, BOX_DARK)
tb(s, X0 + 0.8, 12.1, W0 - 1.6, 0.8, "Testlerin bulduğu hatalar", size=16, bold=True, font=HEAD_FONT, color="ADE5D8")
tb(s, X0 + 0.8, 13.1, W0 - 1.6, 3.2, [
    "Şema yüklenirken hata olursa veri tabanı bağlantısı açık kalıyordu → kapatılıyor.",
    "Sunucu kapanınca bellekteki veri tabanı kapanmıyordu → sunucuyla birlikte kapanıyor.",
    "Python’un lower() işlevi Türkçe “İ” harfini bozuyordu (“İtiraz” → “i̇tiraz”) → işlem adı olduğu gibi kullanılıyor.",
], size=14, color="FFFFFF", spacing=6)

# 15 acceptance
s = new_slide(notes="Kullanılabilirlik testi beş katılımcıyla yapıldı. OCR ile beşi de doğru sonuç aldı ve akışı "
                    "beğendi; elle girişi bir katılımcı doğru tamamladı. Elle giriş 4/5 ölçütünü karşılamadı.")
header(s, "Uygulama · Kullanılabilirlik testi", "Beş katılımcıyla kullanılabilirlik testi")
table(s, [
    ["Görev", "İstenen", "Başarı"],
    ["K-1", "Belgeyi yükle, OCR sonucunu onayla", "Doğru sonuç"],
    ["K-2 *", "Belge A: elle girişle son gün", "14.12.2026"],
    ["K-3 *", "Belge B’nin son günü", "“Hesaplanamaz”"],
    ["K-4", "e-Tebligat, .ics, sesli okuma", "14.12.2026"],
    ["K-5", "Ücretsiz yardım telefonu", "0 222 240 14 00"],
    ["K-6", "Tarih kesin mi?", "“Avukatla teyit”"],
], X0, 5.5, [2.6, 9.6, 5.0], row_h=1.3, size=13)
tb(s, X0, 14.9, 17.2, 0.6, "* Kabul görevi. K-3–K-6 için kaydedilmiş sonuç yok.", size=12, color=MUTED)
for i, (lbl, sub) in enumerate([("Manuel giriş", "doğru tamamlayan"), ("OCR ile", "doğru sonuç"),
                                ("Kabul ölçütü", "elle girişte karşılanmadı")]):
    y = 5.5 + i * 3.75
    rect(s, 20.8, y, 11.7, 3.3, TEAM, TEAM_LINE)
    tb(s, 21.4, y + 0.35, 5.0, 2.4, ("1 / 5", "5 / 5", "4 / 5")[i], size=40, bold=True, font=HEAD_FONT, color=ORANGE,
       anchor=MSO_ANCHOR.MIDDLE)
    tb(s, 26.4, y + 0.7, 5.8, 1.9, [[(lbl, {"b": True, "color": INK})], sub], size=14, anchor=MSO_ANCHOR.MIDDLE)
team_tag(s, 20.8, 16.9, 11.7, "OCR beğenildi; elle giriş daha zor bulundu.", "Gözlem")

# 16 conclusion
s = new_slide(notes="Kapanış. Ulaşılanlar, sınırlılıklar ve sonraki adımlar. Son satırda test bulgusunu "
                    "söyleyin.")
header(s, "Sonuç ve öneriler", "Ne öğrendik, sırada ne var?")
card(s, X0, 5.6, 9.3, 10.0, "Ulaşılanlar", [
    "Altı ekranlı akış Figma’da.",
    "Kural motoru uzman teyitli tüm senaryoları geçti.",
    "Emin olmadığı her durumda tarih yerine neden ve yönlendirme.",
    "Kurallar sürümlü ve veri tabanında korumalı.",
])
card(s, 12.28, 5.6, 9.3, 10.0, "Sınırlılıklar", [
    "Yalnız üç belge türü hesaplanıyor.",
    "OCR gerçek telefon fotoğraflarıyla ölçülmedi.",
    "Tatil takvimi 2026–2027; bayram tarihleri resmî takvimle karşılaştırılmalı.",
    "Beş kişilik test genelleme için yetmez.",
])
card(s, 22.30, 5.6, 9.3, 10.0, "Sonraki adımlar", [
    "Kıdemli uzman onayı: yarım gün, cumartesi, istinaf yeri, “2 gün” eşiği.",
    "Gerçek fotoğraflarla OCR ve dil modeli denemesi; kalan 20 belge.",
    "Adli Yardım Bürosu ziyareti.",
    "Seçenek adları güncellendi; yeni sürüm kullanıcılarla denenecek.",
])
team_tag(s, X0, 16.9, 17.5, "OCR ile 5/5, elle 1/5. Katılımcılar OCR akışını beğendi.", "Bulgu")

# 17 demo video
s = prs.slides.add_slide(next(l for l in prs.slide_layouts if l.name == "Title and body"))
for ph in list(s.placeholders):
    ph._element.getparent().remove(ph._element)
box = s.shapes.add_textbox(731520, 342900, 10728960, 685800)
box.text_frame.text = "Demo videosu"
box.text_frame.paragraphs[0].runs[0].font.size = Pt(32)
s.shapes.add_movie(str(Path(__file__).parent / "assets" / "demo.mp4"), 1584960, 1165860, 9022080, 5074920,
                   poster_frame_image=str(Path(__file__).parent / "assets" / "demo_poster.png"), mime_type="video/mp4")

# 18 thanks
s = new_slide(True, "Soruları alın. Demo yedeği: 5–7. slaytlar.")
tb(s, X0, 2.26, W0, 0.66, "TASARIM VE UYGULAMA FAZI · B ŞUBESİ · 1. GRUP", size=12, bold=True, color=MINT_T)
t = s.shapes.title
t.left, t.top, t.width, t.height = Cm(X0), Cm(7.49), Cm(W0), Cm(3.52)
t.text_frame.text = "Teşekkürler.\nSorularınız?"
for p in t.text_frame.paragraphs:
    for r in p.runs:
        r.font.name, r.font.size, r.font.bold, r.font.color.rgb = HEAD_FONT, Pt(48), True, rgb("F6F3EC")
tb(s, X0, 15.01, W0, 1.85, ["Rapor: Tasarım ve Uygulama Fazı Raporu, Bölüm 4–6. Test ayrıntıları raporun Ek E ve Ek F’sinde.",
                            "Kod, testler ve kullanılabilirlik testi belgeleri proje klasöründe. Tüm belgeler ve tarihler kurgusaldır."],
   size=12, color=PALE)

prs.save(str(OUT))
print("saved", OUT, "slides", len(prs.slides))
