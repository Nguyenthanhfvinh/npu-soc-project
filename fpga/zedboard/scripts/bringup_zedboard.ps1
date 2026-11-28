<#
.SYNOPSIS
  One-click ZedBoard bring-up: preflight checks, JTAG probe, program PL + run ARM firmware,
  and capture UART1 + XSDB logs into fpga/zedboard/reports/board_run/<timestamp>/.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File fpga\zedboard\scripts\bringup_zedboard.ps1
  powershell -ExecutionPolicy Bypass -File fpga\zedboard\scripts\bringup_zedboard.ps1 -PreflightOnly
  powershell -ExecutionPolicy Bypass -File fpga\zedboard\scripts\bringup_zedboard.ps1 -ComPort COM7
  powershell -ExecutionPolicy Bypass -File fpga\zedboard\scripts\bringup_zedboard.ps1 -PlClockMHz 50
    (runtime FCLK0 override, no bitstream rebuild; FCLK0 = 1000 MHz / div0 / div1, max 100 MHz)

.NOTES
  Does not modify program_zedboard.tcl or any hashed artifact (verification.json stays valid).
  Close Vivado Hardware Manager and any PuTTY session on the UART port before running.
#>
param(
    [string]$ComPort = "",
    [string]$VitisRoot = "C:\Xilinx\2025.1\Vitis",
    [switch]$PreflightOnly,
    [switch]$Selftest,          # run sw/build/zedboard_npu_selftest.elf (error paths, recovery, limits)
    [switch]$NoUart,
    [double]$PlClockMHz = 100.0,
    [int]$TimeoutSec = 240
)

$ErrorActionPreference = "Stop"
$ZedDir  = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$RepoDir = (Resolve-Path (Join-Path $ZedDir "..\..")).Path
$Xsdb    = Join-Path $VitisRoot "bin\xsdb.bat"
$ProgTcl = Join-Path $ZedDir $(if ($Selftest) { "sw\program_selftest.tcl" } else { "sw\program_zedboard.tcl" })
$Probe   = Join-Path $PSScriptRoot "jtag_probe.tcl"
$VerJson = Join-Path $ZedDir "reports\verification.json"

$script:Fails = 0
function Write-Ok($m)   { Write-Host "  [ OK ] $m" -ForegroundColor Green }
function Write-Warn2($m){ Write-Host "  [WARN] $m" -ForegroundColor Yellow }
function Write-Bad($m)  { Write-Host "  [FAIL] $m" -ForegroundColor Red; $script:Fails++ }

Write-Host "========================================================================"
Write-Host " ZedBoard NPU SoC bring-up (xc7z020clg484-1, PL 100 MHz)"
Write-Host "========================================================================"

# ---------------------------------------------------------------- 0. PL clock selection
$IoPllMHz = 1000.0
$Div0 = 5; $Div1 = 2
if ($PlClockMHz -gt 100.0001 -or $PlClockMHz -le 0) {
    Write-Host "PlClockMHz must be in (0, 100]; timing is only closed at 100 MHz." -ForegroundColor Red
    exit 12
}
if ([math]::Abs($PlClockMHz - 100.0) -gt 0.0001) {
    $best = [double]::MaxValue
    for ($a = 1; $a -le 63; $a++) {
        for ($b = 1; $b -le 63; $b++) {
            $f = $IoPllMHz / $a / $b
            if ($f -gt 100.0001) { continue }
            $err = [math]::Abs($f - $PlClockMHz)
            # equal error -> prefer div0 closest to the Vivado default (5)
            if (($err -lt $best - 1e-9) -or (([math]::Abs($err - $best) -le 1e-9) -and ([math]::Abs($a - 5) -lt [math]::Abs($Div0 - 5)))) {
                $best = $err; $Div0 = $a; $Div1 = $b
            }
        }
    }
}
$ActualMHz = $IoPllMHz / $Div0 / $Div1
$ClockOverride = ($Div0 * $Div1) -ne 10
Write-Host ("PL clock FCLK0: {0:N3} MHz (IO PLL {1} MHz / {2} / {3}){4}" -f $ActualMHz, $IoPllMHz, $Div0, $Div1, $(if ($ClockOverride) { "  [runtime override]" } else { "" }))

