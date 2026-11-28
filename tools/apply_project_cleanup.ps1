param([string]$PlanPath = (Join-Path $PSScriptRoot '../reports/PROJECT_CLEANUP_PLAN.json'))
$ErrorActionPreference = 'Stop'
$workspaceRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..')).TrimEnd('\')
$workspacePrefix = $workspaceRoot + '\'
$plan = Get-Content -LiteralPath $PlanPath -Raw -Encoding UTF8 | ConvertFrom-Json
if (-not [string]::Equals($plan.root, $workspaceRoot, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Cleanup plan belongs to a different workspace.'
}
$protectedPaths = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
foreach ($property in $plan.protected.PSObject.Properties) {
    [void]$protectedPaths.Add($property.Name.Replace('/', '\'))
}
$checked = [Collections.Generic.List[object]]::new()
$parents = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
foreach ($entry in $plan.targets) {
    $relativePath = $entry.path.Replace('/', '\')
    $absolutePath = [IO.Path]::GetFullPath((Join-Path $workspaceRoot $relativePath))
    if (-not $absolutePath.StartsWith($workspacePrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Target escapes workspace: $relativePath"
    }
    if ($protectedPaths.Contains($relativePath)) { throw "Protected target: $relativePath" }
    $item = Get-Item -LiteralPath $absolutePath -Force
    if ($item.PSIsContainer) { throw "Expected a file: $relativePath" }
    $ancestor = $item
    while ($null -ne $ancestor -and $ancestor.FullName.StartsWith($workspacePrefix, [StringComparison]::OrdinalIgnoreCase)) {
        if (($ancestor.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
            throw "Reparse point in target path: $relativePath"
        }
        if ($ancestor.PSIsContainer) { $ancestor = $ancestor.Parent } else { $ancestor = $ancestor.Directory }
    }
    $mtimeNs = ([decimal]$item.LastWriteTimeUtc.ToFileTimeUtc() - [decimal]116444736000000000) * 100
    if ($item.Length -ne $entry.bytes -or $mtimeNs -ne [decimal]$entry.mtime_ns) {
        throw "File changed since inventory: $relativePath"
    }
    $checked.Add([pscustomobject]@{ Absolute = $absolutePath; Relative = $entry.path; Bytes = $item.Length })
    $parentPath = $item.Directory.FullName
    while ($parentPath.StartsWith($workspacePrefix, [StringComparison]::OrdinalIgnoreCase)) {
        [void]$parents.Add($parentPath)
        $parentPath = [IO.Path]::GetDirectoryName($parentPath)
    }
}
$deletedBytes = [long]0
$deletedFiles = 0
$started = [DateTime]::UtcNow.ToString('o')
foreach ($entry in $checked) {
    Remove-Item -LiteralPath $entry.Absolute -Force -ErrorAction Stop
    $deletedFiles++
    $deletedBytes += $entry.Bytes
}
$removedDirs = 0
foreach ($directoryPath in ($parents | Sort-Object Length -Descending)) {
    if (-not $directoryPath.StartsWith($workspacePrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Empty-directory target escapes workspace.'
    }
    if (Test-Path -LiteralPath $directoryPath -PathType Container) {
        $directoryItem = Get-Item -LiteralPath $directoryPath -Force
        if (($directoryItem.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Refusing reparse directory.' }
        if ($null -eq (Get-ChildItem -LiteralPath $directoryPath -Force | Select-Object -First 1)) {
            Remove-Item -LiteralPath $directoryPath -Force -ErrorAction Stop
            $removedDirs++
        }
    }
}
$result = [ordered]@{
    status = 'DELETION_COMPLETE_PENDING_VERIFICATION'
    started_utc = $started
    finished_utc = [DateTime]::UtcNow.ToString('o')
    deleted_files = $deletedFiles
    deleted_bytes = $deletedBytes
    deleted_empty_directories = $removedDirs
    plan = 'reports/PROJECT_CLEANUP_PLAN.json'
    scope = 'Only preflight-checked unprotected generated files; native PowerShell deletion within workspace.'
}
$result | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $workspaceRoot 'reports/PROJECT_CLEANUP_RESULT.json') -Encoding UTF8
$result | ConvertTo-Json -Depth 5
