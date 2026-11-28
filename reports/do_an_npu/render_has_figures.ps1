param([Parameter(Mandatory=$true)][string]$AssetDir)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$specs = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $AssetDir 'diagrams.json') | ConvertFrom-Json
function New-Brush([string]$hex) { New-Object System.Drawing.SolidBrush([System.Drawing.ColorTranslator]::FromHtml($hex)) }
foreach ($prop in $specs.PSObject.Properties) {
    $d=$prop.Value
    $bitmap=New-Object System.Drawing.Bitmap([int]$d.width,[int]$d.height)
    $g=[System.Drawing.Graphics]::FromImage($bitmap)
    $g.SmoothingMode=[System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint=[System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $g.Clear([System.Drawing.Color]::White)
    $titleFont=New-Object System.Drawing.Font('Arial',28,[System.Drawing.FontStyle]::Bold,[System.Drawing.GraphicsUnit]::Pixel)
    $boxFont=New-Object System.Drawing.Font('Arial',25,[System.Drawing.FontStyle]::Bold,[System.Drawing.GraphicsUnit]::Pixel)
    $subFont=New-Object System.Drawing.Font('Arial',21,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
    $labelFont=New-Object System.Drawing.Font('Arial',19,[System.Drawing.FontStyle]::Regular,[System.Drawing.GraphicsUnit]::Pixel)
    $ink=New-Brush '#1C4167'; $grey=New-Brush '#536779'
    $g.DrawString([string]$d.title,$titleFont,$ink,50,22)
    $format=New-Object System.Drawing.StringFormat
    $format.Alignment=[System.Drawing.StringAlignment]::Center
    $format.LineAlignment=[System.Drawing.StringAlignment]::Center
    foreach ($b in $d.boxes) {
        $fill='#EAF1F8'; $stroke='#1C4167'
        if($b.color -eq 'orange') { $fill='#FFF0E4'; $stroke='#B74F08' }
        if($b.color -eq 'grey') { $fill='#F1F3F6'; $stroke='#5B6572' }
        $brush=New-Brush $fill; $textBrush=New-Brush $stroke
        $pen=New-Object System.Drawing.Pen([System.Drawing.ColorTranslator]::FromHtml($stroke),3)
        $g.FillRectangle($brush,[single]$b.x,[single]$b.y,[single]$b.w,[single]$b.h)
        $g.DrawRectangle($pen,[single]$b.x,[single]$b.y,[single]$b.w,[single]$b.h)
        $textRect=New-Object System.Drawing.RectangleF([single]($b.x+9),[single]($b.y+12),[single]($b.w-18),[single]($b.h-20))
        if ($b.sub) { $textRect.Height=[single]($b.h*0.55) }
        $g.DrawString([string]$b.title,$boxFont,$textBrush,$textRect,$format)
        if($b.sub) {
            $subRect=New-Object System.Drawing.RectangleF([single]($b.x+10),[single]($b.y+$b.h*0.52),[single]($b.w-20),[single]($b.h*0.38))
            $g.DrawString([string]$b.sub,$subFont,$grey,$subRect,$format)
        }
        $pen.Dispose();$brush.Dispose();$textBrush.Dispose()
    }
    foreach($a in $d.arrows) {
        $pen=New-Object System.Drawing.Pen([System.Drawing.ColorTranslator]::FromHtml('#536779'),3)
        $cap=New-Object System.Drawing.Drawing2D.AdjustableArrowCap(5,6)
        $pen.CustomEndCap=$cap
        if($a.dash) { $pen.DashStyle=[System.Drawing.Drawing2D.DashStyle]::Dash }
        $g.DrawLine($pen,[single]$a.x1,[single]$a.y1,[single]$a.x2,[single]$a.y2)
        if($a.label) {
            $measured=$g.MeasureString([string]$a.label,$labelFont)
            $labelWidth=[single]($measured.Width+10)
            $rect=New-Object System.Drawing.RectangleF([single](($a.x1+$a.x2)/2-$labelWidth/2),[single](($a.y1+$a.y2)/2-36),$labelWidth,25)
            $g.FillRectangle([System.Drawing.Brushes]::White,$rect)
            $g.DrawString([string]$a.label,$labelFont,$grey,$rect,$format)
        }
        $pen.Dispose();$cap.Dispose()
    }
    $g.DrawString([string]$d.note,$subFont,$grey,50,([single]$d.height-40))
    $bitmap.Save((Join-Path $AssetDir ($prop.Name+'.png')),[System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose();$bitmap.Dispose();$titleFont.Dispose();$boxFont.Dispose();$subFont.Dispose();$labelFont.Dispose();$ink.Dispose();$grey.Dispose();$format.Dispose()
}
Write-Output 'Rendered 4 NPU architecture diagrams.'