# ---------------------------------------------------------------- 1. Tools
Write-Host "[1/5] Tools"
if (Test-Path $Xsdb) { Write-Ok "xsdb: $Xsdb" } else { Write-Bad "xsdb not found: $Xsdb (use -VitisRoot)" }
$SysTar = Join-Path $env:SystemRoot "System32\tar.exe"
if (Test-Path $SysTar) { Write-Ok "tar (bsdtar, reads .xsa zip): $SysTar" } else { Write-Bad "Windows tar.exe missing: $SysTar" }

# ---------------------------------------------------------------- 2. Artifacts + hashes
Write-Host "[2/5] Artifacts (SHA-256 vs reports/verification.json)"
$expected = @{}
if (Test-Path $VerJson) {
    $vj = Get-Content $VerJson -Raw | ConvertFrom-Json
    foreach ($p in $vj.inputs_sha256.PSObject.Properties) { $expected[$p.Name] = $p.Value }
} else { Write-Warn2 "verification.json not found, hash check skipped" }
$artifacts = @(
    "fpga/zedboard/reports/soc_100mhz/zedboard_soc_wrapper.bit",
    "fpga/zedboard/reports/soc_100mhz/zedboard_soc_wrapper.xsa",
    "fpga/zedboard/sw/build/zedboard_npu_mnist.elf",
    "fpga/zedboard/sw/build/zedboard_symbols.tcl",
    "fpga/zedboard/sw/program_zedboard.tcl"
)
if ($Selftest) {
    $artifacts = @(
        "fpga/zedboard/reports/soc_100mhz/zedboard_soc_wrapper.bit",
        "fpga/zedboard/reports/soc_100mhz/zedboard_soc_wrapper.xsa",
        "fpga/zedboard/sw/build/zedboard_npu_selftest.elf",
        "fpga/zedboard/sw/build/zedboard_selftest_symbols.tcl",
        "fpga/zedboard/sw/program_selftest.tcl"
    )
}
$hashes = @{}
foreach ($rel in $artifacts) {
    $full = Join-Path $RepoDir $rel
    if (-not (Test-Path $full)) { Write-Bad "missing $rel"; continue }
    $h = (Get-FileHash -Algorithm SHA256 $full).Hash.ToLower()
    $hashes[$rel] = $h
    if ($expected.ContainsKey($rel)) {
        if ($expected[$rel] -eq $h) { Write-Ok "$rel" }
        else { Write-Warn2 "$rel hash differs from verification.json (rebuilt after regression?)" }
    } else { Write-Ok "$rel (no reference hash)" }
}

# ---------------------------------------------------------------- 3. USB devices
Write-Host "[3/5] USB devices"
$pnp = @(Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue)
$jtagDev = @($pnp | Where-Object { $_.PNPDeviceID -match 'VID_0403' -or $_.Name -match 'Digilent' })
if ($jtagDev.Count -gt 0) { Write-Ok ("JTAG cable (J17 PROG, FTDI/Digilent): " + $jtagDev[0].Name) }
else { Write-Bad "No Digilent/FTDI JTAG device - plug Micro-USB into J17 (PROG) and power SW8 ON" }

if (-not $NoUart) {
    if ($ComPort -eq "") {
        $uartDev = @($pnp | Where-Object { $_.PNPDeviceID -match 'VID_04B4' -and $_.Name -match '\(COM\d+\)' })
        if ($uartDev.Count -gt 0) {
            $ComPort = [regex]::Match($uartDev[0].Name, 'COM\d+').Value
            Write-Ok ("UART (J14, Cypress CY7C64225): " + $uartDev[0].Name)
        } else {
            $cyNoDrv = @($pnp | Where-Object { $_.PNPDeviceID -match 'VID_04B4' })
            if ($cyNoDrv.Count -gt 0) {
                Write-Bad "Cypress USB-UART present but no COM port - install Cypress USB-Serial driver (Device Manager > Update driver)"
            } else {
                Write-Bad "No ZedBoard UART - plug Micro-USB into J14 (UART). Or pass -ComPort COMx / -NoUart"
            }
        }
    } else { Write-Ok "UART port forced: $ComPort" }
}

