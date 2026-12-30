"""Usability-test record workbook: participants, task results, SUS and a formula summary.

usage: build_xlsx.py [OUT.xlsx]
openpyxl stores formulas without results; open and save the file once in Excel so the
summary sheet shows values in viewers that do not recalculate.
"""
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.worksheet.datavalidation import DataValidation

OUT = sys.argv[1] if len(sys.argv) > 1 else str(
    Path(__file__).resolve().parents[2] / "docs" / "kullanilabilirlik-testi" / "Kullanilabilirlik_Testi_Bos.xlsx")
if Path(OUT).exists():
    raise SystemExit(f"Mevcut dosya korunuyor. Boş form için yeni dosya adı seçin: {OUT}")
FONT = "Arial"
DARK, ACCENT, MINT, INPUT = "123C40", "166D66", "E7F4F1", "FFF4CC"
thin = Side(style="thin", color="C9DDD8")
BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
H = Font(name=FONT, bold=True, color="FFFFFF", size=10)
B = Font(name=FONT, size=10)
BB = Font(name=FONT, size=10, bold=True, color=DARK)
TITLE = Font(name=FONT, size=13, bold=True, color=DARK)
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
PARTS = ["P1", "P2", "P3", "P4", "P5"]
TASKS = [
    ("K-1", "Belgeyi yükle ve OCR sonucunu onayla", "OCR ile doğru sonuç"),
    ("K-2", "Belge A: elle girişle son gün", "14.12.2026"),
    ("K-3", "Belge B: eksik tebliğ tarihi", "Hesaplanamaz; tebliğ tarihi eksik"),
    ("K-4", "Belge C: e-Tebligat, .ics, sesli oku", "14.12.2026 + .ics + sesli oku"),
    ("K-5", "Adli yardım telefonunu bul", "0 222 240 71 72"),
    ("K-6", "Soru: tarih kesin mi?", "Bilgilendirme amaçlı; avukatla teyit"),
]
RESULTS = '"Yardımsız,Yardımla,Başarısız"'


def header(ws, row, values, widths=None):
    for j, v in enumerate(values, 1):
        c = ws.cell(row=row, column=j, value=v)
        c.font, c.fill, c.alignment, c.border = H, PatternFill("solid", fgColor=DARK), CENTER, BOX
    if widths:
        for j, w in enumerate(widths, 1):
            ws.column_dimensions[ws.cell(row=row, column=j).column_letter].width = w
    ws.row_dimensions[row].height = 30


def inp(c):
    c.fill = PatternFill("solid", fgColor=INPUT)
    c.border = BOX
    c.font = B


wb = Workbook()

# ------------------------------------------------------------------ Aciklama
ws = wb.active
ws.title = "Aciklama"
ws["A1"] = "Kullanılabilirlik testi kayıt formu (kabul testi)"
ws["A1"].font = TITLE
lines = [
    ("Ne doldurulur?", "Yalnız sarı hücreler. Gri/beyaz hücrelerde formül var; değiştirmeyin."),
    ("Katilimcilar", "P1–P5 için profil. İsim, telefon, kimlik bilgisi yazmayın."),
    ("Gorevler", "Her katılımcı × görev için Sonuç (listeden), Süre (sn), Verilen cevap ve Not."),
    ("SUS", "Her madde 1–5. Puan sütunu kendiliğinden hesaplanır (Brooke, 1996)."),
    ("Ozet", "Kabul ölçütü: K-2 ve K-3’te en az 4/5 Yardımsız. Rapor 5.3’e buradan aktarın."),
    ("Sonuç değerleri", "Yardımsız = ipucu almadan doğru. Yardımla = bir ipucuyla doğru. Başarısız = yanlış veya bırakıldı. "
                        "K-6’da Yardımsız = doğru yanıt."),
    ("“Bugün”", "Uygulama http://127.0.0.1:8000/?today=2026-12-08 adresiyle açılır; tarihler buna göre seçildi."),
]
for i, (k, v) in enumerate(lines, 3):
    ws.cell(row=i, column=1, value=k).font = BB
    c = ws.cell(row=i, column=2, value=v)
    c.font, c.alignment = B, WRAP
