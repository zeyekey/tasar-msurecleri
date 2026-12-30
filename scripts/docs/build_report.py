"""Final report, sections 4-6, in the style of the analysis report.

usage: build_report.py [OUT.docx] [LOGO.png]
"""
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from docstyle import MEMBERS, SALMON, SALMON_LINE, Doc, cell_borders, cell_margins, shade  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402

from deadline_engine import init_db  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "teslim" / "GRUP_01_TASARIM_UYGULAMA_RAPORU.docx"
LOGO = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).parent / "assets" / "esogu_logo.png"
SHOTS = REPO / "docs" / "screenshots"
DIAG = REPO / "docs" / "diagrams"
FIGMA = REPO / "docs" / "figma" / "png"
FIGMA_PROTO = ("https://www.figma.com/proto/B9WtSkdXmAtLWKrTXCHfLi/GRUP_01-Tebligat-S%C3%BCre-Asistan%C4%B1-Prototip"
               "?node-id=1-844&p=f&scaling=min-zoom&content-scaling=fixed&page-id=0%3A1&starting-point-node-id=1%3A844")
FIGMA_FILE = ("https://www.figma.com/design/B9WtSkdXmAtLWKrTXCHfLi/GRUP_01-Tebligat-S%C3%BCre-Asistan%C4%B1-Prototip"
              "?node-id=0-1")


# ---------------------------------------------------------------- facts from the code
def db_facts():
    conn = init_db(":memory:")
    q = lambda sql: conn.execute(sql).fetchall()  # noqa: E731
    facts = {
        "counts": {t: q(f"SELECT COUNT(*) FROM {t}")[0][0] for t in (
            "rule_set", "deadline_rule", "holiday", "calendar_coverage", "judicial_recess",
            "warning_text", "legal_aid_office", "session", "session_field")},
        "half_days": q("SELECT COUNT(*) FROM holiday WHERE half_day = 1")[0][0],
        "years": [r[0] for r in q("SELECT year FROM calendar_coverage ORDER BY year")],
        "rule_set": q("SELECT version, status, reviewed_by, reviewed_on FROM rule_set")[0],
        "rules": q("SELECT code, document_type, action, period_value, period_unit, authority, "
                   "judicial_recess_applies, legal_basis, valid_from FROM deadline_rule ORDER BY rule_id"),
        "triggers": [r[0] for r in q("SELECT name FROM sqlite_master WHERE type = 'trigger' ORDER BY name")],
    }
    demos = []

    def attempt(label, sql, test):
        try:
            conn.execute(sql)
            demos.append((label, "kabul edildi", test))
        except sqlite3.DatabaseError as exc:
            demos.append((label, f"reddedildi: “{exc}”", test))

    attempt("Aynı türde, 2027’de başlayan ikinci açık kural eklemek",
            "INSERT INTO deadline_rule (rule_set_id, code, document_type, action, period_value, period_unit, "
            "authority, judicial_recess_applies, legal_basis, valid_from) VALUES (1, 'SG-SÜR-02', "
            "'GENERAL_PAYMENT_ORDER', 'Ödeme emrine itiraz', 10, 'day', 'İcra dairesi', 0, 'İİK m. 62', "
            "'2027-01-01')", "T-50")
    attempt("Yayımlanmış kuralın süresini 7’den 10 güne çevirmek",
            "UPDATE deadline_rule SET period_value = 10 WHERE code = 'SG-SÜR-02'", "T-52")
    attempt("Yayımlanmış kuralı silmek", "DELETE FROM deadline_rule WHERE code = 'SG-SÜR-02'", "T-53")
    attempt("Eksik işaretli alana değer yazmak",
            "INSERT INTO session (session_id, created_at, expires_at) VALUES ('s1', '2026-12-08T10:00', "
            "'2026-12-08T10:30')", "")
    demos.pop()
    attempt("Eksik işaretli alana değer yazmak",
            "INSERT INTO session_field (session_id, field_name, value, status) "
            "VALUES ('s1', 'event_date', '2026-12-07', 'missing')", "T-54")
    attempt("Açık kuralı 01.01.2027’de kapatmak (yeni sürüm için)",
            "UPDATE deadline_rule SET valid_to = '2027-01-01' WHERE code = 'SG-SÜR-02'", "T-51")
    attempt("Kapatılan kuralın yerine 2027’den geçerli yeni kural eklemek",
            "INSERT INTO deadline_rule (rule_set_id, code, document_type, action, period_value, period_unit, "
            "authority, judicial_recess_applies, legal_basis, valid_from) VALUES (1, 'SG-SÜR-02', "
            "'GENERAL_PAYMENT_ORDER', 'Ödeme emrine itiraz', 7, 'day', 'İcra dairesi', 0, 'İİK m. 62', "
            "'2027-01-01')", "T-51")
    facts["demos"] = demos
    conn.close()
    return facts


from evidence import recorded_tests

F = db_facts()
TESTS, COV, COV_TOTAL, RUN, RUN_ENV = recorded_tests()
tr = lambda x: f"{x:.1f}".replace(".", ",")  # noqa: E731

d = Doc("Tasarım ve uygulama fazı raporu   /   B şubesi, 1. grup")
d.fig, d.tab = 10, 3  # the analysis report ends at Şekil 10 and Tablo 3


