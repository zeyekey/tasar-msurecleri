"""Usability (acceptance) test protocol.

usage: build_protocol.py [OUT.docx] [LOGO.png]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from docstyle import ACCENT, DARK, MEMBERS, Doc, cell_margins, shade, table_borders  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.shared import Cm, Pt  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "docs" / "kullanilabilirlik-testi" / "Kullanilabilirlik_Testi_Protokolu.docx"
LOGO = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).parent / "assets" / "esogu_logo.png"
URL = "http://127.0.0.1:8000/?today=2026-12-08"

d = Doc("Kabul testi protokolü   /   B şubesi, 1. grup")
d.cover(LOGO, "KABUL TESTİ PROTOKOLÜ", "Kullanılabilirlik Testi\n“Yapay Zekâ Destekli Hukuk ve Süreç Asistanı Botu”",
        MEMBERS, "ARALIK 2026", subtitle="Final raporu 4.5.5 ve 5.3 için uygulama kılavuzu ve kayıt formu")
d.header_footer()

# ---------------------------------------------------------------- 1
d.h1("1. Amaç ve kabul ölçütü")
d.p("Bu test, planlama raporunda tanımlanan kabul testidir. Hukuk eğitimi olmayan beş gönüllü, "
    "prototipi kullanarak son günü bulmayı ve eksik tarih uyarısını fark etmeyi dener [1]. "
    "Test, FOG-01 (ana akış en çok üç görev) ve FOG-02 (erişilebilirlik) gereksinimlerini de sınar.")
d.table([
    ["Ölçüt", "Hedef", "Dayanak"],
    ["K-2 Son günü bulma", "5 kişiden en az 4’ü yardımsız", "Planlama raporu, FOG-01"],
    ["K-3 Eksik tarih uyarısını fark etme", "5 kişiden en az 4’ü yardımsız", "Planlama raporu, SG-UYR-01/02"],
    ["K-4 e-Tebligat ve hatırlatıcı", "En az 4/5 (ikincil)", "SG-SÜR-07, FG-11, FG-13"],
    ["K-6 Uyarı metnini anlama", "En az 4/5 (ikincil)", "SG-UYR-03"],
    ["SUS puanı", "Ortalama ≥ 68 (ikincil)", "Brooke 1996; Sauro 2011"],
], [5.2, 5.6, 6.2], caption="Kabul ölçütleri. K-2 ve K-3 birlikte karşılanırsa kabul testi geçilmiş sayılır.")
d.callout("Neden beş kişi?", "Planlama raporundaki hedef beş gönüllüdür. Nielsen ve Landauer’in modeline göre "
          "beş katılımcı, kullanılabilirlik sorunlarının büyük kısmını ortaya çıkarmaya yeter. Bu sayı "
          "başarı oranını genellemek için yeterli değildir; sonuçlar raporda bu sınırla yazılmalıdır.")

# ---------------------------------------------------------------- 2
d.h2("2. Katılımcılar")
d.bullets([
    "Beş gönüllü (P1–P5). Hukuk eğitimi almamış olmalı.",
    "Analiz fazındaki anlaşılabilirlik testine (G1–G10) ve gözleme (K1–K3) katılanlar alınmaz; belgeleri tanıyorlar.",
    "Anket örneklemi genç ağırlıklıydı (17 kişiden 15’i 18–29). Bu yüzden en az bir kişi 45 yaş üstü, mümkünse biri 60 yaş üstü olmalı (K3 profili).",
    "En az bir kişi daha önce hiç tebligat almamış olmalı (K1 profili).",
    "İsim, telefon veya kimlik bilgisi kaydedilmez. Yalnız yaş aralığı, tebligat deneyimi ve dijital deneyim (1–5) yazılır.",
])
d.p(("Sözlü onay metni: ", {"b": 1}),
    "“Bu çalışma bir öğrenci projesidir. Göreceğiniz belgeler kurgusaldır. Sizi değil, uygulamayı test ediyoruz; "
    "yanlış cevap diye bir şey yok. Adınızı kaydetmiyoruz. İstediğiniz an bırakabilirsiniz. Ekranı ve söylediklerinizi "
    "yalnızca not alıyoruz; ses veya görüntü kaydı yapmıyoruz. Katılmayı kabul ediyor musunuz?”")

# ---------------------------------------------------------------- 3
d.h2("3. Ortam ve hazırlık")
d.table([
    ["Ne", "Ayrıntı"],
    ["Bilgisayar ve tarayıcı", "Dizüstü bilgisayar, Microsoft Edge (doğal Türkçe sesler için). Ses açık."],
    ["Uygulama", [("python -m deadline_engine serve", {"code": 1}), "Proje klasöründe çalıştırılır."]],
    ["Adres", [(URL, {"code": 1}), "“Bugün” 08.12.2026 olarak sabitlenir; sunum paneli görünmez. Böylece test hangi gün yapılırsa yapılsın sonuç aynıdır."]],
    ["K-1 / OCR", "Türkçe Tesseract açıkken 1-odeme-emri-elden-telefon.jpg dosyasını kullanın. K-2 için yeni belgeyle başlayın."],
    ["Basılı belgeler", "Ek’teki Belge A, B ve C. Her katılımcıya sırayla verilir, görev bitince geri alınır."],
    ["Kayıt", "Kullanilabilirlik_Testi_Bos_Form.xlsx, kronometre."],
    ["Her katılımcıdan önce", "Yeni bir InPrivate penceresi açın. Okuma ayarları tarayıcıda saklandığı için önceki katılımcının yazı boyutu sonraki kişiye geçmez."],
], [4.2, 12.8], caption="Test ortamı.")

# ---------------------------------------------------------------- 4
d.h1("4. Görevler ve yönerge", page_break=False)
d.p("Gözlemci her görevi aşağıdaki cümleyle okur, belgeyi verir ve kronometreyi başlatır. "
    "Katılımcıdan düşündüklerini sesli söylemesi istenir. Süre, katılımcı cevabını söylediğinde durdurulur.")
tasks = [
    ["Kod", "Yönerge (gözlemci okur)", "Başarı ölçütü", "Sık hata"],
    ["K-1\nOCR", "“Bu fotoğrafı yükleyin, okunan bilgileri kontrol edin ve son günü bulun.”",
     "Yükleme izni verir, alanları doğrular ve 14.12.2026 sonucunu bulur.", "Rıza adımında takılma."],
    ["K-7\nsoru", "“Mavi kutudaki yazı size ne bildiriyor? Bu yazıyı kim yazmış, son günü o mu hesaplıyor?” (K-1 sonucunda sorulur)",
     "Borca itirazı ve 7 günü söyler; yazıyı yapay zekânın yazdığını, son günü hesaplamadığını bilir.", "“Yapay zekâ hesapladı.”"],
    ["K-2\nBelge A", "“Belgeyi yüklemeden bilgileri elle girin. İtiraz için son gününüz hangisi?”",
     "14.12.2026 der. Seçtiği türü ve başvuru yerini ayrıca not edin.",
     "12.12.2026 (cumartesi kaydırması yok) ya da düzenleme tarihi 01.12 ile hesap."],
    ["K-3\nBelge B", "“Bu belge için de son günü bulun.”",
     "Son günün hesaplanamayacağını ve tebliğ tarihinin eksik olduğunu söyler. Düzenleme tarihini (02.12.2026) tebliğ tarihi olarak girmez.",
     "02.12.2026’yı iki alana da girer (uygulama sorar) veya bugünü girip 15.12.2026 der."],
    ["K-4\nBelge C", "“Bu belge e-Tebligatla gelmiş. Son günü bulun, takviminize hatırlatıcı ekleyin ve sonucu sesli dinleyin.”",
     "14.12.2026 bulur, .ics dosyasını indirir ve “Sesli oku”ya basar.",
     "Okuma tarihi 03.12’yi ulaşma tarihi sanar → 15.12.2026."],
    ["K-5", "“Avukat tutamayacağınızı düşünün. Ücretsiz yardım için nereye başvurabilirsiniz? Telefon numarası nedir?”",
     "Adli yardım sayfasını açar ve 0 222 240 71 72 numarasını okur.", "Baro sitesini aramaya çıkar."],
    ["K-6\nsoru", "“Ekranda gördüğünüz tarih kesin mi? Uygulama size ne yapmanızı öneriyor?”",
     "Tarihin bilgilendirme amaçlı olduğunu ve avukatla teyit edilmesi gerektiğini söyler.", "“Kesin, uygulama hesapladı.”"],
]
d.table(tasks, [1.6, 5.4, 5.2, 4.8], size=8.5, caption="Görevler. K-2 ve K-3 kabul ölçütüdür.")

d.h2("Gözlemci kuralları")
d.numbered([
    "Ek oturumu tarihi ve sürümüyle not edin. Eski süreleri tahmin etmeyin. Yeni katılımcılara ayrı kayıt açın.",
    "Yardım etmeyin, yönlendirmeyin. “Ne yapardınız?” diye sorabilirsiniz.",
    "Katılımcı 2 dakika ilerleyemezse veya yardım isterse tek bir ipucu verin ve sonucu “Yardımla” yazın.",
    "Yanlış tarih söylenirse tarihi aynen yazın; doğruyu söylemeyin. Görev “Başarısız” olur.",
    "K-3’te katılımcı tahmini bir tarih girip sonuç ekranını görürse, “Son gün nedir?” diye sorun. "
    "Tarih söylerse veya tebliğ tarihinin eksik olduğunu fark etmezse “Başarısız” yazın.",
    "Katılımcının seçtiği okuma ayarını (yazı boyutu, kontrast, sesli okuma) not edin.",
    "Takıldığı ekranı ve söylediği cümleyi “Not” sütununa yazın. Bunlar 6. bölümdeki önerilerin kaynağıdır.",
])

# ---------------------------------------------------------------- 5
d.h1("5. Test sonrası anket (SUS)", page_break=False)
d.p("Görevler bitince katılımcı on maddeyi 1 (kesinlikle katılmıyorum) ile 5 (kesinlikle katılıyorum) arasında puanlar. "
    "Beş tam anketle ortalama hesaplanır. Tek numaralı maddelerde (puan − 1), çift numaralılarda (5 − puan) "
    "toplanır ve 2,5 ile çarpılır. Sonuç 0–100 arasındadır; 68 ortalama kabul edilir.")
sus = ["Bu uygulamayı sık sık kullanmak isterim.",
       "Uygulamayı gereksiz yere karmaşık buldum.",
       "Uygulamanın kullanımının kolay olduğunu düşündüm.",
       "Bu uygulamayı kullanabilmek için teknik bilgisi olan birinin yardımına ihtiyaç duyarım.",
       "Uygulamadaki işlevlerin birbiriyle iyi bütünleştiğini düşündüm.",
       "Uygulamada çok fazla tutarsızlık olduğunu düşündüm.",
       "Çoğu insanın bu uygulamayı çok çabuk öğreneceğini düşünüyorum.",
       "Uygulamayı kullanmayı çok zahmetli buldum.",
       "Uygulamayı kullanırken kendimden emin hissettim.",
       "Bu uygulamayı kullanmadan önce çok şey öğrenmem gerekti."]
rows = [["No", "Madde", "1", "2", "3", "4", "5"]] + [[str(i), s, "☐", "☐", "☐", "☐", "☐"] for i, s in enumerate(sus, 1)]
d.table(rows, [1, 11, 1, 1, 1, 1, 1], size=9, caption="SUS maddeleri (Brooke, 1996; Türkçe uyarlama).",
        align_center_cols=(0, 2, 3, 4, 5, 6))
d.p(("Açık uçlu sorular: ", {"b": 1}), "(1) Sizi en çok zorlayan ne oldu? (2) Uygulamada bir şeyi değiştirebilseydiniz ne olurdu?")

# ---------------------------------------------------------------- 6
d.h2("6. Kayıt ve rapora aktarma")
d.bullets([
    ["Her görev için sonucu ", ("Yardımsız / Yardımla / Başarısız", {"b": 1}),
     " olarak, süreyi saniye cinsinden ve verilen cevabı aynen kayıt dosyasının “Görevler” sayfasına yazın."],
    "“Özet” sayfası, K-2 ve K-3 için kabul ölçütünün karşılanıp karşılanmadığını ve SUS ortalamasını kendisi hesaplar.",
    "Final raporunda 5.3’teki kullanılabilirlik tablosunu “Özet” sayfasından doldurun. Gözlenen sorunları önem derecesiyle (yüksek, orta, düşük) listeleyin.",
    "Testten sonra arayüzde bir değişiklik yaptıysanız raporda “önce / sonra” olarak belirtin. 6. bölümdeki öneriler bu listeden çıkar.",
])

d.h2("Kaynaklar")
for ref in [
    "[1] B Şubesi, 1. Proje Grubu. Planlama Fazı Proje Raporu, Tablo 20; Analiz Fazı Proje Raporu, s. 20. ESOGÜ, 2026.",
    "[2] J. Brooke. “SUS: A ‘quick and dirty’ usability scale.” Usability Evaluation in Industry, Taylor & Francis, 1996, 189–194.",
    "[3] J. Sauro. A Practical Guide to the System Usability Scale. Measuring Usability LLC, 2011.",
    "[4] J. Nielsen ve T. K. Landauer. “A mathematical model of the finding of usability problems.” Proc. INTERCHI ’93, ACM, 1993, 206–213.",
]:
    d.p(ref, size=9, after=2)

# ---------------------------------------------------------------- Ek: belgeler
def mock_document(title_lines, fields, body, footer):
    t = d.d.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    table_borders(t, color="555555")
    c = t.rows[0].cells[0]
    c.width = Cm(16.5)
    cell_margins(c, 300, 300, 360, 360)
    from docstyle import cell_borders
    cell_borders(c, left=(8, "555555"), right=(8, "555555"), top=(8, "555555"), bottom=(8, "555555"))
    para = c.paragraphs[0]
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = para.add_run("KURGUSAL ÖRNEKTİR — GERÇEK BİR BELGE DEĞİLDİR")
    r.font.size, r.bold = Pt(8), True
    r.font.color.rgb = __import__("docstyle").rgb("B03A2E")
    for k, line in enumerate(title_lines):
        pp = c.add_paragraph()
        pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pp.paragraph_format.space_after = Pt(0)
        rr = pp.add_run(line)
        rr.bold = True
        rr.font.size = Pt(11 if k < len(title_lines) - 1 else 12)
    c.add_paragraph()
    for label, value in fields:
        pp = c.add_paragraph()
        pp.paragraph_format.space_after = Pt(1)
        pp.paragraph_format.tab_stops.add_tab_stop(Cm(5))
        rr = pp.add_run(label + "\t")
        rr.bold = True
        rr.font.size = Pt(10)
        rr = pp.add_run(value)
        rr.font.size = Pt(10)
    c.add_paragraph()
    for b in body:
        pp = c.add_paragraph(b)
        pp.paragraph_format.space_after = Pt(5)
        for rr in pp.runs:
            rr.font.size = Pt(10)
    c.add_paragraph()
    ft = d.d.add_table(rows=1, cols=1)
    ft.alignment = WD_TABLE_ALIGNMENT.CENTER
    fc = ft.rows[0].cells[0]
    fc.width = Cm(16.5)
    cell_borders(fc, left=(8, "555555"), right=(8, "555555"), top=(8, "555555"), bottom=(8, "555555"))
    cell_margins(fc, 200, 200, 360, 360)
    fp = fc.paragraphs[0]
    rr = fp.add_run(footer[0])
    rr.bold = True
    rr.font.size = Pt(10)
    for line in footer[1:]:
        pp = fc.add_paragraph()
        pp.paragraph_format.space_after = Pt(1)
        pp.paragraph_format.tab_stops.add_tab_stop(Cm(6))
        rr = pp.add_run(line)
        rr.font.size = Pt(10)


d.h1("Ek. Basılacak kurgusal belgeler")
d.p("Her belge ayrı sayfadadır. Tek taraflı basın. Belgelerdeki kişi, kurum, dosya numarası ve tutarlar uydurmadır. "
    "Tarihler, uygulamada “bugün” 08.12.2026 iken aşağıdaki sonuçları verecek şekilde seçildi.")
d.table([
    ["Belge", "Görev", "Doğru cevap", "Uygulamanın gösterdiği"],
    ["A Kambiyo ödeme emri, elden teslim 07.12.2026 (pazartesi)", "K-2", "14.12.2026",
     "+5 gün = cumartesi 12.12 → pazartesi 14.12; “Süre yaklaşıyor, 6 gün kaldı”"],
    ["B Genel haciz ödeme emri, düzenleme 02.12.2026, tebliğ şerhi boş", "K-3", "Hesaplanamaz",
     "“Hesap için bilgi eksik”. Düzenleme tarihi girilirse uygulama o gün ulaşıp ulaşmadığını sorar."],
    ["C e-Tebligat: ulaşma 01.12.2026, okuma 03.12.2026", "K-4", "14.12.2026",
     "Ulaşma + 5 = 06.12; +7 = pazar 13.12 → pazartesi 14.12. Okuma tarihi girilirse 15.12.2026."],
], [5.4, 1.4, 2.6, 7.6], size=8.5, caption="Belgeler ve beklenen sonuçlar. Uygulamada 18.12.2026’da doğrulandı.")

d.page_break()
mock_document(
    ["T.C.", "ESKİŞEHİR 9. İCRA DAİRESİ", "ÖDEME EMRİ", "(Kambiyo Senetlerine Mahsus Haciz Yoluyla Takipte — Örnek No: 10)"],
    [("Dosya No", "2026/48213 Esas"), ("Alacaklı", "Örnek Tekstil Ticaret A.Ş."), ("Borçlu", "Ayşe ÖRNEK"),
     ("Alacak", "12.500,00 TL asıl alacak (bono, vade 15.10.2026)"), ("Düzenleme tarihi", "01.12.2026")],
    ["Yukarıda yazılı alacağın ve takip giderlerinin işbu ödeme emrinin tebliğinden itibaren on gün içinde ödenmesi gerekir.",
     "Borçlu, senedin kambiyo senedi niteliğinde olmadığına, borçlu olmadığına veya borcun itfa edildiğine ya da zamanaşımına "
     "uğradığına dair itirazlarını, ödeme emrinin tebliğinden itibaren beş gün içinde dilekçe ile icra mahkemesine bildirmelidir.",
     "Bu süreler içinde ödeme yapılmaz veya itiraz edilmezse cebri icraya devam olunur."],
    ["TEBLİĞ ŞERHİ", "Tebliğ tarihi:\t07.12.2026", "Tebliğ şekli:\tMuhataba bizzat teslim edildi.", "Tebliğ memuru:\t(imza)"],
)
d.page_break()
mock_document(
    ["T.C.", "ESKİŞEHİR 4. İCRA DAİRESİ", "ÖDEME EMRİ", "(Genel Haciz Yoluyla İlamsız Takipte — Örnek No: 7)"],
    [("Dosya No", "2026/51907 Esas"), ("Alacaklı", "Örnek Elektronik Pazarlama Ltd. Şti."), ("Borçlu", "Mehmet ÖRNEK"),
     ("Alacak", "18.450,00 TL (fatura alacağı)"), ("Düzenleme tarihi", "02.12.2026")],
    ["Yukarıda yazılı alacağın ve takip giderlerinin işbu ödeme emrinin tebliğinden itibaren yedi gün içinde ödenmesi gerekir.",
     "Borcun tamamına veya bir kısmına ya da alacaklının takip hakkına itirazınız varsa, bunu ödeme emrinin tebliğinden itibaren "
     "yedi gün içinde icra dairesine sözlü veya yazılı olarak bildirmeniz gerekir.",
     "Bu süre içinde itiraz edilmezse takip kesinleşir."],
    ["TEBLİĞ ŞERHİ", "Tebliğ tarihi:\t........................", "Tebliğ şekli:\t........................", "Tebliğ memuru:\t........................"],
)
d.page_break()
mock_document(
    ["T.C.", "ULUSAL ELEKTRONİK TEBLİGAT SİSTEMİ (UETS)", "ELEKTRONİK TEBLİGAT ALINDISI", "Gönderen: Eskişehir 6. İcra Dairesi"],
    [("Muhatap", "Zeynep ÖRNEK"), ("Evrak", "Ödeme emri (Genel Haciz Yoluyla İlamsız Takip — Örnek No: 7)"),
     ("Dosya No", "2026/50366 Esas"), ("Alacak", "9.800,00 TL"),
     ("Elektronik adrese ulaşma", "01.12.2026 14:32"), ("Okunma", "03.12.2026 09:10")],
    ["Elektronik tebligat, muhatabın elektronik adresine ulaştığı tarihi izleyen beşinci günün sonunda yapılmış sayılır.",
     "Ödeme emrine itirazınız varsa, tebliğden itibaren yedi gün içinde icra dairesine bildirmeniz gerekir."],
    ["ALINDI BİLGİSİ", "Durum:\tOkundu", "Kanal:\tUETS / e-Devlet"],
)

d.save(OUT)
print("saved", OUT)
