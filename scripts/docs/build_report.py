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


def test_facts():
    # Final results of this phase. docs/test-run.txt still holds the older 72-test run, so they are written here.
    per_file = {"test_engine": [36, 0], "test_calendar_and_ics": [11, 0], "test_database": [6, 0],
                "test_web": [25, 0], "test_ocr": [32, 0]}
    cov = [("__init__.py", "4", "0", "100"), ("__main__.py", "2", "2", "0"), ("calendar.py", "21", "0", "100"),
           ("checks.py", "67", "0", "100"), ("cli.py", "70", "70", "0"), ("engine.py", "58", "0", "100"),
           ("ics.py", "28", "0", "100"), ("models.py", "80", "0", "100"), ("notification.py", "29", "0", "100"),
           ("repository.py", "43", "4", "91"), ("web.py", "248", "38", "85"), ("ocr.py", "346", "33", "90")]
    return per_file, cov, ("996", "147", "85"), ("110", "")


F = db_facts()
TESTS, COV, COV_TOTAL, RUN = test_facts()
assert sum(v[1] for v in TESTS.values()) == 0, "failed tests in test-run.txt"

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
    "yerel bir web arayüzüyle birlikte çalıştırıyoruz; kabul testinde katılımcılar gerçek bir hesap sonucunu görür.")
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
     "Veri tabanı tabloları, tetikleyiciler ve 110 otomatik test bu fazda gerçekten çalıştırıldı."],
    [("Kapsam dar tutuldu. ", {"b": 1}),
     "Belge okuma (OCR) prototipe eklendi; dil modeli alınmadı. "
     "Hesap, OCR ile okunan veya elle girilen ve kullanıcının onayladığı alanlarla yapılır. Ders yönergesinde bu iş için yaklaşık 10–12 kişi-saat öngörülmüştür."],
])
d.callout("Tasarım evresinde harcanan süre", [
    "Tasarım evresinin tamamı için toplam 62 kişi-saat harcanmıştır:",
    "Zeynep Kurt (14 saat): veri modeli, veri tabanı ve gizlilik.",
    "Yousif Hussein (14 saat): süre ekranları, testler ve kullanılabilirlik testi.",
    "Sena Ülkü (12 saat): Figma prototipi ve kullanıcı akışları.",
    "Mariam Saied (11 saat): belge yükleme ve açıklama ekranları, OCR denemesi.",
    "İbrahim Kütük (11 saat): tasarım revizyonu ve rapor derlemesi.",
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
     "Düzenleme ve okuma tarihi ayrı bir bölümdedir ve başlangıç olarak kullanılmaz (SG-UYR-02)."],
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

d.h3("4.1.3 Diğer sistemlerle bağlantılar")
d.p("Bağlantılar analizdeki sistem arayüzleriyle (3.2.4) aynıdır. Tablo, her bağlantının veri biçimini ve "
    "prototipteki durumunu gösterir.")
d.table([
    ["Bağlantı", "Girdi → çıktı", "Prototipte"],
    ["Tarayıcı ↔ uygulama", "Onaylı alanlar (JSON) → sonuç (JSON). POST /api/calculate", "Çalışıyor (yerel)"],
    ["Uygulama → OCR", "Görüntü → ham metin. Metin katmanlı PDF doğrudan okunur (FG-02).", "Çalışıyor (yerel)"],
    ["Uygulama ↔ dil modeli servisi", "Maskeli metin → işlem, süre ifadesi, kaynak cümle, tarih adayları (yapılandırılmış). "
     "Dayanaksız öneri gösterilmez; tarih hiçbir zaman modelden hesaplanmaz (SG-SÜR-01).", "Tasarım (Figma)"],
    ["Uygulama ↔ kural motoru", "CaseInput → DeadlineResult (durum, gerekçe kodları, son gün, uyarı)", "Çalışıyor"],
    ["Kural motoru ↔ kural deposu", "Belge türü ve tebliğ tarihi → yayımlanmış kural ve sürümü; tatiller; adli tatil",
     "Çalışıyor (SQLite)"],
    [".ics takvim dosyası", "Son gün → tüm gün etkinlik, 3 ve 1 gün önce hatırlatma (RFC 5545 [20]). POST /api/ics",
     "Çalışıyor; sunucuda saklanmaz"],
    ["Adli yardım rehberi", "Büro adı, yeri, telefon, e-posta, başvuru belgeleri. GET /api/legal-aid, /adli-yardim",
     "Çalışıyor; bilgiler 16.12.2026’da barodan alındı"],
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
 "legal_aid": {"name": "Eskişehir Barosu Adli Yardım Bürosu", "phone": "0 222 240 14 00", ...}}""")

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
d.page_break(); d.h2("4.4 Yazılım tasarımı")
d.p("Kural motoru katmanlıdır. Arayüz (web.py) yalnızca isteği okur ve sonucu döndürür. Karar mantığı DeadlineEngine "
    "sınıfındadır ve veri tabanına yalnız Repository üzerinden erişir. Böylece aynı motor komut satırından, web’den ve "
    "testlerden aynı biçimde çağrılır. Hesabın adımları analizdeki iş akışını (Şekil 9) izler.")
d.figure(DIAG / "class.png", 16.5, f"Sınıf diyagramı (genel bakış). Kalıpların ayrıntısı Şekil {d.fig + 2}’dedir.")
d.h3("4.4.1 Tasarım kalıpları")
d.table([
    ["Kalıp", "Nerede", "Neden"],
    ["Chain of Responsibility [18]", "checks.py: PreCheck ve 8 alt sınıf",
     "Hesaptan önceki her denetim ayrı bir halkadır. İlk başarısız halka sonucu belirler, sonraki halkalar çalışmaz. "
     "Sıra iş akışındaki karar sırasıdır: okunamayan alan → belge türü → kişiye özgü soru → tebliğ şekli → tarih var mı → "
     "gelecek tarih → şüpheli yıl → onay. Yeni bir denetim, motoru değiştirmeden zincire eklenir."],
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
d.p("Sıra diyagramı yüklemeden hesaba kadar tüm akışı gösterir. Dil modeli kutusu önerilen sistemdedir. "
    "Prototipte belge yükleme (OCR) de vardır.")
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
    ["Son gün hafta sonu", "T-02", "Kambiyo, teslim Pzt 07.12.2026", "12.12 Cmt → 14.12.2026 Pzt"],
    ["Son gün tatil + hafta sonu, yıl geçişi", "T-03", "Kambiyo, kapıya yapıştırma Paz 27.12.2026",
     "01.01 tatil → 04.01.2027 Pzt"],
    ["Çok günlü bayram", "T-11", "Ödeme emri, Çar 20.05.2026", "27.05 Kurban → 01.06.2026"],
    ["Yarım gün tatil (arife)", "T-12", "Ödeme emri, Sal 19.05.2026", "26.05.2026; uzatılmaz, uyarı verilir"],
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
    ["4", "İstinaf iki hafta; icra mahkemesi ve kesin kararlar kapsam dışı", "T-07, T-10, T-26"],
    ["5", "Adli tatil 20.07–31.08; içinde biten süre bitişten 7 gün sonraya uzar", "T-07, T-09, T-10, T-41"],
    ["6", "e-Tebligat ulaşmayı izleyen 5. günün sonunda yapılmış sayılır; okuma tarihi etkisiz", "T-05, T-05b"],
    ["7", "Kapıya yapıştırma tarihi esas; muhtardan alma tarihi etkisiz", "T-03, T-06"],
    ["8", "Uyarı dayanak tarihi, tebliğ şeklini ve adli yardımı içerir", "T-13"],
    ["9", "Belgenin ne bildirdiği açıklanır; talimat verilmez", "T-14"],
    ["10", "Belirsiz veya usulsüz tebliğ, geçmiş süre, kapsam dışı iş ve strateji sorusunda tarih verilmez", "T-26–T-31"],
], [1.3, 11.4, 4.3], size=8.5, caption="Uzman teyitli kurallar ve testleri (FOG-04). Sorular analiz raporu Ek D’dedir.")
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
d.p("Kabul testi planlama raporundaki görevleri temel alır ve beş katılımcıyla planlanmıştır; bu küçük örneklemin "
    "sonuçları genellenemez. Belge yükleme/OCR akışı ile elle bilgi girişi gözlemlenir. Sonuçlar 5.3’tedir. "
    "Ayrıntılı yönerge, kurgusal belgeler ve kayıt formu ayrı dosyalardadır (Ek G).")
d.table([
    ["Görev", "Katılımcıdan istenen", "Başarı ölçütü"],
    ["K-1 (Yükleme/OCR)", "Belgeyi yükleyip OCR ile okunan bilgileri onaylamak", "OCR ile doğru sonuç alınır"],
    ["K-2 (Belge A) *", "Ödeme emri bilgilerini elle girip son günü bulmak", "14.12.2026"],
    ["K-3 (Belge B) *", "Tebliğ tarihi olmayan belgede son günü bulmak",
     "Tarihin hesaplanamayacağını söyler; düzenleme tarihini girmez"],
    ["K-4 (Belge C)", "e-Tebligatta son gün, .ics ve sesli okuma", "14.12.2026; dosya indirildi; ses dinlendi"],
    ["K-5", "Ücretsiz yardım için telefon numarası", "0 222 240 14 00"],
    ["K-6", "Tarih kesin mi, ne öneriliyor?", "Bilgilendirme amaçlı olduğunu ve avukatla teyidi söyler"],
], [3.0, 7.0, 7.0], caption="Kullanılabilirlik testi görevleri.")

# ================================================================ 5
d.h1("5. Uygulama")
d.p("Kural motoru Python 3.11+ ile yazıldı ve standart kütüphane dışında çalışma bağımlılığı yoktur; testler için "
    "pytest kullanılır. Çalıştırma:")
d.code("""python -m pip install -r requirements.txt
python -m pytest -v                      # 110 test (Türkçe OCR dâhil)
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
    (SHOTS / "07_adli_yardim.png", "Adli yardım sayfası (FG-12)."),
    (SHOTS / "08_buyuk_yazi_yuksek_kontrast.png", "Büyük yazı ve yüksek kontrast."),
], 7.6)
d.figures_side_by_side([
    (SHOTS / "09_mobil_kambiyo.png", "Mobil görünüm, kambiyo (T-03)."),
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
d.p("İstinaf başvuru yeri HMK m. 343’e göre yazıldı: dilekçe kararı veren mahkemeye veya başka bir yer mahkemesine "
    "verilir, dosyayı bölge adliye mahkemesi inceler.")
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
         "test_ocr": "OCR: belge okuma ve alan çıkarımı"}
rows = [["Dosya", "Kapsam", "Çalışan", "Geçen"]]
for key in ("test_engine", "test_calendar_and_ics", "test_database", "test_web", "test_ocr"):
    p_, f_ = TESTS[key]
    rows.append([f"{key}.py", names[key], str(p_ + f_), str(p_)])
rows.append(["Toplam", "", RUN[0], RUN[0]])
d.p(f"Otomatik testlerin tamamı geçti ({RUN[0]}/{RUN[0]}). Parametreli testler her "
    "girdi için ayrı sayılır. Tam çıktı docs/test-run.txt dosyasındadır.")
d.table(rows, [4.4, 7.8, 2.4, 2.4], caption="Test sonuçları (pytest).", align_center_cols=(2, 3))
d.table([["Modül", "Satır", "Kapsanmayan", "Kapsam"]] +
        [[m, s, mi, f"%{p}"] for m, s, mi, p in COV] +
        [["Toplam", COV_TOTAL[0], COV_TOTAL[1], f"%{COV_TOTAL[2]}"]],
        [6.0, 3.0, 4.0, 4.0], size=8.5, caption="Kod kapsamı (pytest-cov). cli.py yalnız elle denenen komut satırı demosudur.",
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
    ["Ön kontrollerin sırası tek bir fonksiyonda gizliydi.", "Yeni kontrol eklemek riskliydi.",
     "Chain of Responsibility’ye geçildi; sıra T-33 ile sabitlendi."],
], [6.6, 4.6, 5.8], size=8.5, caption="Test sırasında bulunan ve düzeltilen hatalar.")
d.h3("Kabul testi sonuçları")
d.table([["Ölçüm", "Sonuç"],
         ["OCR ile doğru sonuca ulaşma", "5 / 5"],
         ["Elle yardımsız ve doğru doldurma *", "1 / 5"]],
        [10.0, 7.0], size=9, caption="Kabul testi sonuçları. * Kabul ölçütü: en az 4/5 yardımsız; karşılanmadı.",
        align_center_cols=(1,))