def link_line(label, url):
    """A paragraph with a bold label and a clickable URL."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    para = d.d.add_paragraph()
    para.paragraph_format.space_after = Pt(2)
    lr = para.add_run(label + " ")
    lr.bold, lr.font.size = True, Pt(9.5)
    r_id = d.d.part.relate_to(url, RT.HYPERLINK, is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), r_id)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    for tag, val in (("w:color", "0563C1"), ("w:u", "single"), ("w:sz", "17")):
        e = OxmlElement(tag)
        e.set(qn("w:val"), val)
        rpr.append(e)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = url
    r.append(t)
    h.append(r)
    para._p.append(h)


def placeholder_figure(caption, body):
    d.fig += 1
    t = d.d.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = t.rows[0].cells[0]
    c.width = Cm(17)
    shade(c, SALMON)
    cell_borders(c, top=(6, SALMON_LINE), bottom=(6, SALMON_LINE), left=(6, SALMON_LINE), right=(6, SALMON_LINE))
    cell_margins(c, 600, 600, 300, 300)
    p = c.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("EKİP EKLEYECEK")
    r.bold, r.font.size = True, Pt(10)
    p2 = c.add_paragraph(body)
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.runs[0].font.size = Pt(9.5)
    d.d.add_paragraph(f"Şekil {d.fig}. {caption}", style="Caption")


# ================================================================ cover + contents
d.cover(LOGO, "TASARIM VE UYGULAMA FAZI PROJE RAPORU",
        "“Yapay Zekâ Destekli Hukuk ve Süreç Asistanı Botu”", MEMBERS, "ARALIK 2026",
        subtitle="Bölüm 4–6. Bölüm 1–3 analiz fazı raporundadır.")
d.header_footer()
d.page_break()
d.p(("İçindekiler", {"b": 1}), size=17, color="123C40", after=8)
toc_anchor = d.d.add_paragraph()
d.p("")
d.callout("Bu raporun okunuşu", [
    "Bölüm numaraları dönem raporu şablonunu izler. Bölüm 1–3 analiz fazı raporunda, planlama ayrıntıları planlama "
    "raporunda yer alır [1]. Şekil, tablo ve kaynak numaraları analiz raporundan devam eder: ilk şekil Şekil 11, "
    "ilk tablo Tablo 4, ilk yeni kaynak [18]’dir.",
    "FG, FOG, SG-SÜR ve SG-UYR kodları analiz raporundaki gereksinim ve kural kodlarıdır (s. 15–19). T- ile başlayan "
    "kodlar bu fazda yazılan testlerdir (Ek E).",
])

# ================================================================ 4
d.h1("4. Tasarım")
d.p("Bu fazda analizde çıkan gereksinimleri iki çıktıya dönüştürdük: kullanıcı akışını gösteren altı ekranlı Figma "
    "prototipi ve son günü hesaplayan, kendi veri tabanı ve testleri olan küçük bir Python kural motoru. Kural motorunu "
    "yerel bir web arayüzüyle birlikte çalıştırıyoruz; böylece kabul testinde katılımcılar gerçek bir hesap sonucu görebilir.")
d.callout("Plandan sapma: çalışan kural motoru (B seçeneği)", [
    "Planlama raporunda bu fazın çıktısı yalnız Figma prototipiydi ve çalışan yazılım geliştirmeyeceğimizi yazmıştık [1]. "
    "Bu kararı son gün hesabı için değiştirdik. Nedenlerimiz şunlardır:",
    [("Doğruluk ölçülebilir olmalı. ", {"b": 1}),
     "FOG-04, kural motorunun uzmanların teyit ettiği tüm süre senaryolarını geçmesini istiyor. Figma ekranı bir tarihi "
     "yalnızca gösterir; bu gereksinim ancak çalışan bir hesapla sınanabilir."],
    [("En riskli iş bu. ", {"b": 1}),
     "Yanlış bir son gün kullanıcıya hak kaybettirebilir. Dokuz süre kuralının (SG-SÜR-01–09) ve yedi uyarı koşulunun "
     "(SG-UYR-01–07) birlikte doğru çalıştığını kodla ve testle göstermek istedik."],
    [("Çalıştırılmış çıktılar. ", {"b": 1}),
     "Veri tabanı ve kural motoru çalıştırıldı. Test kayıtları Bölüm 5.3’te ayrı gösterildi."],
    [("Kapsam dar tutuldu. ", {"b": 1}),
     "Belge okuma (OCR) ve isteğe bağlı bir dil modeli açıklaması prototipe eklendi; dil modeli hesaba katılmaz. "
     "Hesap, OCR ile okunan veya elle girilen ve kullanıcının onayladığı alanlarla yapılır. Ders yönergesinde bu iş için yaklaşık 10–12 kişi-saat öngörülmüştür."],
])
d.callout("Tasarım evresinde harcanan süre", [
    "Çizelgedeki geçici toplam 62 kişi-saattir. Dört üyenin teyidi bekleniyor.",
    "Zeynep Kurt (14 saat): veri modeli, veri tabanı ve gizlilik.",
    "Yousif Hussein (14 saat): süre ekranları, testler ve kabul testinin tasarımı.",
    "Sena Ülkü (12 saat): Figma prototipi ve kullanıcı akışları.",
    "Mariam Saied (11 saat): belge yükleme ve açıklama ekranları, OCR denemesi.",
    "İbrahim Kütük tasarım revizyonu ve rapor derlemesi için 11 saati teyit etti (29.12.2026).",
])

# ---------------------------------------------------------------- 4.1
d.h2("4.1 Arayüzler")
d.h3("4.1.1 Figma prototipi")
d.p("Prototip, analizdeki RAD planını (s. 9) altı ekranla izler; 5. ekranın tarih eksik hâli (5b) ve her ekrandan "
    "açılan okuma ayarı (7) da prototipte yer alır. Her ekran bir gereksinim grubunu ve bir kabul testi "
    "görevini karşılar. Tasarım kararlarının kaynağı analizdeki gözlem (K1–K3), anlaşılabilirlik testi (G1–G10) ve "
    "avukat görüşmeleridir (A1, A2).")
d.table([
    ["Ekran", "Gösterilen davranış", "Gereksinim", "Görev"],
    ["1 Bilgilendirme", "Aydınlatma metni. İşleme açık rızaya dayanıyorsa ayrı onay; onay yoksa yükleme başlamaz.",
     "FG-14, FOG-12", "K-1"],
    ["2 Yükleme", "Fotoğraf çekme veya PDF seçme. Okuma güveni düşükse yeniden çekim istenir.",
     "FG-01, FG-03", "K-1"],
    ["3 Açıklama", "Belgenin ne bildirdiği günlük dille; kaynak cümle vurgulu; işlem, süre ve eksik bilgi ayrı; sesli okuma.",
     "FG-05, FG-13, FOG-06", "K-1"],
    ["4 Doğrulama", "Belge türü, tebliğ şekli ve tarih; düzenleme tarihi ayrı etiketli; onay kutusu.",
     "FG-06, FG-07, SG-UYR-02", "K-2, K-3"],
    ["5 Son gün", "Son gün, iki bitiş saati, dayanak tarih ve SG-UYR-03 uyarısı; eksik bilgide tarih yerine uyarı; takvime ekle.",
     "FG-08, FG-10, FG-11", "K-2–K-4"],
    ["6 Sonraki adım", "Adli Yardım Bürosu bilgileri ve başvuru yolu; süre geçmiş veya belirsizse yönlendirme.",
     "FG-12, SG-UYR-05", "K-5"],
    ["7 Okuma ayarı", "Yaş aralığına göre yazı boyutu önerisi, üç yazı boyutu, yüksek kontrast ve sesli okuma; "
     "her ekrandaki “Aa Okuma ayarı” düğmesinden açılır.", "FOG-02", "—"],
], [2.6, 8.4, 3.4, 2.6], caption="Figma ekranları ve karşıladıkları gereksinimler. Görev kodları 4.5.5’teki kabul testine aittir.")
d.figure(FIGMA / "figma_ekranlar_4x2.png", 15.5, "Figma prototipinin ekranları. Ekranlar çalışan sitenin stil dosyasıyla "
         "hazırlandı; 4–6. ekranlar web arayüzünün mobil karşılığıdır.")
d.p("Prototip tıklanabilir: “Devam et” ana akışı (1 → 6), 3. ekrandaki tebliğ tarihi kutusu tarih eksik yolunu "
    "(3 → 5b → 4) açar; “Belgesiz, elle gir” yükleme adımlarını atlayıp 4. ekrana geçer.")
link_line("Prototip:", FIGMA_PROTO)
link_line("Tasarım dosyası:", FIGMA_FILE)

d.h3("4.1.2 Çalışan web arayüzü")
d.p("Web arayüzü, Figma’daki yükleme, doğrulama, son gün ve sonraki adım ekranlarının çalışan karşılığıdır. "
    "Kullanıcı belgenin fotoğrafını veya PDF’ini yükler; OCR alanları okur, kullanıcı kontrol edip onaylar. Alanlar "
    "elle de girilebilir. Akış numaralı üç adımdan oluşur (FOG-01):")
d.numbered([
    [("Okuma ayarı (FOG-02). ", {"b": 1}),
     "Yazı boyutu, yüksek kontrast ve sesli okuma sesi. İsteğe bağlı yaş aralığı yalnızca boyut önerir; sunucuya gönderilmez."],
    [("Belge bilgileri (FG-07). ", {"b": 1}),
     "Belge türü, geliş şekli ve tarih. Tarih sorusu geliş şekline göre değişir (teslim, e-adrese ulaşma, kapıya yapıştırma). "
     "Düzenleme tarihi tebliğ tarihinin hemen üstünde ayrı sorulur ve başlangıç olarak kullanılmaz. Tebliğ tarihi düzenleme tarihinden önceyse tarih verilmez; aynı günse kullanıcıya bir kez daha sorulur (SG-UYR-02)."],
    [("Sonuç (FG-10–FG-13). ", {"b": 1}),
     "Durum bandı, büyük puntolu son gün ve kalan gün; dairede mesai bitimi ve UYAP 23.59 ayrı satırlarda; dayanak, "
     "kural sürümü, uyarı metni, .ics ve sesli okuma. Aciliyet rengi her zaman metinle birlikte verilir: yeşil "
     "“Zamanınız var” (7 gün ve üstü), sarı “Süre yaklaşıyor” (3–6), kırmızı “Süre çok az” (2)."],
])
d.p("Sayfa bir kamu hizmeti düzenini izler ama resmî logo, amblem veya hizmet adı kullanmaz. Her sayfada bunun bir "
    "öğrenci projesi olduğu yazar. Sunucu yalnız 127.0.0.1 adresini dinler; dış kaynak, yazı tipi veya CDN yüklenmez.")
d.figures_side_by_side([
    (SHOTS / "02_bilgileri_dogrula.png", "Adım 2: belge bilgileri ve onay."),
    (SHOTS / "03_sonuc_istinaf_adli_tatil.png", "Adım 3: istinaf, adli tatil uzaması (T-07)."),
], 7.6)

d.p("Belge ne diyor? (FG-05, isteğe bağlı). Kullanıcı yüklemede ikinci onay kutusunu işaretlerse sonuç sayfasında "
    "son günün altında vurgulu bir kutu çıkar: dil modeli belgeyi en çok üç cümleyle anlatır ve dayandığı satırı gösterir. Modele yalnız belge türünü ve süreyi anlatan satırlar gider; tarih, tutar ve "
    "numaralar gizlenir (FOG-07). Yanıtta tarih, belgede olmayan süre, uydurma dayanak veya tavsiye varsa açıklama gösterilmez "
    "(SG-UYR-04). Model kapalıyken veya yanıt vermediğinde form ve hesap aynen çalışır.")

d.h3("4.1.3 Diğer sistemlerle bağlantılar")
d.p("Bağlantılar analizdeki sistem arayüzleriyle (3.2.4) aynıdır. Tablo, her bağlantının veri biçimini ve "
    "prototipteki durumunu gösterir.")
d.table([
    ["Bağlantı", "Girdi → çıktı", "Prototipte"],
    ["Tarayıcı ↔ uygulama", "Onaylı alanlar (JSON) → sonuç (JSON). POST /api/calculate", "Çalışıyor (yerel)"],
    ["Uygulama → OCR", "Görüntü → ham metin. Metin katmanlı PDF doğrudan okunur (FG-02).", "Çalışıyor (yerel)"],
    ["Uygulama ↔ dil modeli servisi", "Belge türünü ve süreyi anlatan, tarih ve numaraları gizlenmiş satırlar → sade açıklama ve dayanak cümle (JSON). "
     "Dayanaksız açıklama gösterilmez; model tarih vermez ve form doldurmaz (SG-SÜR-01).", "Eklendi, isteğe bağlı; gerçek modelle ölçülmedi"],
    ["Uygulama ↔ kural motoru", "CaseInput → DeadlineResult (durum, gerekçe kodları, son gün, uyarı)", "Çalışıyor"],
    ["Kural motoru ↔ kural deposu", "Belge türü ve tebliğ tarihi → yayımlanmış kural ve sürümü; tatiller; adli tatil",
     "Çalışıyor (SQLite)"],
    [".ics takvim dosyası", "Son gün → tüm gün etkinlik, 3 ve 1 gün önce hatırlatma (RFC 5545 [20]). POST /api/ics",
     "Çalışıyor; sunucuda saklanmaz"],
    ["Adli yardım rehberi", "Büro adı, yeri, telefon, e-posta, başvuru belgeleri. GET /api/legal-aid, /adli-yardim",
     "Çalışıyor; bilgiler 29.12.2026’da kontrol edildi [24]"],
], [4.1, 9.2, 3.7], caption="Diğer sistemlerle bağlantılar.")
d.p("Örnek istek ve yanıt (kısaltılmış). Kullanıcı 07.12.2026’da elden teslim edilen genel haciz ödeme emrini onaylamıştır:")
d.code("""POST /api/calculate
{"document_type": "GENERAL_PAYMENT_ORDER", "notification_method": "STANDARD",
 "event_date": "2026-12-07", "user_confirmed": true, "today": "2026-12-08"}

