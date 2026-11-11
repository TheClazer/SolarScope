# Converts the .docx files in docs/ to PDF with Microsoft Word (used to check the layout).
param([string]$Dir = (Split-Path -Parent $MyInvocation.MyCommand.Path))
$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    foreach ($f in Get-ChildItem -Path $Dir -Filter "SolarScope_*.docx") {
        $doc = $word.Documents.Open($f.FullName, $false, $true)
        $doc.Fields.Update() | Out-Null
        foreach ($t in $doc.TablesOfContents) { $t.Update() }
        $pdf = [System.IO.Path]::ChangeExtension($f.FullName, ".pdf")
        $doc.SaveAs([ref]$pdf, [ref]17)
        $doc.Close([ref]0)
        "saved $pdf"
    }
} finally { $word.Quit() }