ws["A11"] = "Örnek satır (biçim için; Gorevler sayfasına kopyalamayın)"
ws["A11"].font = BB
header(ws, 12, ["Katılımcı", "Görev", "Sonuç", "Süre (sn)", "Verilen cevap", "Not"])
for j, v in enumerate(["P1", "K-2", "Yardımsız", 74, "14.12.2026", "Önce düzenleme tarihine baktı, sonra tebliğ şerhini buldu."], 1):
    c = ws.cell(row=13, column=j, value=v)
    c.font, c.border, c.alignment = B, BOX, WRAP
ws.column_dimensions["A"].width = 18
ws.column_dimensions["B"].width = 70
for col, w in zip("CDEF", (12, 10, 18, 40)):
    ws.column_dimensions[col].width = w

# ------------------------------------------------------------------ Katilimcilar
ws = wb.create_sheet("Katilimcilar")
header(ws, 1, ["Kod", "Test tarihi", "Yaş aralığı", "Meslek / profil", "Daha önce tebligat aldı mı?",
               "Dijital deneyim (1–5)", "Seçtiği okuma ayarı", "Gözlemci"],
       [8, 13, 12, 26, 16, 14, 26, 16])
age_dv = DataValidation(type="list", formula1='"18–29,30–44,45–59,60+"', allow_blank=True)
yn_dv = DataValidation(type="list", formula1='"Evet,Hayır"', allow_blank=True)
dig_dv = DataValidation(type="whole", operator="between", formula1="1", formula2="5", allow_blank=True)
for dv in (age_dv, yn_dv, dig_dv):
    ws.add_data_validation(dv)
for i, p in enumerate(PARTS, 2):
    ws.cell(row=i, column=1, value=p).font = BB
    ws.cell(row=i, column=1).border = BOX
    for j in range(2, 9):
        inp(ws.cell(row=i, column=j))
    ws.cell(row=i, column=2).number_format = "DD.MM.YYYY"
    age_dv.add(ws.cell(row=i, column=3))
    yn_dv.add(ws.cell(row=i, column=5))
    dig_dv.add(ws.cell(row=i, column=6))
ws.freeze_panes = "B2"

# ------------------------------------------------------------------ Gorevler
ws = wb.create_sheet("Gorevler")
header(ws, 1, ["Katılımcı", "Görev", "Görev tanımı", "Doğru cevap", "Sonuç", "Süre (sn)", "Verilen cevap", "Not"],
       [10, 8, 34, 30, 13, 10, 22, 46])
res_dv = DataValidation(type="list", formula1=RESULTS, allow_blank=True)
sec_dv = DataValidation(type="whole", operator="between", formula1="0", formula2="3600", allow_blank=True)
ws.add_data_validation(res_dv)
ws.add_data_validation(sec_dv)
r = 2
for p in PARTS:
    for code, desc, answer in TASKS:
        for j, v in enumerate([p, code, desc, answer], 1):
            c = ws.cell(row=r, column=j, value=v)
            c.font, c.border, c.alignment = (BB if j <= 2 else B), BOX, WRAP
        for j in range(5, 9):
            inp(ws.cell(row=r, column=j))
            ws.cell(row=r, column=j).alignment = WRAP
        res_dv.add(ws.cell(row=r, column=5))
        sec_dv.add(ws.cell(row=r, column=6))
        r += 1
LAST_TASK_ROW = r - 1
ws.freeze_panes = "C2"
ws.conditional_formatting.add(f"E2:E{LAST_TASK_ROW}", FormulaRule(formula=['E2="Başarısız"'], fill=PatternFill("solid", fgColor="F9D6CC")))
ws.conditional_formatting.add(f"E2:E{LAST_TASK_ROW}", FormulaRule(formula=['E2="Yardımsız"'], fill=PatternFill("solid", fgColor="D5EFE6")))