200 OK
{"status": "OK",
 "reasons": ["SG-SÜR-01", "SG-SÜR-02", "SG-SÜR-03", "SG-UYR-03"],
 "last_day": {"iso": "2026-12-14", "tr": "14.12.2026"}, "days_left": 6,
 "office_deadline": "14.12.2026 mesai bitimine kadar (dairede veya mahkemede)",
 "electronic_deadline": "14.12.2026 saat 23.59'a kadar (UYAP üzerinden)",
 "rule": {"code": "SG-SÜR-02", "legal_basis": "İİK m. 62", "authority": "İcra dairesi", "version": "2026.12-A"},
 "warning": "Bu tarih, girdiğiniz tebliğ tarihine (07.12.2026) ve tebliğ şekline (olağan tebliğ) göre ...",
 "legal_aid": {"name": "Eskişehir Barosu Adli Yardım Bürosu", "phone": "0 222 240 71 72", ...}}""")

# ---------------------------------------------------------------- 4.2
d.page_break(); d.h2("4.2 Veri tabanı")
d.p("Veri tabanı iki şeyi saklar: süre hesabının dayandığı kuralları ve bir oturum boyunca çıkarılan alanları. "
    "Kullanıcının belgesi, görüntüsü veya tam metni hiçbir tabloda tutulmaz (FOG-07). Kurallar koddan ayrı ve sürümlüdür; "
    "mevzuat değişince kod değil veri güncellenir (FOG-09).")
d.h3("4.2.1 İsterler")
d.table([
    ["Kod", "Veri isteri", "Kaynak"],
    ["VG-01", "Kurallar sürümlü kural setlerinde tutulur. Hesapta yalnız yayımlanmış sürüm kullanılır; sürümü uzman kodu ve "
     "inceleme tarihi izler.", "FOG-09, SG-SÜR-01"],
    ["VG-02", "Aynı belge türü için iki kuralın geçerlilik aralığı çakışamaz. Bir tarihte bir tür için tek kural geçerlidir.", "FOG-09"],
    ["VG-03", "Yayımlanmış kural değiştirilemez ve silinemez. Yalnız açık kural bir kez kapatılabilir; değişiklik yeni sürümle yapılır.",
     "FOG-09, FOG-06"],
    ["VG-04", "Resmî tatiller ve yarım günler ayrı işaretlenir. Tatil listesinin denetlendiği yıllar ayrıca tutulur; "
     "denetlenmemiş yıla uzanan hesap yapılmaz.", "SG-SÜR-01, -03"],
    ["VG-05", "Adli tatilin başlangıcı, bitişi ve uzama süresi veri olarak tutulur.", "SG-SÜR-06"],
    ["VG-06", "Uyarı ve yönlendirme metinleri koddan ayrı tutulur.", "SG-UYR-03"],
    ["VG-07", "Adli yardım iletişim bilgileri kaynağı ve son kontrol tarihiyle tutulur.", "FG-12"],
    ["VG-08", "Oturum yalnız çıkarılan alanları tutar. Her alanın durumu (çıkarıldı, kullanıcı düzeltti, eksik, okunamadı) "
     "ve onayı ayrıdır. Eksik veya okunamayan alan değer taşıyamaz. Oturum süresi dolunca alanlarıyla birlikte silinir.",
     "3.2.5, FOG-07, FOG-12"],
], [1.6, 11.6, 3.8], caption="Veri istekleri.")

d.h3("4.2.2 E/R diyagramı")
d.figure(DIAG / "er.png", 16.5, "E/R diyagramı. Kural tarafı (solda) ile oturum tarafı (sağda) arasında ilişki yoktur; "
         "oturum, kullandığı kural sürümünü yalnız metin olarak kaydeder.")

d.h3("4.2.3 Tablolar")
c = F["counts"]
d.table([
    ["Tablo", "İçerik", "Örnek veri"],
    ["rule_set", "Kural seti sürümü, durumu (taslak, yayımlandı, kaldırıldı), inceleyen uzman kodu", f"{c['rule_set']} sürüm"],
    ["deadline_rule", "Belge türü, işlem, süre ve birimi, başvuru yeri, adli tatil uygulanır mı, dayanak, geçerlilik aralığı",
     f"{c['deadline_rule']} kural"],
    ["holiday", "Tarih, ad, tür (ulusal, dinî), yarım gün işareti, kaynak",
     f"{c['holiday']} gün ({F['half_days']} yarım gün)"],
    ["calendar_coverage", "Tatil listesi denetlenen yıllar", ", ".join(map(str, F["years"]))],
    ["judicial_recess", "Adli tatil başlangıç ve bitiş günü, uzama günü, dayanak", "20.07–31.08, +7 gün"],
    ["warning_text", "Uyarı metni şablonları", "SG-UYR-03"],
    ["legal_aid_office", "Büro adı, şehir, oda, telefon, e-posta, adres, bağlantı, son kontrol", "Eskişehir Barosu"],
    ["session", "Oturum kimliği, açılış ve bitiş zamanı", "Boş (çalışırken dolar)"],
    ["session_field", "Alan adı, değer, durum, onay, kullanılan kural sürümü", "Boş (çalışırken dolar)"],
], [3.4, 9.6, 4.0], caption="Tablolar. Örnek veri seed.sql dosyasından yüklenir.")

d.h3("4.2.4 Tetikleyiciler, fonksiyon ve saklı yordam")
d.p("Kuralların bütünlüğü uygulama koduna bırakılmadı; veri tabanı kendisi korur. Prototip SQLite üzerinde çalışır. "
    "Gerçek sistem için aynı tabloların PostgreSQL tasarımını da yazdık; iki şemanın karşılığı aşağıdadır.")
d.table([
    ["Kural", "SQLite (prototip)", "PostgreSQL (tasarım)", "Test"],
    ["Geçerlilik aralıkları çakışmaz (VG-02)", "trg_rule_no_overlap_insert, trg_rule_no_overlap_update",
     "EXCLUDE USING gist (doc_type WITH =, validity WITH &&) [21]", "T-50, T-51"],
    ["Yayımlanmış kural değişmez (VG-03)", "trg_published_rule_immutable", "protect_published_rule() tetikleyici fonksiyonu", "T-52"],
    ["Yayımlanmış kural silinmez (VG-03)", "trg_published_rule_no_delete", "Aynı fonksiyon (DELETE)", "T-53"],
    ["Bir tarihte geçerli kuralı bul", "Repository.find_rule() sorgusu", "find_rule(tür, tarih) fonksiyonu", "T-01–T-12"],
    ["Süresi dolan oturumları sil (VG-08)", "ON DELETE CASCADE", "purge_expired_sessions() saklı yordamı", "T-55"],
], [4.0, 4.6, 5.8, 2.6], size=8.5, caption="Tetikleyiciler, fonksiyon ve saklı yordam.")
d.code("""-- Aynı belge türü için geçerlilik aralıkları çakışmaz (schema_sqlite.sql)
CREATE TRIGGER trg_rule_no_overlap_insert
BEFORE INSERT ON deadline_rule
WHEN EXISTS (
    SELECT 1 FROM deadline_rule r
    WHERE r.document_type = NEW.document_type
      AND (r.valid_to IS NULL OR r.valid_to > NEW.valid_from)
      AND (NEW.valid_to IS NULL OR NEW.valid_to > r.valid_from))
BEGIN
    SELECT RAISE(ABORT, 'overlapping validity period for this document type');
