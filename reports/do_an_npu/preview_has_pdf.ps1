param([int[]]$Pages=@(1,2,11,12,22,23,31,43))
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null=[Windows.Data.Pdf.PdfDocument,Windows.Data.Pdf,ContentType=WindowsRuntime]
$null=[Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Storage.Streams,ContentType=WindowsRuntime]
$null=[Windows.Data.Pdf.PdfPageRenderOptions,Windows.Data.Pdf,ContentType=WindowsRuntime]
$asTask=([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1)
function Wait-Result($Operation,[Type]$ResultType) {
    $task=$asTask.MakeGenericMethod($ResultType).Invoke($null,@($Operation))
    $task.Wait()
    return $task.Result
}
function Wait-Action($Operation) {
    $method=([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and -not $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncAction' } | Select-Object -First 1)
    $task=$method.Invoke($null,@($Operation))
    $task.Wait()
}
$pdfPath=(Join-Path $PSScriptRoot 'NPU_IP_HAS_v1.0.pdf')
$file=Wait-Result ([Windows.Storage.StorageFile]::GetFileFromPathAsync($pdfPath)) ([Windows.Storage.StorageFile])
$pdf=Wait-Result ([Windows.Data.Pdf.PdfDocument]::LoadFromFileAsync($file)) ([Windows.Data.Pdf.PdfDocument])
$out=Join-Path $PSScriptRoot 'has_assets\preview'
[void][System.IO.Directory]::CreateDirectory($out)
foreach($n in $Pages) {
    $page=$pdf.GetPage([uint32]($n-1))
    $stream=New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
    $options=New-Object Windows.Data.Pdf.PdfPageRenderOptions
    $options.DestinationWidth=1000
    Wait-Action ($page.RenderToStreamAsync($stream,$options))
    $reader=[System.IO.WindowsRuntimeStreamExtensions]::AsStreamForRead($stream)
    $output=[System.IO.File]::Create((Join-Path $out ('page_{0:00}.png' -f $n)))
    $reader.CopyTo($output)
    $output.Dispose();$reader.Dispose();$stream.Dispose();$page.Dispose()
}
Write-Output ('Rendered PDF preview pages: '+($Pages -join ', '))