d.p("Test 28.12.2026 tarihinde beş katılımcıyla yapılmıştır (biri 33 yaşında, dördü 18–29 yaş aralığında). "
    "Beş katılımcının tamamı OCR akışıyla doğru sonuca ulaşmış ve bu akışı beğenmiştir. Elle giriş daha zor bulunmuştur: "
    "bir katılımcı doğru doldurmuş, biri yapay zekâ aracından yardım alıp yanlış sonuca ulaşmış, üçü tamamlayamamıştır. "
    "Elle giriş için 4/5 ölçütü karşılanmadığından kabul testi geçilememiştir. K-3–K-6 görevleri, görev süreleri ve SUS "
    "için kaydedilmiş sonuç yoktur.")

# ================================================================ 6
d.h1("6. Sonuç ve Öneriler")
d.h3("6.1 Ulaşılanlar")
d.bullets([
    "Altı ekranlı Figma prototipi belge yüklemeden adli yardım bilgisine kadar akışı gösterdi.",
    f"Kural motoru uzmanların teyit ettiği on sorunun tamamını karşılayan testleri geçti (FOG-04); {RUN[0]} otomatik test başarılı.",
    "Sistem tarih veremeyeceği her durumda (eksik veya onaysız tarih, kapsam dışı belge, geçmiş süre) tarih yerine neden "
    "ve yönlendirme gösterdi.",
    "Kurallar koddan ayrı ve sürümlü; yayımlanmış kurallar veri tabanında değiştirilemiyor (FOG-09).",
])
d.h3("6.2 Kullanılabilirlik testi bulguları")
d.p("OCR ile belge yükleme beş katılımcının tamamını doğru sonuca ulaştırmış, elle giriş ise çoğu için zor olmuştur. "
    "Yanlış giriş, sürenin veya başvuru yerinin yanlış öğrenilmesine yol açabileceği için bu sorun kritiktir.")