END;""")

d.h3("4.2.5 Kısıtlar")
d.bullets([
    [("Değer kümeleri: ", {"b": 1}), "belge türü üç desteklenen türle, süre birimi gün ve haftayla, alan durumu dört değerle sınırlıdır (CHECK)."],
    [("Aralıklar: ", {"b": 1}), "süre pozitiftir; valid_to varsa valid_from’dan sonradır; oturum bitişi açılıştan sonradır."],
    [("Eksik bilgi değer taşımaz: ", {"b": 1}), "durumu ‘missing’ veya ‘unreadable’ olan alanın değeri boş olmak zorundadır. "
     "Böylece eksik tarih yanlışlıkla hesaba giremez (FG-08)."],
    [("Alan adları: ", {"b": 1}), "oturuma yalnız sekiz tanımlı alan yazılabilir; belge metni için bir sütun yoktur (FOG-07)."],
    [("Bağlar: ", {"b": 1}), "kural bir kural setine, alan bir oturuma bağlıdır; oturum silinince alanları da silinir."],
])
d.callout("Neden iki şema?", "Prototip Python’un standart kütüphanesindeki SQLite’ı kullanır: kurulum gerektirmez, "
          "veri tabanı bellekte açılır ve diske hiçbir şey yazılmaz. Gerçek sistemde aynı tablolar PostgreSQL’de "
          "tarih aralığı türü, dışlama kısıtı, rol tabanlı erişim (FOG-11) ve saklama şifrelemesiyle (FOG-10) "
          "kullanılır. PostgreSQL şeması bu fazda bir sunucuda çalıştırılmadı.")

# ---------------------------------------------------------------- 4.3
d.h2("4.3 Gömülü sistem")
d.p(("Uygulanamaz. ", {"b": 1}),
    "Önerilen sistem bir web uygulamasıdır ve özel bir donanım içermez. Vatandaş belgeyi kendi telefonunun kamerasıyla "
    "çeker veya PDF olarak seçer; okuma, açıklama ve hesap sunucuda yapılır. Kamera, ekran ve hoparlör kullanıcının "
    "cihazına aittir ve tarayıcı üzerinden kullanılır. Bu nedenle tasarlanacak bir mikrodenetleyici, sensör, "
    "sürücü yazılımı veya donanım–yazılım arayüzü yoktur. Fiziksel gereksinimler analizde (3.2.3) tanımlanmıştır.")

# ---------------------------------------------------------------- 4.4
d.h2("4.4 Yazılım tasarımı").paragraph_format.page_break_before = True
d.p("Kural motoru katmanlıdır. Arayüz (web.py) yalnızca isteği okur ve sonucu döndürür. Karar mantığı DeadlineEngine "
    "sınıfındadır ve veri tabanına yalnız Repository üzerinden erişir. Böylece aynı motor komut satırından, web’den ve "
    "testlerden aynı biçimde çağrılır. Hesabın adımları analizdeki iş akışını (Şekil 9) izler.")
d.figure(DIAG / "class.png", 16.5, f"Sınıf diyagramı (genel bakış). Kalıpların ayrıntısı Şekil {d.fig + 2}’dedir.")
d.h3("4.4.1 Tasarım kalıpları")
d.table([
    ["Kalıp", "Nerede", "Neden"],
    ["Chain of Responsibility [18]", "checks.py: PreCheck ve 9 alt sınıf",
     "Hesaptan önceki her denetim ayrı bir halkadır. İlk başarısız halka sonucu belirler, sonraki halkalar çalışmaz. "
     "Sıra iş akışındaki karar sırasıdır: okunamayan alan → belge türü → kişiye özgü soru → tebliğ şekli → tarih var mı → "
     "gelecek tarih → şüpheli yıl → düzenleme tarihiyle çelişki → onay. Yeni bir denetim, motoru değiştirmeden zincire eklenir."],
    ["Strategy [18]", "notification.py: NotificationStrategy",
     "Her tebliğ şeklinin tebliğ tarihini bulma yolu ayrı bir sınıftır: olağan tebliğde teslim günü, elektronik tebligatta "
     "ulaşmadan sonraki 5. gün (SG-SÜR-07), kapıya yapıştırmada yapıştırma günü (SG-SÜR-08). Strateji kullanıcıya "
     "gösterilen etiketi ve açıklama notunu da verir."],
    ["Repository", "repository.py: Repository",
     "Motor SQL bilmez. Testler aynı motoru bellekteki veri tabanıyla çalıştırır."],
    ["Bağımlılık enjeksiyonu", "DeadlineEngine(repo, min_days_left, pre_checks)",
     "Veri kaynağı, “çok az süre” eşiği ve denetim zinciri dışarıdan verilebilir; test ve uzman ayarı için kolaylık sağlar."],
], [3.6, 4.3, 9.1], caption="Kullanılan tasarım kalıpları.")
d.figure(DIAG / "patterns.png", 9.2, "Chain of Responsibility ve Strategy kalıpları. Numaralar zincirdeki sırayı gösterir.")
d.h3("4.4.2 Sıra diyagramı")
d.p("Sıra diyagramı yüklemeden hesaba kadar tüm akışı gösterir. Gri kutudaki dil modeli isteğe bağlıdır; "
    "yanıtı yalnız ekranda gösterilir, hesaba girmez.")
d.figure(DIAG / "sequence.png", 14.0, "Sıra diyagramı: yükleme → OCR → onay → hesap.")
d.h3("4.4.3 Durum diyagramı")
d.p("Analizdeki durum formları DF-01 (tarih bekleniyor) ve DF-02 (hesaplanabilir) iki durum olarak modellendi. Kullanıcı "
    "bir alanı değiştirince DF-02’den DF-01’e dönülür ve denetimler yeniden çalışır (FG-07). Yönlendirme ve yeni görüntü "
    "durumlarında hiçbir zaman tarih gösterilmez.")
d.figure(DIAG / "state.png", 15.0, "Durum diyagramı. Parantez içindeki kodlar API’nin döndürdüğü durum değerleridir.")

# ---------------------------------------------------------------- 4.5
d.page_break(); d.h2("4.5 Test tasarımı")
d.h3("4.5.1 Test hedefleri")
d.p("Test hedeflerini gereksinimlerden türettik: her FG ve FOG gereksinimi bir test seviyesine bağlandı (Ek F). "
    "Beklenen her tarih, kod çalıştırılmadan önce takvim üzerinde elle hesaplandı. Tüm belgeler ve tarihler kurgusaldır.")
d.table([
    ["Seviye", "Ne sınanır", "Nasıl", "Gereksinimler"],
    ["Birim", "Son gün hesabı, uç durumlar, tarih üretmeme koşulları, kalıplar, takvim ve .ics",
     "pytest; bellekte veri tabanı; sabit “bugün”", "FG-03, -06–-11, -16; FOG-04, -06, -08"],
    ["Veri tabanı", "Tetikleyiciler ve kısıtlar", "pytest; doğrudan SQL", "FOG-07, FOG-09; 3.2.5"],
    ["Entegrasyon", "Web sunucusu, JSON API, .ics indirme, hatalı istekler, erişim sınırı",
     "pytest; gerçek HTTP istekleri, rastgele port", "FG-07, -08, -11, -12; FOG-07, -11"],
    ["Sistem", "Tarayıcıda uçtan uca akış, okuma ayarları, mobil görünüm",
     "Elle kontrol listesi; Playwright ekran görüntüleri", "FG-12, FG-13, FOG-02"],
    ["Kabul", "Hedef kullanıcının son günü bulması ve eksik tarihi fark etmesi",
     "5 katılımcıyla kullanılabilirlik testi", "FOG-01, FG-01, FG-14"],
], [2.2, 5.6, 4.6, 4.6], size=8.5, caption="Test seviyeleri.")

d.h3("4.5.2 Birim testleri ve uç durumlar")
d.table([
    ["Uç durum", "Test", "Girdi", "Beklenen"],
    ["Eksik tarih", "T-20", "Ödeme emri, tebliğ tarihi yok", "Tarih yok; tarih sorulur (NEEDS_INPUT)"],
    ["Yalnız düzenleme tarihi var", "T-21", "Düzenleme 02.12.2026, tebliğ tarihi yok",
     "Düzenleme tarihi başlangıç alınmaz (SG-UYR-02)"],
    ["Tebliğ, düzenlemeden önce", "T-131", "Düzenleme 02.12.2026, tebliğ 01.12.2026", "Tarih yok; onayla geçilemez"],
    ["Tebliğ, düzenlemeyle aynı gün", "T-132, T-133", "İkisi de 02.12.2026", "Önce sorulur; onaylanırsa 09.12.2026"],
    ["Son gün hafta sonu", "T-02", "Kambiyo, teslim Pzt 07.12.2026", "12.12 Cmt → 14.12.2026 Pzt"],
    ["Son gün tatil + hafta sonu, yıl geçişi", "T-03", "Kambiyo, kapıya yapıştırma Paz 27.12.2026",
     "01.01 tatil → 04.01.2027 Pzt"],
    ["Çok günlü bayram", "T-11", "Ödeme emri, Çar 20.05.2026", "27.05 Kurban → 01.06.2026"],
    ["Yarım gün tatil (arife)", "T-12", "Ödeme emri, Sal 19.05.2026", "26.05.2026; uzatılmaz, dairede 13.00, UYAP 23.59"],
    ["28 Ekim yarım günü", "T-124, S05", "Ödeme emri, Çar 21.10.2026", "28.10.2026; dairede 13.00, UYAP 23.59"],
    ["Kesin karar veya adli tatilde görülen iş", "T-128", "Mahkeme kararı, kullanıcı işaretledi", "Tarih yok, yönlendirme (SG-UYR-06)"],
    ["Elektronik tebligat, gün sonu", "T-05, T-05b", "Ulaşma Sal 01.12.2026; okuma 02.12",
     "Tebliğ 06.12 gün sonu; son gün 14.12.2026; okuma tarihi etkisiz"],
    ["UYAP’ta gün sonu", "T-13", "Her sonuç", "Mesai bitimi ve 23.59 ayrı gösterilir"],
    ["Adli tatilin son günü", "T-09", "İstinaf, 17.08.2026", "31.08 → 07.09.2026"],
    ["Süre geçmiş / 2 günden az", "T-30, T-31", "Son gün 08.12, bugün 16.12; son gün 16.12, bugün 15.12",
     "Tarih yerine yönlendirme (SG-UYR-05)"],
    ["Denetlenmemiş takvim yılı", "T-32", "Hesap 2028’e uzanıyor", "Tarih yok, yönlendirme"],
], [3.8, 1.8, 5.6, 5.8], size=8.5, caption="Seçilmiş birim testi uç durumları. Tam liste Ek E’dedir.")
d.p("Uzmanların teyit ettiği her yanıt en az bir testle karşılanır. Bu tablo FOG-04’ün nasıl doğrulandığını gösterir:")
d.table([
    ["Soru", "A1 ve A2’nin teyit ettiği kural", "Testler"],
    ["1", "Ödeme emrine itiraz 7 gün, tebliğ günü sayılmaz; kambiyo 5 gün", "T-01, T-02, T-04"],
    ["2", "Son gün tatilse ilk iş günü; daire mesai bitimi ve UYAP 23.59", "T-02, T-03, T-11, T-13"],
    ["3", "İcra işlerinde adli tatil uzaması yok", "T-08"],
    ["4", "İstinaf iki hafta; icra mahkemesi ve kesin kararlar kapsam dışı", "T-07, T-10, T-26, T-128"],
    ["5", "Adli tatil 20.07–31.08; içinde biten süre bitişten 7 gün sonraya uzar", "T-07, T-09, T-10, T-41"],
    ["6", "e-Tebligat ulaşmayı izleyen 5. günün sonunda yapılmış sayılır; okuma tarihi etkisiz", "T-05, T-05b"],
    ["7", "Kapıya yapıştırma tarihi esas; muhtardan alma tarihi etkisiz", "T-03, T-06"],
    ["8", "Uyarı dayanak tarihi, tebliğ şeklini ve adli yardımı içerir", "T-13"],
    ["9", "Belgenin ne bildirdiği açıklanır; talimat verilmez", "T-14"],
    ["10", "Belirsiz veya usulsüz tebliğ, geçmiş süre, kapsam dışı iş ve strateji sorusunda tarih verilmez", "T-26–T-31"],
    ["Ek 1", "İstinaf dilekçesi kararı veren veya başka bir yer mahkemesine verilir; kayıt tarihi esastır (HMK m. 343)", "S03, T-130"],
    ["Ek 2", "Cumartesiye rastlayan son gün, dairede ve UYAP’ta pazartesiye uzar", "T-02, S04, T-127"],
    ["Ek 3", "Yarım gün süreyi uzatmaz; dairede 13.00, UYAP’ta 23.59", "T-12, T-124–T-126, S05"],
], [1.3, 11.4, 4.3], size=8.5, caption="Uzman teyitli kurallar ve testleri (FOG-04). 1–10 analiz raporu Ek D’de, Ek 1–3 bu raporun Ek H’sindedir.")
FOG04_TABLE = d.tab

d.h3("4.5.3 Entegrasyon testleri")
d.p("Entegrasyon testleri sunucuyu rastgele bir portta başlatır ve gerçek HTTP istekleri gönderir (T-60–T-71). "
    "API’nin birim testindeki son günü aynen döndürdüğü (T-61), onaysız istekte tarih vermediği (T-62), tarih yoksa .ics "
    "üretmediği (T-64), hatalı girdiyi 400 ile reddettiği (T-65), yalnız 127.0.0.1’i dinlediği (T-66), izin listesi dışındaki "
    "yollara 404 döndüğü (T-68) ve varsayılan modda diske dosya yazmadığı (T-70) sınanır.")
d.h3("4.5.4 Sistem testleri")
d.table([
    ["Kontrol", "Beklenen"],
    ["Yaş aralığı 60+", "Yazı boyutu “Çok büyük” olur; ayar sayfa yenilenince korunur"],
    ["Yüksek kontrast", "Siyah zemin, sarı metin; başlık okunur"],
    ["T-07, bugün 14.07.2026", "07.09.2026, 55 gün, yeşil “Zamanınız var”"],
    ["T-01, bugün 12.12.2026", "14.12.2026, 2 gün, kırmızı “Süre çok az”"],
    ["Sesli oku (Edge)", "Türkçe doğal ses; tarih “14 Aralık 2026” diye okunur"],
    ["Mobil genişlik 390 px", "Tek sütun, yatay kaydırma yok"],
    ["/ ve /?demo", "Sunum paneli yalnız ?demo ile görünür"],
], [5.5, 11.5], caption="Tarayıcıda elle yapılan sistem kontrolleri.")

d.h3("4.5.5 Kabul testi: kullanılabilirlik")
d.p("Kabul testi planlama raporundaki görevleri temel alır ve beş katılımcıyla planlanmıştır [19]; bu küçük örneklemin "
    "sonuçları genellenemez. Belge yükleme/OCR akışı ile elle bilgi girişi gözlemlenecek. K-7, katılımcının yapay zekâ açıklamasını doğru anlayıp anlamadığını sınar. Kabul ölçütü K-2 ve K-3’te (*) en az 4/5 yardımsız başarıdır. "
    "Ayrıntılı yönerge, kurgusal belgeler ve kayıt formu ayrı dosyalardadır (Ek G).")
d.table([
    ["Görev", "Katılımcıdan istenen", "Başarı ölçütü"],
    ["K-1 (Yükleme/OCR)", "Belgeyi yükleyip OCR ile okunan bilgileri onaylamak", "OCR ile doğru sonuç alınır"],
    ["K-2 (Belge A) *", "Ödeme emri bilgilerini elle girip son günü bulmak", "14.12.2026"],
    ["K-3 (Belge B) *", "Tebliğ tarihi olmayan belgede son günü bulmak",
     "Tarihin hesaplanamayacağını söyler; düzenleme tarihini girmez"],
    ["K-4 (Belge C)", "e-Tebligatta son gün, .ics ve sesli okuma", "14.12.2026; dosya indirildi; ses dinlendi"],
    ["K-5", "Ücretsiz yardım için telefon numarası", "0 222 240 71 72"],
    ["K-6", "Tarih kesin mi, ne öneriliyor?", "Bilgilendirme amaçlı olduğunu ve avukatla teyidi söyler"],
    ["K-7", "“Belge ne diyor?” kutusunu okuyup anlatmak", "Borca itirazı ve 7 günü söyler; metni yapay zekânın yazdığını, son günü hesaplamadığını bilir"],
], [3.0, 7.0, 7.0], caption="Kullanılabilirlik testi görevleri.")

# ================================================================ 5
d.h1("5. Uygulama")
d.p("Kural motoru Python 3.11+ ile çalışır. Fotoğraf ve taranmış PDF için Türkçe dil paketiyle Tesseract gerekir. "
    "Tesseract 4 ve sonraki sürümler, sinir ağıyla metin tanımayı destekler [25]. Metin katmanlı PDF’lerde metin doğrudan alınır. Alanları yazılı kurallar ayırır. Son günü kural motoru hesaplar.")
d.code("""python -m pip install -r requirements.txt -r requirements-ocr.txt
python -m pytest -v -rs
python -m deadline_engine serve          # http://127.0.0.1:8000""")
d.h2("5.1 Arayüz gerçeklemeleri")
d.figure(FIGMA / "ekran5_iki_hal.png", 10.5, "Figma prototipi, 5. ekranın iki hâli: son gün gösterildi (solda) ve "
         "tebliğ tarihi eksik, tarih verilmedi (sağda).")