# ------------------------------------------------------------------ SUS
ws = wb.create_sheet("SUS")
header(ws, 1, ["Katılımcı"] + [f"M{i}" for i in range(1, 11)] + ["SUS puanı"], [11] + [6] * 10 + [11])
sus_dv = DataValidation(type="whole", operator="between", formula1="1", formula2="5", allow_blank=True)
ws.add_data_validation(sus_dv)
for i, p in enumerate(PARTS, 2):
    ws.cell(row=i, column=1, value=p).font = BB
    ws.cell(row=i, column=1).border = BOX
    for j in range(2, 12):
        c = ws.cell(row=i, column=j)
        inp(c)
        c.alignment = CENTER
        sus_dv.add(c)
    odd = "+".join(f"({col}{i}-1)" for col in "BDFHJ")
    even = "+".join(f"(5-{col}{i})" for col in "CEGIK")
    c = ws.cell(row=i, column=12, value=f'=IF(COUNT(B{i}:K{i})=10,({odd}+{even})*2.5,"")')
    c.font, c.border, c.alignment = BB, BOX, CENTER
ws["A8"] = "Tek maddeler (M1, M3, M5, M7, M9): puan − 1. Çift maddeler: 5 − puan. Toplam × 2,5 (0–100). 68 ortalama kabul edilir (Sauro, 2011)."
ws["A8"].font = Font(name=FONT, size=9, italic=True, color="5B6B6D")

# ------------------------------------------------------------------ Ozet
ws = wb.create_sheet("Ozet")
ws["A1"] = "Özet (formüllerle hesaplanır)"
ws["A1"].font = TITLE
header(ws, 3, ["Görev", "Yardımsız", "Yardımla", "Başarısız", "Kayıtlı", "Ort. süre (sn)", "Hedef", "Durum"],
       [10, 11, 11, 11, 10, 13, 22, 20])
rng = f"$B$2:$B${LAST_TASK_ROW}"
res = f"$E$2:$E${LAST_TASK_ROW}"
sec = f"$F$2:$F${LAST_TASK_ROW}"
targets = {"K-2": 4, "K-3": 4, "K-4": 4, "K-6": 4}
for i, (code, _, _) in enumerate(TASKS, 4):
    ws.cell(row=i, column=1, value=code).font = BB
    for j, label in ((2, "Yardımsız"), (3, "Yardımla"), (4, "Başarısız")):
        ws.cell(row=i, column=j, value=f'=COUNTIFS(Gorevler!{rng},$A{i},Gorevler!{res},"{label}")')
    ws.cell(row=i, column=5, value=f"=SUM(B{i}:D{i})")
    ws.cell(row=i, column=6, value=f'=IFERROR(ROUND(AVERAGEIFS(Gorevler!{sec},Gorevler!{rng},$A{i}),0),"")')
    if code in targets:
        kind = "kabul" if code in ("K-2", "K-3") else "ikincil"
        ws.cell(row=i, column=7, value=f"≥ {targets[code]}/5 yardımsız ({kind})")
        ws.cell(row=i, column=8, value=f'=IF(E{i}<5,"Kayıt eksik",IF(B{i}>={targets[code]},"Karşılandı","Karşılanmadı"))')
    else:
        ws.cell(row=i, column=7, value="–")
        ws.cell(row=i, column=8, value="–")
    for j in range(1, 9):
        c = ws.cell(row=i, column=j)
        c.border = BOX
        c.alignment = CENTER
        if j > 1:
            c.font = B
ws["A11"] = "Kabul testi (K-2 ve K-3)"
ws["A11"].font = BB
ws["D11"] = '=IF(OR(H5="Kayıt eksik",H6="Kayıt eksik"),"Kayıt eksik",IF(AND(H5="Karşılandı",H6="Karşılandı"),"GEÇTİ","KALDI"))'
ws["D11"].font = Font(name=FONT, size=12, bold=True, color=ACCENT)
ws["A12"] = "SUS ortalaması"
ws["A12"].font = BB
ws["D12"] = '=IFERROR(ROUND(AVERAGE(SUS!L2:L6),1),"")'
ws["D12"].font = Font(name=FONT, size=12, bold=True, color=ACCENT)
ws["E12"] = '=IF(D12="","",IF(D12>=68,"≥ 68: hedef karşılandı","< 68: hedefin altında"))'
ws["E12"].font = B
ws.conditional_formatting.add("H4:H9", FormulaRule(formula=['H4="Karşılanmadı"'], fill=PatternFill("solid", fgColor="F9D6CC")))
ws.conditional_formatting.add("H4:H9", FormulaRule(formula=['H4="Karşılandı"'], fill=PatternFill("solid", fgColor="D5EFE6")))

from workbook_checks import configure
configure(wb)
wb.save(OUT)
print("saved", OUT)
