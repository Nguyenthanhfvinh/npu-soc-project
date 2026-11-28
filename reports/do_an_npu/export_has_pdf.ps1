param([string]$DocumentPath=(Join-Path $PSScriptRoot 'NPU_IP_HAS_v1.0.docx'))
$ErrorActionPreference='Stop'
$resolvedDoc=(Resolve-Path -LiteralPath $DocumentPath).Path
$pdfPath=[System.IO.Path]::ChangeExtension($resolvedDoc,'.pdf')
$snapshotPath=Join-Path $PSScriptRoot 'HAS_SOURCE_SNAPSHOT.json'
$snapshotHash=(Get-FileHash -LiteralPath $snapshotPath -Algorithm SHA256).Hash.ToLowerInvariant()
$app=$null;$doc=$null
try {
    $app=New-Object -ComObject Word.Application
    $app.Visible=$false
    $app.DisplayAlerts=0
    $app.AutomationSecurity=3
    $doc=$app.Documents.Open($resolvedDoc,$false,$false)
    $doc.Repaginate()
    [void]$doc.Fields.Update()
    foreach($section in $doc.Sections) {
        foreach($footer in $section.Footers) { [void]$footer.Range.Fields.Update() }
    }
    $doc.Repaginate()
    $pageCount=$doc.ComputeStatistics(2)
    $doc.Save()
    # PDF bookmarks derive from Word headings; preserve internal navigation.
    $doc.ExportAsFixedFormat($pdfPath,17,$false,0,0,1,1,0,$true,$true,1,$true,$true,$false)
    $wordVersion=$app.Version
    # Word holds an exclusive lock until the document is closed.
    $doc.Close(0)
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($doc)
    $doc=$null
    if((Get-FileHash -LiteralPath $snapshotPath -Algorithm SHA256).Hash.ToLowerInvariant() -ne $snapshotHash) {
        throw 'HAS build snapshot changed during Word export'
    }
    $metadata=@{pages=$pageCount;renderer='Microsoft Word';version=$wordVersion;docx=$resolvedDoc;pdf=$pdfPath;
        source_snapshot_sha256=$snapshotHash;
        docx_sha256=(Get-FileHash -LiteralPath $resolvedDoc -Algorithm SHA256).Hash.ToLowerInvariant();
        pdf_sha256=(Get-FileHash -LiteralPath $pdfPath -Algorithm SHA256).Hash.ToLowerInvariant()}
    $metadata | ConvertTo-Json | Set-Content -Encoding UTF8 -LiteralPath (Join-Path $PSScriptRoot 'HAS_RENDER_RESULT.json')
    $metadata | ConvertTo-Json
} finally {
    if($null -ne $doc) { $doc.Close(0); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($doc) }
    if($null -ne $app) { $app.Quit(); [void][Runtime.InteropServices.Marshal]::ReleaseComObject($app) }
}