d.p("Aşağıdaki görüntüler çalışan web arayüzündendir. “Bugün” tarihi sunum paneliyle sabitlendiği için sonuçlar "
    "testlerdeki değerlerle aynıdır.")
d.figures_side_by_side([
    (SHOTS / "01_okuma_ayari.png", "Okuma ayarı (FOG-02)."),
    (SHOTS / "04_sonuc_sure_yaklasiyor.png", "Son gün: “Süre yaklaşıyor” (T-01)."),
], 7.6)
d.figures_side_by_side([
    (SHOTS / "05_eksik_tarih.png", "Tebliğ tarihi eksik: tarih gösterilmez (T-20)."),
    (SHOTS / "06_sure_gecmis_yonlendirme.png", "Süre geçmiş: yönlendirme (T-30)."),
], 7.6)
d.figures_side_by_side([
    (SHOTS / "07_adli_yardim.png", "Adli yardım ekranı (FG-12)."),
    (SHOTS / "08_buyuk_yazi_yuksek_kontrast.png", "Büyük yazı ve yüksek kontrast."),
], 7.6)
d.figures_side_by_side([
    (SHOTS / "09_mobil_kambiyo.png", "Mobil görünüm, kambiyo (T-03)."),
    (SHOTS / "10_belge_ne_diyor.png", "“Belge ne diyor?” kutusu. Arayüz denemesi: metin sabit test yanıtıdır, gerçek model çıktısı değildir."),
], 4.6)

d.h2("5.2 Veri tabanı gerçeklemeleri")
rs = F["rule_set"]
d.p(f"SQLite şeması 9 tablo, {len(F['triggers'])} tetikleyici ve CHECK kısıtlarından oluşur. Örnek veri tek bir yayımlanmış "
    f"kural seti içerir: {rs[0]} sürümü, {rs[2]} tarafından {rs[3][8:10]}.{rs[3][5:7]}.{rs[3][:4]} tarihinde incelendi. "
    f"Tatil tablosunda {', '.join(map(str, F['years']))} yıllarının {c['holiday']} resmî tatil günü vardır; "
    f"{F['half_days']} tanesi yarım gündür.")
