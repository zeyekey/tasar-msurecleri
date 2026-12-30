"""Keep the blank form and the existing observation workbook consistent."""
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter


def configure(wb):
    for sheet in wb:
        for validation in sheet.data_validations.dataValidation:
            validation.showErrorMessage = True
            validation.errorTitle = "Geçersiz değer"
            validation.error = "Listedeki seçeneklerden birini veya izin verilen aralıkta bir sayı girin."
    for name in ("Katilimcilar", "Gorevler", "Ozet", "SUS"):
        sheet = wb[name]
        sheet.sheet_view.showGridLines = False
        sheet.sheet_properties.pageSetUpPr.fitToPage = True
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth = 1
        sheet.page_setup.fitToHeight = 0
        sheet.print_title_rows = "1:1"
    tasks = wb["Gorevler"]
    for r in range(2, 32):
        tasks.row_dimensions[r].height = 39
        if tasks.cell(r, 2).value == "K-5":
            tasks.cell(r, 4).value = "0 222 240 71 72"
    tasks.column_dimensions["E"].width = 16
    tasks.column_dimensions["H"].width = 49
    sheet = wb["SUS"]
    for r in range(2, 7):
        cells = [f"{get_column_letter(j)}{r}" for j in range(2, 12)]
        terms = [f"({c}-1)" if i % 2 == 0 else f"(5-{c})" for i, c in enumerate(cells)]
        # Validate pasted responses too. Excel data-validation prompts alone can be bypassed by pasting.
        valid = ",".join(f"{c}=INT({c})" for c in cells)
        sheet[f"L{r}"] = (f'=IFERROR(IF(AND(COUNT(B{r}:K{r})=10,MIN(B{r}:K{r})>=1,'
                         f'MAX(B{r}:K{r})<=5,{valid}),({"+".join(terms)})*2.5,""),"")')
    sheet["A7"] = '="Geçerli tam anket sayısı  " & COUNT(L2:L6) & " / 5"'
    sheet["A8"] = "Tek maddelerde puandan 1 çıkarın. Çift maddelerde 5’ten puanı çıkarın. Toplamı 2,5 ile çarpın."
    sheet.column_dimensions["L"].width = 15
    sheet.freeze_panes = "B2"
    summary = wb["Ozet"]
    summary["D11"] = '=IF(OR(H5="Karşılanmadı",H6="Karşılanmadı"),"KALDI",IF(AND(H5="Karşılandı",H6="Karşılandı"),"GEÇTİ","Kayıt eksik"))'
    summary["D12"] = '=IF(COUNT(SUS!L2:L6)=5,ROUND(AVERAGE(SUS!L2:L6),1),"")'
    summary["E12"] = '=IF(COUNT(SUS!L2:L6)<5,COUNT(SUS!L2:L6)&"/5 tam anket",IF(D12>=68,"Hedef karşılandı","Hedef karşılanmadı"))'
    for r in (4, 5, 6, 7, 8, 9):
        summary.row_dimensions[r].height = 33
    for col, width in {"A": 14, "B": 14, "C": 14, "D": 19, "E": 14, "F": 16, "G": 24, "H": 22}.items():
        summary.column_dimensions[col].width = width
    for address in ("A11:C11", "A12:C12", "E12:H12"):
        summary.merge_cells(address)
    for row in (11, 12):
        summary.row_dimensions[row].height = 26
    for i in range(2, 7):
        wb["Katilimcilar"].row_dimensions[i].height = 48
    for r in range(3, 11):
        wb["Aciklama"].row_dimensions[r].height = 38
        wb["Aciklama"][f"B{r}"].alignment = Alignment(wrap_text=True, vertical="center")
    wb["Aciklama"]["A10"] = "Takip"
    wb["Aciklama"]["B10"] = "Sonuçları Ozet sayfasında izleyin. Ek oturumun tarihini ve sürümünü Not alanına yazın. Ölçülmeyen süreyi boş bırakın."
    wb.calculation.fullCalcOnLoad = True
