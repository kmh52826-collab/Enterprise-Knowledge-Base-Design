# HEIC/HEIF 사진 → JPEG 변환 (Windows HEIF 확장 + WPF, 로컬에서만). 메타데이터(EXIF·GPS)는 옮기지 않는다.
# 사용: powershell -NoProfile -ExecutionPolicy Bypass -File heic2jpg.ps1 <src> <dst.jpg>
param([string]$src, [string]$dst)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationCore
$s = [IO.File]::OpenRead($src)
try {
    $dec = [Windows.Media.Imaging.BitmapDecoder]::Create($s, [Windows.Media.Imaging.BitmapCreateOptions]::None, [Windows.Media.Imaging.BitmapCacheOption]::OnLoad)
    $frame = $dec.Frames[0]
    $conv = New-Object Windows.Media.Imaging.FormatConvertedBitmap($frame, [Windows.Media.PixelFormats]::Bgr24, $null, 0)
    $enc = New-Object Windows.Media.Imaging.JpegBitmapEncoder
    $enc.QualityLevel = 92
    $enc.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($conv))
    $o = [IO.File]::Create($dst)
    try { $enc.Save($o) } finally { $o.Close() }
} finally { $s.Close() }