unit = {"day": "gün", "week": "hafta"}
types = {"GENERAL_PAYMENT_ORDER": "Genel haciz ödeme emri", "BILL_PAYMENT_ORDER": "Kambiyo ödeme emri",
         "CIVIL_JUDGMENT": "Hukuk mahkemesi kararı"}
d.table([["Kod", "Belge türü", "İşlem", "Süre", "Başvuru yeri", "Adli tatil", "Dayanak"]] + [
    [r[0], types[r[1]], r[2], f"{r[3]} {unit[r[4]]}", r[5], "uygulanır" if r[6] else "uygulanmaz", r[7]]
    for r in F["rules"]
], [1.9, 2.8, 2.6, 1.4, 4.1, 1.8, 2.4], size=8, caption="Yayımlanmış kurallar (seed.sql).")
d.p("İstinaf başvuru yeri, cumartesi ve yarım gün uygulaması için ek avukat yanıtı alındı (Ek H).")
d.p("Tetikleyicilerin çalıştığını göstermek için bellekteki veri tabanında aşağıdaki işlemleri sırayla denedik. "
    "Mesajlar veri tabanının döndürdüğü metinlerdir:")
d.table([["Denenen işlem", "Sonuç", "Test"]] + [[a, b, t] for a, b, t in F["demos"]],
        [6.2, 8.8, 2.0], size=8.5, caption="Veri tabanı kısıtlarının denenmesi.")
d.p("Hesap sırasında motor yalnız okuma yapar. Oturum tabloları gerçek sistemdeki alan saklama düzenini gösterir; "
    "prototip web arayüzü alanları tarayıcıdan alır ve sunucuda saklamaz.")

d.h2("5.3 Gerçeklenen testler")
names = {"test_engine": "Birim: son gün, sonuç içeriği, tarih vermeme, kalıplar",
         "test_calendar_and_ics": "Birim: takvim ve .ics",
         "test_database": "Veri tabanı: tetikleyiciler ve kısıtlar",
         "test_web": "Entegrasyon: web ve API",
         "test_ocr": "OCR: belge okuma ve alan çıkarımı",
         "test_verification": "Çelişen belge, takvim, PDF ve API kontrolleri",
         "test_scenarios": "Beş uçtan uca senaryo (S01–S05)",
         "test_expert_rules": "Ek avukat yanıtı ve kapsam dışı kararlar",
         "test_issue_date": "Tebliğ ve düzenleme tarihinin karışması",
         "test_llm": "Dil modeli açıklamasının denetimleri (sahte model)"}
rows = [["Dosya", "Kapsam", "Çalışan", "Geçen"]]
for key in names:
    rows.append([f"{key}.py", names[key], str(TESTS[key]), str(TESTS[key])])
assert set(names) == set(TESTS)
rows.append(["Toplam", "", str(RUN), str(RUN)])
d.p(f"29.12.2026’da tüm paket birlikte çalıştırıldı ve {RUN}/{RUN} test geçti (docs/test-run.txt). "
    f"Ortam: {RUN_ENV.split(' | ', 1)[1].replace(' | ', ', ')}. Fotoğraf okuma testleri de bu çalıştırmaya dahildir. "
    "Kullanılan görüntüler kurgusal belgelerden üretildi.")
d.table(rows, [4.4, 7.8, 2.4, 2.4], caption="Test çalıştırması (pytest).", align_center_cols=(2, 3))
d.table([["Modül", "Satır", "Kapsanmayan", "Kapsam"]] +
        [[m, s, mi, f"%{p}"] for m, s, mi, p in COV] +
        [["Toplam", COV_TOTAL[0], COV_TOTAL[1], f"%{COV_TOTAL[2]}"]],
        [6.0, 3.0, 4.0, 4.0], size=8.5, caption="Kod kapsamı (pytest-cov).",
        align_center_cols=(1, 2, 3))
d.h3("Testlerde bulunan hatalar")
d.table([
    ["Bulgu", "Etkisi", "Düzeltme"],
    ["Şema yüklenirken hata olursa init_db() bağlantıyı açık bırakıyordu.", "Kaynak sızıntısı; T-71’de uyarı.",
     "Hata durumunda bağlantı kapatılıyor."],
    ["Sunucu kapanınca bellekteki paylaşılan bağlantı kapanmıyordu.", "Uzun demoda sızıntı; T-70 sonrası uyarı.",
     "Sunucu kapanırken veri tabanını da kapatıyor."],
    ["Python’un lower() işlevi Türkçe “İ” harfini bozuyor (“İtiraz” → “i̇tiraz”).", "Açıklama metninde hatalı harf.",
     "İşlem adı küçük harfe çevrilmeden kullanılıyor."],
    ["Ön denetimler tek işlevdeydi.", "Bakım güçlüğü.", "Denetim zinciri kuruldu (T-33)."],
    ["Örnek No. 10 tek başına ayırt edilmiyordu.", "Yanlış süre seçilebiliyordu.",
     "Form numarası ve itiraz süresi denetleniyor. Çelişkide tarih ve .ics üretilmiyor."],
    ["Yarım günde dairede “mesai bitimine kadar” yazıyordu.", "Kullanıcı 13.00’ten sonra gidebilirdi.",
     "Ekranda, sesli okumada ve .ics’te 13.00 yazıyor (T-124)."],
    ["Kesin karar ve adli tatilde görülen iş sorulmuyordu.", "Adli tatil uzaması yanlış uygulanabilirdi.",
     "Mahkeme kararında soruluyor; işaretlenirse tarih verilmiyor (T-128)."],
    ["Düzenleme tarihi, tebliğ tarihi diye girilince son gün hesaplanıyordu.", "Süre yanlış günden başlayabilirdi.",
     "İki tarih karşılaştırılıyor; çelişkide tarih yok (T-131–T-136)."],
], [6.6, 4.6, 5.8], size=8.5, caption="Test sırasında bulunan ve düzeltilen hatalar.")
d.h3("Beş ek teknik senaryo")
d.p("Yerel sunucuda eksik tebliğ tarihi, elektronik tebligat ve takvim, istinaf başvuru metni, "
    "cumartesiye rastlayan süre ve yarım gün uyarısı sınandı. İlk turda yarım gün uyarısının takvime "
    "aktarılmadığı görüldü. Uyarı takvim açıklamasına ve iki hatırlatıcıya eklendi. Son turda beş senaryo da "
    "geçti (docs/senaryo-sonuclari.txt). Avukat yanıtından sonra uyarıya 13.00 saati eklendi. Bu kontroller yazılımın davranışını ölçer. Kullanıcı gözlemleri "
    "ve uzman teyidi ayrıca değerlendirilir.")
d.h3("Kabul testinin durumu")
d.p("Kabul testi tasarlandı (4.5.5), protokolü ve kayıt formu hazırlandı (Ek G). Bu raporda kullanıcılarla yapılmış bir "
    "kabul testinin sonucu verilmiyor; bu nedenle kabul kararı da yoktur.")

# ================================================================ 6
d.h1("6. Sonuç ve Öneriler")
d.h3("6.1 Ulaşılanlar")
d.bullets([
    "Altı ekranlı Figma prototipi belge yüklemeden adli yardım bilgisine kadar akışı gösterdi.",
    f"Çalışan prototip belgeyi okuyor, onay alıyor ve son günü hesaplıyor. {RUN} otomatik testin tamamı geçti.",
    "A1 ve A2’nin teyit ettiği on konu ile ek avukat yanıtındaki üç konu testlerle karşılandı (FOG-04).",
    "Eksik tarih, onaysız bilgi, kapsam dışı belge ve süre çelişkisinde tarih üretilmiyor.",
    "Kurallar koddan ayrı ve sürümlü; yayımlanmış kurallar veri tabanında değiştirilemiyor (FOG-09).",
    "Belgeyi sade dille anlatan isteğe bağlı dil modeli açıklaması eklendi; hesap ondan bağımsız çalışıyor.",
])
d.h3("6.2 Test bulguları")
d.p("Testler en çok tarihlerin karışmasında sorun gösterdi. Analizdeki gözlemde K1 ve K3 düzenleme tarihine yönelmişti; ilk sürüm bu "
    "tarihi tebliğ tarihi olarak kabul ediyordu. Şimdi iki tarih yan yana soruluyor, aynı gün girilince onay isteniyor ve "
    "çelişkide son gün verilmiyor (T-131–T-136). Bu değişikliğin kullanıcılara yardım edip etmediği kabul testinde ölçülecek.")
