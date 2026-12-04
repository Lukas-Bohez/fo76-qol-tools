# Builds "Appalachia Guide.new.exe" next to this script, then runs its built-in self test.
$p = $PSScriptRoot
# these are generated from your own game install or supplied by you; see the README
$missing = "guide-expansion-data.json", "guide-background.jpg", "guide-skyline.jpg", "shops.zip", "pickups.zip", "challenges.json", "minimap.jpg", "places.json" |
  Where-Object { -not (Test-Path "$p\$_") }
if ($missing) { Write-Error "Missing build inputs: $($missing -join ', ')"; exit 1 }
$f = "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319"
& "$f\csc.exe" /nologo /target:winexe /optimize+ /codepage:65001 "/out:$p\Appalachia Guide.new.exe" `
  "/r:$f\WPF\PresentationFramework.dll" "/r:$f\WPF\PresentationCore.dll" "/r:$f\WPF\WindowsBase.dll" `
  /r:System.Xaml.dll /r:System.Web.Extensions.dll /r:System.IO.Compression.dll `
  "/resource:$p\Guide.expansion.xaml,GuideLayout" "/resource:$p\guide-expansion-data.json,GuideData" `
  "/resource:$p\guide-background.jpg,GuideMap" "/resource:$p\guide-skyline.jpg,SkylineMap" `
  "/resource:$p\shops.zip,ShopData" "/resource:$p\pickups.zip,PickupData" `
  "/resource:$p\challenges.json,Challenges" "/resource:$p\minimap.jpg,MiniMap" "/resource:$p\places.json,Places" `
  /r:System.Xml.Linq.dll /r:System.Xml.dll `
  "$p\AppalachiaGuide.expansion.cs" "$p\PatchArchives.cs" "$p\ShopFinder.cs" "$p\Companion.cs"
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$proof = "$p\verify.txt"
Remove-Item "$proof*" -ErrorAction SilentlyContinue
Start-Process "$p\Appalachia Guide.new.exe" -ArgumentList '--verify', "`"$proof`"" -Wait
Get-Content $proof