# ---------------------------------------------------------------- 4. JTAG probe
Write-Host "[4/5] JTAG probe (xsdb connect + targets)"
$env:PATH = (Join-Path $env:SystemRoot "System32") + ";" + $env:PATH   # make 'exec tar' resolve to bsdtar
$probeOk = $false
if ((Test-Path $Xsdb) -and $jtagDev.Count -gt 0) {
    $probeOut = & cmd /c "`"$Xsdb`" `"$Probe`" 2>&1"
    $probeOut | ForEach-Object { Write-Host "      $_" }
    if (($probeOut -join "`n") -match 'PROBE_OK') { $probeOk = $true; Write-Ok "Zynq-7020 + Cortex-A9 visible on JTAG" }
    else { Write-Bad "JTAG probe failed (check power, jumpers JP7..JP11 = GND, close Vivado HW Manager)" }
} else { Write-Warn2 "JTAG probe skipped (no xsdb or no cable)" }

if ($script:Fails -gt 0) {
    Write-Host ""
    Write-Host "Preflight: $($script:Fails) problem(s). Fix them and re-run." -ForegroundColor Red
    exit 10
}
Write-Host "Preflight: ALL OK" -ForegroundColor Green
if ($PreflightOnly) { exit 0 }

# ---------------------------------------------------------------- 5. Program + run
$stamp  = Get-Date -Format "yyyyMMdd_HHmmss"
$outDir = Join-Path $ZedDir ("reports\board_run\" + $(if ($Selftest) { "selftest_" } else { "" }) + $stamp)
New-Item -ItemType Directory -Force $outDir | Out-Null
$xsdbLog = Join-Path $outDir "xsdb.log"
$xsdbErr = Join-Path $outDir "xsdb_stderr.log"
$uartLog = Join-Path $outDir "uart.log"
Write-Host "[5/5] Programming + running firmware. Logs: $outDir"

# Clock override: run a derived copy of program_zedboard.tcl (original stays byte-identical / hashed)
$RunTcl = $ProgTcl
if ($ClockOverride) {
    $swDirTcl  = (Join-Path $ZedDir "sw").Replace('\', '/')
    $fclkTcl   = (Join-Path $PSScriptRoot "set_fclk0.tcl").Replace('\', '/')
    $iters     = [int][math]::Ceiling(60.0 * 100.0 / $ActualMHz)
    $src = Get-Content $ProgTcl -Raw
    $src = $src.Replace('set sw_dir  [file normalize [file dirname [info script]]]', "set sw_dir  {$swDirTcl}")
    $src = [regex]::Replace($src, '(?m)^ps7_post_config\s*$', "ps7_post_config`r`nsource {$fclkTcl}`r`nzb_set_fclk0 $Div0 $Div1")
    $src = $src.Replace('set timeout_iters 60', "set timeout_iters $iters")
    if ($Selftest) { $src = $src.Replace('set timeout_iters 240', "set timeout_iters $([int][math]::Ceiling(240.0 * 100.0 / $ActualMHz))") }
    if ($src -notmatch 'zb_set_fclk0 ') { Write-Host "Could not inject FCLK0 hook into program_zedboard.tcl" -ForegroundColor Red; exit 13 }
    $RunTcl = Join-Path $outDir "program_zedboard_fclk.tcl"
    [System.IO.File]::WriteAllText($RunTcl, $src)
    Write-Host "  Derived script with FCLK0 hook: $RunTcl (completion timeout $($iters / 2) s)"
}

$sp = $null
if (-not $NoUart) {
    $sp = New-Object System.IO.Ports.SerialPort $ComPort, 115200, ([System.IO.Ports.Parity]::None), 8, ([System.IO.Ports.StopBits]::One)
    $sp.Handshake = [System.IO.Ports.Handshake]::None
    $sp.ReadTimeout = 50
    try { $sp.Open() } catch { Write-Host "Cannot open $ComPort ($($_.Exception.Message)). Close PuTTY/TeraTerm." -ForegroundColor Red; exit 11 }
    $sp.DiscardInBuffer()
    [System.IO.File]::WriteAllText($uartLog, "")
}

$proc = Start-Process -FilePath "cmd.exe" -ArgumentList "/c `"`"$Xsdb`" `"$RunTcl`"`"" `
        -RedirectStandardOutput $xsdbLog -RedirectStandardError $xsdbErr -NoNewWindow -PassThru
$null = $proc.Handle   # keep handle so ExitCode is available after exit

$pos = 0
function Read-NewXsdb {
    if (-not (Test-Path $xsdbLog)) { return }
    $fs = [System.IO.File]::Open($xsdbLog, 'Open', 'Read', 'ReadWrite')
    try {
        if ($fs.Length -gt $script:pos) {
            $fs.Seek($script:pos, 'Begin') | Out-Null
            $buf = New-Object byte[] ($fs.Length - $script:pos)
            $n = $fs.Read($buf, 0, $buf.Length)
            $script:pos += $n
            Write-Host -NoNewline -ForegroundColor Cyan ([System.Text.Encoding]::UTF8.GetString($buf, 0, $n))
        }
    } finally { $fs.Close() }
}
function Read-Uart {
    if ($null -eq $sp) { return }
    if ($sp.BytesToRead -gt 0) {
        $s = $sp.ReadExisting()
        [System.IO.File]::AppendAllText($uartLog, $s)
        Write-Host -NoNewline $s
    }
}

$sw = [System.Diagnostics.Stopwatch]::StartNew()
while (-not $proc.HasExited) {
    Read-Uart; Read-NewXsdb
    Start-Sleep -Milliseconds 100
    if ($sw.Elapsed.TotalSeconds -gt $TimeoutSec) {
        Write-Host "`nGlobal timeout ($TimeoutSec s) - killing xsdb" -ForegroundColor Red
        try { $proc.Kill() } catch {}
        break
    }
}
$tail = [System.Diagnostics.Stopwatch]::StartNew()
while ($tail.Elapsed.TotalSeconds -lt 2) { Read-Uart; Start-Sleep -Milliseconds 100 }
Read-NewXsdb
if ($null -ne $sp) { $sp.Close() }

$exitCode = $proc.ExitCode
$xsdbText = ""
if (Test-Path $xsdbLog) { $xsdbText = Get-Content $xsdbLog -Raw }
$result = "FAIL"
if ($xsdbText -match 'ZEDBOARD HARDWARE RESULT : PASS' -or $xsdbText -match 'SELFTEST HARDWARE RESULT : PASS') { $result = "PASS" }
elseif ($xsdbText -match 'CPU EXCEPTION') { $result = "CPU_EXCEPTION" }
elseif ($xsdbText -match 'MAILBOX NOT INITIALIZED') { $result = "MAILBOX_NOT_INITIALIZED" }

$summary = [ordered]@{
    result           = $result
    xsdb_exit_code   = $exitCode
    started_local    = $stamp
    duration_s       = [math]::Round($sw.Elapsed.TotalSeconds, 1)
    uart_port        = $ComPort
    pl_clock_mhz     = [math]::Round($ActualMHz, 3)
    fclk0_divisors   = @($Div0, $Div1)
    clock_override   = $ClockOverride
    firmware         = $(if ($Selftest) { "selftest" } else { "regression" })
    host             = $env:COMPUTERNAME
    artifacts_sha256 = $hashes
}
$summary | ConvertTo-Json -Depth 4 | Out-File -Encoding utf8 (Join-Path $outDir "summary.json")

Write-Host ""
Write-Host "========================================================================"
if ($result -eq "PASS") { Write-Host " BOARD RESULT: PASS" -ForegroundColor Green }
else { Write-Host " BOARD RESULT: $result (xsdb exit $exitCode)" -ForegroundColor Red }
Write-Host " Logs: $outDir"
if ($ClockOverride) {
    Write-Host (" NOTE: PL ran at {0:N3} MHz, but the bitstream's PERF_CLK_HZ register is a constant 100 MHz." -f $ActualMHz) -ForegroundColor Yellow
    Write-Host (" 'PL Cycles' / 'Overlap Cyc' are exact; multiply the 'NPU HW (us)' column by {0:N3}." -f (100.0 / $ActualMHz)) -ForegroundColor Yellow
    Write-Host " MNIST CPU/NPU times use the ARM global timer and are already correct." -ForegroundColor Yellow
}
Write-Host "========================================================================"
if ($result -eq "PASS") { exit 0 } else { exit 1 }