d.h3("6.3 Analizde tasarıma bırakılan işler")
d.table([
    ["İş (analiz raporu s. 20)", "Durum", "Açıklama"],
    ["Beş gönüllüyle kabul testi", "Tasarlandı", "Protokol ve form hazır; sonuç raporlanmadı"],
    ["Yeni uyarı metninin (SG-UYR-03) sınanması", "Yapılmadı", "Metin prototipte var; K-6 göreviyle ölçülecek"],
    ["Kambiyo ödeme emri senaryosu", "Yapıldı", "Altıncı şablon hazırlandı; otomatik testlerle sınandı (T-02, T-03)"],
    ["Kural tablosunun uzman incelemesi", "Kısmen", "Üç açık soruya avukat yanıtı alındı; tablonun tamamı kıdemli uzmanca incelenmedi"],
    ["Kaynak cümlenin gösterilmesi", "Yapıldı", "Yüklenen belgede her alanın geldiği satır gösteriliyor"],
    ["Kalan 20 belge", "Kısmen", "9 yeni kurgusal belge hazırlandı"],
    ["Gerçek telefon fotoğrafıyla OCR ölçümü", "Yapılmadı", "Yalnız fotoğraf benzetimi denendi (FOG-05)"],
    ["Dil modeli denemesi", "Kısmen", "Açıklama özelliği eklendi, denetimleri sahte modelle sınandı; gerçek modelin doğruluğu ve hızı ölçülmedi"],
    ["Adli yardım bürosu ziyareti", "Yapılmadı", "Bilgiler baronun sitesinden alındı [24]"],
], [6.0, 3.6, 7.4], size=8.5, caption="Analizden devralınan işlerin durumu.")
d.h3("6.4 Sınırlılıklar")
d.bullets([
    "Prototip yalnız üç belge türünü hesaplar; diğer türler yönlendirilir.",
    "Dil modeli açıklamasının anlam doğruluğu ve süresi ölçülmedi. Seçilen cümlenin içinde geçen bir kişi adı gizlenmez; yalnız kurgusal belge kullanılmalıdır.",
    "Kullanıcı düzenleme tarihini boş bırakıp o günü tebliğ tarihi diye girerse sistem bunu anlayamaz.",
    "OCR yazılı örnek belgelerle denendi; gerçek telefon fotoğraflarıyla sistematik ölçüm yok (FOG-03, FOG-05).",
    "Yarım günde sürenin uzaması konusunda uygulama birliği yok. Hak kaybı olmaması için süreyi uzatmayan görüşü seçtik (Ek H).",
    "Kesin kararı veya adli tatilde görülen işi kullanıcı işaretler; sistem bunu her belgede anlayamaz.",
    "Takvim 2026 ve 2027 resmî tatilleriyle sınırlıdır [22, 23]; idari izin süreyi uzatmadığı için eklenmedi.",
    "Şifreleme, yetkilendirme ve saklama süreleri (FOG-10–FOG-12) büyük ölçüde tasarım düzeyindedir.",
    "Kabul testinin sonucu yoktur; kullanıcıların son günü doğru bulup bulmadığı bu sürüm için ölçülmüş değildir.",
])
d.h3("6.5 Öneriler")
d.bullets([
    "Kabul testini, 45 yaş üstü kişilerin de olduğu beş kişilik bir grupta protokole göre uygulamak.",
    "Kural tablosunu ve “çok az süre” eşiğini (şu an 2 gün, ekip kararı) kıdemli bir uzmana inceletmek.",
    "Gerçek fotoğraflarla OCR doğruluğunu ve açıklama süresini ölçmek; dil modelini gerçek yanıtlarla iki kişinin değerlendirdiği bir denemede sınamak.",
    "Belge yüklemeyi (OCR) öne çıkarmak, kullanıcı onayını korumak ve geri bildirim (FG-15) eklemek.",
])

# ================================================================ references + appendices
d.h1("Kaynakça (devam)")
d.p("[1]–[17] analiz fazı raporundadır. Bu raporda eklenen kaynaklar:", italic=True)
for ref in [
    "[18] E. Gamma, R. Helm, R. Johnson ve J. Vlissides. Design Patterns: Elements of Reusable Object-Oriented Software. "
    "Addison-Wesley, 1994. Chain of Responsibility ve Strategy kalıpları.",
    "[19] J. Nielsen ve T. K. Landauer. “A mathematical model of the finding of usability problems.” INTERCHI ’93, ACM, 1993, 206–213.",
    "[20] B. Desruisseaux (ed.). Internet Calendaring and Scheduling Core Object Specification (iCalendar). RFC 5545, IETF, 2009.",
    "[21] PostgreSQL Global Development Group. PostgreSQL Documentation, “Exclusion Constraints” ve “Range Types”.",
    "[22] Diyanet. 2026 resmî tatil günleri. https://vakithesaplama.diyanet.gov.tr/icerik.php?icerik=158",
    "[23] Diyanet. 2027 resmî tatil günleri. https://vakithesaplama.diyanet.gov.tr/icerik.php?icerik=159",
    "[24] Eskişehir Barosu. Birim rehberi ve adli yardım belgeleri (29.12.2026). "
    "https://eskisehirbarosu.org.tr/iletisim ve https://eskisehirbarosu.org.tr/adli-yardim-burosu",
    "[25] Tesseract OCR. About, LSTM ve eski motor seçenekleri. https://github.com/tesseract-ocr/tesseract#about",
    "[26] 2429 sayılı Ulusal Bayram ve Genel Tatiller Hakkında Kanun, m. 1–3. Resmî Gazete, 19.03.1981, sayı 17284.",
    "[27] J. Brooke. “SUS: A ‘quick and dirty’ usability scale.” Usability Evaluation in Industry, Taylor & Francis, 1996, 189–194.",
]:
    para = d.p(ref, size=9.5, after=3)
    para.paragraph_format.left_indent = Cm(0.8)
    para.paragraph_format.first_line_indent = Cm(-0.8)

d.h1("Ek E. Test listesi")
d.p("Tüm testler tests/ klasöründedir. Ayrıntılı tablolar docs/test-cases.md dosyasındadır.", size=9.5)
d.table([
    ["Test", "Gereksinim", "Kontrol"],
    ["T-01–T-12", "SG-SÜR-02–09", "Son gün hesabı: olağan, kambiyo, kapıya yapıştırma, e-Tebligat, adli tatil, bayram, yarım gün"],
    ["T-13", "FG-10, SG-UYR-03", "Sonuçta kural kodu, sürüm, tebliğ tarihi ve şekli, iki bitiş saati, uyarı, adli yardım"],
    ["T-14", "SG-UYR-04", "Açıklamada talimat dili yok"],
    ["T-20–T-24", "SG-UYR-01, -02; FG-06–08", "Eksik, yalnız düzenleme, onaysız, gelecek, şüpheli yıl → tarih sorulur"],
    ["T-25–T-28", "FG-16; SG-UYR-05, -06", "Bilinmeyen tür, kapsam dışı, bilinmeyen tebliğ şekli, kişiye özgü soru → yönlendirme"],
    ["T-29", "SG-UYR-07, FG-03", "Okunamayan alan → yeni görüntü"],
    ["T-30–T-32", "SG-UYR-05, SG-SÜR-01", "Süre geçmiş, 2 günden az, denetlenmemiş takvim yılı → yönlendirme"],
    ["T-33, T-34", "4.4.1", "Denetim zincirinin sırası; her tebliğ şekli için strateji"],
    ["T-40–T-43", "SG-SÜR-03, -06; FG-08, -11", "Çalışılmayan günler, adli tatil sınırları, .ics içeriği ve reddi"],
    ["T-50–T-55", "FOG-07, FOG-09; 3.2.5", "Çakışma, yeni sürüm, değiştirme ve silme yasağı, eksik alan, oturum silme"],
    ["T-60–T-71", "FG-07, -08, -11, -12; FOG-07, -11", "Web, API, .ics ve oturum kontrolleri"],
    ["T-80–T-103", "FG-01–04, -14, -16", "Belgeden alan çıkarımı, OCR, dosya yükleme ve onay"],
    ["T-104–T-123", "FG-07, -08, -11, -12, -16", "Form numarası, çelişen süre, kapsam, takvim, PDF ve API"],
    ["T-124–T-130", "SG-SÜR-03, -05, -06; SG-UYR-06", "Yarım gün 13.00, cumartesi, kesin karar, adli tatil istisnası, istinaf notu"],
    ["T-131–T-137", "SG-UYR-02; FG-06, -07", "Tebliğ tarihi düzenleme tarihinden önce veya aynı gün; onay; .ics ve API"],
    ["T-138–T-149", "FG-05, -14; FOG-06–08", "Dil modeli: kapalı varsayılan, satır seçimi, gizleme, ikinci onay, dayanak, tarih ve tavsiye yasağı"],
    ["S01–S05", "FG-08, -11, -12", "Eksik tarih, e-Tebligat, istinaf, cumartesi ve yarım gün uyarısı"],
], [2.4, 4.6, 10.0], size=8.5, caption="Otomatik testlerin listesi.")

