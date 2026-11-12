# Fills tables of contents and fields in the .docx files in docs/ with Microsoft Word, saves them, and exports PDFs.
param([string]$Dir = (Split-Path -Parent $MyInvocation.MyCommand.Path))
$word = New-Object -ComObject Word.Application
$word.Visible = $false
try {
    foreach ($f in Get-ChildItem -Path $Dir -Filter "SolarScope_*.docx") {
        $doc = $word.Documents.Open($f.FullName)
        $doc.Fields.Update() | Out-Null
        foreach ($t in $doc.TablesOfContents) { $t.Update() }
        $doc.Save()
        $pdf = [System.IO.Path]::ChangeExtension($f.FullName, ".pdf")
        $doc.SaveAs([ref]$pdf, [ref]17)
        $doc.Close([ref]0)
        "saved $pdf"
    }
} finally { $word.Quit() }
