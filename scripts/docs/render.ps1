param([string]$In, [string]$OutDir, [int]$Dpi = 60, [switch]$SaveToc)
# Convert .docx (Word) or .pptx (PowerPoint) to PDF, then PDF pages to PNG.
# -SaveToc also writes the refreshed table of contents back into the .docx.
$in = (Resolve-Path $In).Path
New-Item -ItemType Directory -Force $OutDir | Out-Null
$pdf = Join-Path $OutDir (([IO.Path]::GetFileNameWithoutExtension($in)) + ".pdf")
$job = Start-Job -ScriptBlock {
    param($in, $pdf, $saveToc)
    if ($in -like "*.docx") {
        $w = New-Object -ComObject Word.Application
        $w.DisplayAlerts = 0
        $w.Visible = $false
        $doc = $w.Documents.Open($in, $false, (-not $saveToc), $false)
        if ($doc.TablesOfContents.Count -gt 0) { $doc.TablesOfContents.Item(1).Update(); "toc updated" }
        $doc.Repaginate()
        $doc.ExportAsFixedFormat($pdf, 17)
        if ($saveToc) { $doc.Save(); "saved" }
        $doc.Close($false)
        $w.Quit()
    } else {
        $pp = New-Object -ComObject PowerPoint.Application
        $pres = $pp.Presentations.Open($in, $true, $false, $false)
        $pres.SaveAs($pdf, 32)
        $pres.Close()
        $pp.Quit()
    }
    "exported"
} -ArgumentList $in, $pdf, $SaveToc.IsPresent
if (-not (Wait-Job $job -Timeout 150)) { "TIMEOUT"; Stop-Job $job; Get-Process WINWORD, POWERPNT -ErrorAction SilentlyContinue | Stop-Process -Force; exit 1 }
Receive-Job $job
python -c "import pymupdf,sys; d=pymupdf.open(sys.argv[1]); [p.get_pixmap(dpi=int(sys.argv[3])).save(f'{sys.argv[2]}/page-{i+1:02d}.png') for i,p in enumerate(d)]; print('pages', len(d))" $pdf $OutDir $Dpi