d.h1("Ek F. Gereksinim izlenebilirliği", page_break=False)
trace = [
    ("FG-01", "Fotoğraf veya PDF yükleme", "T-92–T-96; K-1 (plan)", "Entegrasyon"),
    ("FG-02", "PDF metin katmanı, değilse OCR", "T-92, T-93, T-100, T-103, T-123", "Birim, entegrasyon"),
    ("FG-03", "Okunamazsa yeni görüntü", "T-29, T-33", "Birim"),
    ("FG-04", "İşlem, kaynak, süre, olay ayrı alan", "CaseInput, session_field; T-54", "Birim, VT"),
    ("FG-05", "Sade açıklama, kaynak cümle", "T-14, T-138–T-149; K-7 (plan)", "Birim, entegrasyon"),
    ("FG-06", "Tarih ve şüpheli yıl denetimi", "T-23, T-24, T-65, T-131–T-133", "Birim, entegrasyon"),
    ("FG-07", "Hesaptan önce onay", "T-22, T-33, T-62", "Birim, entegrasyon"),
    ("FG-08", "Tarih veya onay yoksa son gün yok", "T-20, T-21, T-43, T-64; K-3 (plan)", "Birim, entegrasyon"),
    ("FG-09", "Desteklenen süreleri hesaplama", "T-01–T-12, T-124–T-130", "Birim"),
    ("FG-10", "Dayanak, tebliğ şekli, uyarı", "T-13, T-61", "Birim, entegrasyon"),
    ("FG-11", ".ics hatırlatıcı", "T-42, T-63", "Birim, entegrasyon"),
    ("FG-12", "Adli yardım bilgisi", "T-13, T-26, T-69", "Birim, entegrasyon"),
    ("FG-13", "Sesli okuma", "Sistem kontrolü; K-4 (plan)", "Sistem"),
    ("FG-14", "Aydınlatma ve rıza", "Figma ekran 1; T-94, T-122, T-144", "Entegrasyon"),
    ("FG-15", "Açıklamaya geri bildirim (C)", "Uygulanmadı", "–"),
    ("FG-16", "Belge türü kuralı belirler", "T-02, T-25, T-26, T-104–T-111, T-128", "Birim"),
    ("FOG-01", "Ana akış en çok üç görev", "K-1, K-2, K-4 (plan)", "Kabul testi bekleniyor"),
    ("FOG-02", "WCAG 2.1 AA [14]", "Sistem kontrolleri; mobil 390 px", "Sistem"),
    ("FOG-03", "Açıklama 15 sn içinde", "Süre ölçülmedi", "Ölçülmedi"),
    ("FOG-04", "Uzman teyitli senaryolar", f"Tablo {FOG04_TABLE}", "Birim"),
    ("FOG-05", "OCR eşleşmesi ≥ %90", "Analiz OCR denemesi; test belgeleri", "Gerçek fotoğrafla ölçülmedi"),
    ("FOG-06", "Her sonuç kurala izlenebilir", "Her sonuçta gerekçe kodları; T-13", "Birim"),
    ("FOG-07", "Veri azaltma, belge saklanmaz", "T-55, T-70", "VT, entegrasyon"),
    ("FOG-08", "Kişiye özgü hukuki görüş yok", "T-14, T-28, T-141", "Birim"),
    ("FOG-09", "Sürümlü kurallar koddan ayrı", "T-50–T-53", "VT"),
    ("FOG-10", "Şifreleme", "Tasarım (PostgreSQL)", "Prototipte yok"),
    ("FOG-11", "Erişim sınırı", "T-66, T-68", "Entegrasyon"),
    ("FOG-12", "İşleme ve saklama kuralları", "purge_expired_sessions(); Figma ekran 1", "Tasarım"),
]
d.table([["Kod", "Gereksinim", "Nasıl doğrulandı", "Seviye"]] + [list(r) for r in trace],
        [1.7, 5.3, 6.2, 3.8], size=8, caption="Gereksinimler ve doğrulama yolları.")

d.h1("Ek G. Kullanılabilirlik testi belgeleri", page_break=False)
d.bullets([
    [("Kullanilabilirlik_Testi_Protokolu.docx: ", {"b": 1}),
     "amaç ve kabul ölçütü, katılımcı seçimi, ortam, görevler ve gözlemci kuralları ve basılacak kurgusal "
     "Belge A, B ve C."],
    [("Kullanilabilirlik_Testi_Bos_Form.xlsx: ", {"b": 1}),
     "boş kayıt formu; süre ortalamalarını, SUS puanını [27] ve kabul kararını formülle hesaplar."],
    [("Test adresi: ", {"b": 1}), ("http://127.0.0.1:8000/?today=2026-12-08", {"code": 1}),
     " — “bugün” sabitlenir; test hangi gün yapılırsa yapılsın beklenen sonuçlar aynıdır."],
])

d.h1("Ek H. Ek avukat yanıtı", page_break=False)
d.p("Uygulama sırasında açık kalan üç soruyu bir avukata yazılı olarak sorduk. Yanıt özetlenmiştir; tam kayıt "
    "Uzman_Gorusu_Kaydi.docx dosyasındadır. A1 ve A2 görüşmeleri analiz raporu Ek D’dedir.")
d.table([
    ["Soru", "Yanıt (özet)", "Uygulamadaki karşılığı"],
    ["1. İstinaf dilekçesi nereye verilir?",
     "Kararı veren mahkemeye veya başka bir yer mahkemesine (HMK m. 343). Başvuru tarihi dilekçenin kaydedildiği tarihtir. "
     "Harç ve giderler ödenir (m. 344). İnceleme bölge adliye mahkemesindedir.",
     "Mevcut metin doğrulandı. Kayıt tarihi ve harç notu eklendi."],
    ["2. Son gün cumartesiyse?",
     "Süre ilk iş gününe uzar; daire ve UYAP için aynıdır (İİK m. 19, HMK m. 93).",
     "Mevcut hesap doğrulandı: 12.12.2026 → 14.12.2026."],
    ["3. Son gün yarım günse?",
     "Güvenli kabulde süre uzamaz; farklı görüşler ve kararlar vardır. Dairede 13.00’e, UYAP’ta 23.59’a kadar işlem yapılır "
     "(2429 sayılı Kanun m. 1–2 [26], HMK m. 445). İdari izin süreyi uzatmaz.",
     "Tarih değişmedi. “Mesai bitimi” yerine “saat 13.00” yazıldı."],
], [3.6, 8.2, 5.2], size=8.5, caption="Ek avukat yanıtı ve etkisi.")
d.p("Yanıtta anılan yargı kararlarını kendimiz doğrulayamadığımız için kaynak göstermedik.", size=9.5)

d.h1("Yapay zekâ kullanımı", page_break=False)
d.p("Geliştirme: kodun, testlerin ve bu raporun taslağının hazırlanmasında Claude (Anthropic) kullanıldı. Hukuki kurallar "
    "mevzuata, avukat yanıtlarına ve ekibin kayıtlarına dayanır. İçeriğin son kontrolü ve sorumluluğu proje ekibine aittir.")
d.p("Prototip: isteğe bağlı “Belge ne diyor?” açıklaması, OpenAI uyumlu bir servis üzerinden bir dil modeli çağırır. Önerilen ayarlar "
    "Gemini API (gemini-helium, düşük efor) veya yerelde Ollama’dır (qwen2.5:7b). Ayar yapılmazsa özellik kapalıdır. Yalnız kurgusal belgeyle kullanılır.")


# Contents: a real TOC field with entries already filled in (update in Word with F9 to refresh page numbers).
TOC_PAGES = {'4. Tasarım': 3, '4.1 Arayüzler': 3, '4.2 Veri tabanı': 8, '4.3 Gömülü sistem': 10, '4.4 Yazılım tasarımı': 11, '4.5 Test tasarımı': 15, '5. Uygulama': 18, '5.1 Arayüz gerçeklemeleri': 18, '5.2 Veri tabanı gerçeklemeleri': 20, '5.3 Gerçeklenen testler': 21, '6. Sonuç ve Öneriler': 24, 'Kaynakça (devam)': 26, 'Ek E. Test listesi': 27, 'Ek F. Gereksinim izlenebilirliği': 27, 'Ek G. Kullanılabilirlik testi belgeleri': 28, 'Ek H. Ek avukat yanıtı': 28, 'Yapay zekâ kullanımı': 29}


def fill_toc(anchor):
    from docx.enum.style import WD_STYLE_TYPE
    from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    for level in (1, 2):
        st = d.d.styles.add_style(f"toc {level}", WD_STYLE_TYPE.PARAGRAPH)
        st.base_style = d.d.styles["Normal"]
        st.font.size, st.font.bold = Pt(10.5 if level == 1 else 10), level == 1
        fmt = st.paragraph_format
        fmt.left_indent, fmt.space_after = Cm(0 if level == 1 else 0.6), Pt(2)
        fmt.tab_stops.add_tab_stop(Cm(16.8), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)

    def el(tag, **attrs):
        e = OxmlElement(tag)
        for k, v in attrs.items():
            e.set(qn("w:" + k), str(v))
        return e

    def run(*children):
        r = el("w:r")
        r.extend(children)
        return r

    def text(tag, value):
        t = el(tag)
        t.text = value
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        return t

    heads = [p for p in d.d.paragraphs if p.style.name in ("Heading 1", "Heading 2") and p.text.strip()]
    for n, head in enumerate(heads):
        name = f"_Toc{100000 + n}"
        start = el("w:bookmarkStart", id=500 + n, name=name)
        head._p.insert(1 if head._p.pPr is not None else 0, start)
        head._p.append(el("w:bookmarkEnd", id=500 + n))
        para = anchor.insert_paragraph_before("", style=f"toc {head.style.name[-1]}")
        if n == 0:
            para._p.append(run(el("w:fldChar", fldCharType="begin")))
            para._p.append(run(text("w:instrText", 'TOC \\o "1-2" \\h \\z \\u')))
            para._p.append(run(el("w:fldChar", fldCharType="separate")))
        link = el("w:hyperlink", anchor=name)
        link.append(run(text("w:t", head.text.strip())))
        link.append(run(el("w:tab")))
        link.append(run(text("w:t", str(TOC_PAGES.get(head.text.strip(), "")))))
        para._p.append(link)
        if n == len(heads) - 1:
            para._p.append(run(el("w:fldChar", fldCharType="end")))


fill_toc(toc_anchor)
d.save(OUT)
print("saved", OUT, "figs", d.fig, "tables", d.tab)