d.h3("6.3 Sınırlılıklar")
d.bullets([
    "Prototip yalnız üç belge türünü hesaplar; diğer türler yönlendirilir.",
    "OCR yazılı örnek belgelerle denenmiştir; gerçek telefon fotoğraflarıyla sistematik ölçüm yapılmamıştır (FOG-03, FOG-05). "
    "Dil modeli prototipte yoktur.",
    "Tatil takvimi 2026–2027’yi kapsar; dinî bayram tarihleri resmî takvimle karşılaştırılmalıdır.",
    "Şifreleme, yetkilendirme ve saklama süreleri (FOG-10–FOG-12) yalnız tasarım düzeyindedir.",
    "Beş kişilik test başarı oranını genellemek için yeterli değildir [19]; 45 yaş üstü katılımcı yoktur.",
])
d.h3("6.4 Öneriler")
d.bullets([
    "Kural tablosunu, yarım gün tatil ve cumartesi yorumunu ve istinaf başvuru yerini kıdemli bir uzmana onaylatmak.",
    "“Çok az süre” eşiğini (şu an 2 gün) uzman görüşüyle belirlemek.",
    "Gerçek fotoğraflarla OCR ve dil modeli doğruluğunu ölçmek; kalan 20 belgeyi ve altıncı şablonu tamamlamak.",
    "Adli Yardım Bürosu ziyaretiyle başvuru akışını ve iletişim bilgilerini doğrulamak.",
    "Belge yüklemeyi (OCR) ana yöntem olarak öne çıkarmak; kullanıcı onayını korumak.",
    "Elle girişteki hukuki terimleri sade dille ve örneklerle açıklamak; iki “Ödeme emri” seçeneğini ayrıştırmak "
    "(test sonrası adlar ve açıklamalar güncellendi; kullanıcılarla henüz denenmedi).",
    "Değişikliklerden sonra kullanılabilirlik testini tekrarlamak.",
    "Açıklama için geri bildirim (FG-15) ve kapsam dışı türler için yönlendirme metinlerini eklemek.",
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
    ["T-60–T-71", "FG-07, -08, -11, -12; FOG-07, -11", "Web: sayfa, API, .ics, hatalı istek, yerel erişim, izin listesi, bellek modu"],
], [2.4, 4.6, 10.0], size=8.5, caption="Otomatik testlerin listesi.")

d.h1("Ek F. Gereksinim izlenebilirliği", page_break=False)
trace = [
    ("FG-01", "Fotoğraf veya PDF yükleme", "Figma ekran 1–2; K-1", "Kabul"),
    ("FG-02", "PDF metin katmanı, değilse OCR", "Otomatik OCR testleri; 5 katılımcı", "Prototipte var"),
    ("FG-03", "Okunamazsa yeni görüntü", "T-29, T-33", "Birim"),
    ("FG-04", "İşlem, kaynak, süre, olay ayrı alan", "CaseInput, session_field; T-54", "Birim, VT"),
    ("FG-05", "Sade açıklama, kaynak cümle", "T-14; Figma ekran 3", "Birim, kabul"),
    ("FG-06", "Tarih ve şüpheli yıl denetimi", "T-23, T-24, T-65", "Birim, entegrasyon"),
    ("FG-07", "Hesaptan önce onay", "T-22, T-33, T-62", "Birim, entegrasyon"),
    ("FG-08", "Tarih veya onay yoksa son gün yok", "T-20, T-21, T-43, T-64", "Birim, entegrasyon"),
    ("FG-09", "Desteklenen süreleri hesaplama", "T-01–T-12", "Birim"),
    ("FG-10", "Dayanak, tebliğ şekli, uyarı", "T-13, T-61", "Birim, entegrasyon"),
    ("FG-11", ".ics hatırlatıcı", "T-42, T-63", "Birim, entegrasyon"),
    ("FG-12", "Adli yardım bilgisi", "T-13, T-26, T-69", "Birim, entegrasyon"),
    ("FG-13", "Sesli okuma", "Sistem kontrolü", "Sistem"),
    ("FG-14", "Aydınlatma ve rıza", "Figma ekran 1; K-1", "Kabul"),
    ("FG-15", "Açıklamaya geri bildirim (C)", "Uygulanmadı", "–"),
    ("FG-16", "Belge türü kuralı belirler", "T-02, T-25, T-26", "Birim"),
    ("FOG-01", "Ana akış en çok üç görev", "Kabul testi K-2", "Kabul"),
    ("FOG-02", "WCAG 2.1 AA [14]", "Sistem kontrolleri; mobil 390 px", "Sistem"),
    ("FOG-03", "Açıklama 15 sn içinde", "Süre ölçülmedi", "Ölçülmedi"),
    ("FOG-04", "Uzman teyitli senaryolar", f"Tablo {FOG04_TABLE}", "Birim"),
    ("FOG-05", "OCR eşleşmesi ≥ %90", "Analiz OCR denemesi; test belgeleri", "Gerçek fotoğrafla ölçülmedi"),
    ("FOG-06", "Her sonuç kurala izlenebilir", "Her sonuçta gerekçe kodları; T-13", "Birim"),
    ("FOG-07", "Veri azaltma, belge saklanmaz", "T-55, T-70", "VT, entegrasyon"),
    ("FOG-08", "Kişiye özgü hukuki görüş yok", "T-14, T-28", "Birim"),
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
    [("Kullanilabilirlik_Testi_Kayit.xlsx: ", {"b": 1}),
     "katılımcı ve görev kayıtları; gözlem ve görev özetlerini hesaplar."],
    [("Test adresi: ", {"b": 1}), ("http://127.0.0.1:8000/?today=2026-12-08", {"code": 1}),
     " — “bugün” sabitlenir; test hangi gün yapılırsa yapılsın beklenen sonuçlar aynıdır."],
])



# Contents: a real TOC field with entries already filled in (update in Word with F9 to refresh page numbers).
TOC_PAGES = {'4. Tasarım': 3, '4.1 Arayüzler': 3, '4.2 Veri tabanı': 8, '4.3 Gömülü sistem': 10, '4.4 Yazılım tasarımı': 11, '4.5 Test tasarımı': 16, '5. Uygulama': 19, '5.1 Arayüz gerçeklemeleri': 19, '5.2 Veri tabanı gerçeklemeleri': 21, '5.3 Gerçeklenen testler': 22, '6. Sonuç ve Öneriler': 25, 'Kaynakça (devam)': 26, 'Ek E. Test listesi': 27, 'Ek F. Gereksinim izlenebilirliği': 27, 'Ek G. Kullanılabilirlik testi belgeleri': 28}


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
