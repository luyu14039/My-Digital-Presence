# daily_start.ps1
# Automation Script: Start App -> Start Tunnel -> Get URL -> Update index.html

$AppScript = "app.py"
$HtmlFile = "index.html"
$CloudflaredLog = "cloudflared.log"

Write-Host "SC STARTING STATUS MONITOR SYSTEM..." -ForegroundColor Cyan

# 1. Start Python Backend (New Window)
Write-Host "1. Starting app.py in new window..." -ForegroundColor Yellow
$AppProcess = Start-Process python -ArgumentList $AppScript -PassThru -WindowStyle Minimized
Write-Host "   - app.py running in background (PID: $($AppProcess.Id))" -ForegroundColor Green

# 2. Start Cloudflare Tunnel (Background Job)
Write-Host "2. Starting Cloudflare Tunnel..." -ForegroundColor Yellow
# Cleanup old log
if (Test-Path $CloudflaredLog) { Remove-Item $CloudflaredLog }

$TunnelJob = Start-Job -ScriptBlock {
    param($LogFile)
    # Redirect stderr to stdout to capture in file
    cloudflared tunnel --url http://localhost:5000 > $LogFile 2>&1
} -ArgumentList $CloudflaredLog

# 3. Listen for URL
Write-Host "3. Waiting for Public URL (Please wait)..." -ForegroundColor Yellow
$TunnelUrl = $null
$Timeout = 30 # seconds
$Timer = 0

while ($null -eq $TunnelUrl -and $Timer -lt $Timeout) {
    Start-Sleep -Seconds 1
    $Timer++
    
    if (Test-Path $CloudflaredLog) {
        try {
            # Read log with shared access allowed
            $Content = Get-Content $CloudflaredLog -ErrorAction SilentlyContinue
            if ($Content -match "https://[-a-z0-9]+\.trycloudflare\.com") {
                $TunnelUrl = $matches[0]
            }
        } catch {}
    }
}

if ($null -eq $TunnelUrl) {
    Write-Host "X FAILED to get URL. Check cloudflared or network." -ForegroundColor Red
    Stop-Process -Id $AppProcess.Id -ErrorAction SilentlyContinue
    Remove-Job -Job $TunnelJob -Force
    exit
}

Write-Host "   - Captured URL: $TunnelUrl" -ForegroundColor Green

# 4. Update index.html
Write-Host "4. Updating $HtmlFile..." -ForegroundColor Yellow
$HtmlContent = Get-Content $HtmlFile -Raw -Encoding UTF8
# Regex replace the DEFAULT_TUNNEL_URL constant
$NewContent = $HtmlContent -replace "const DEFAULT_TUNNEL_URL = '.*?';", "const DEFAULT_TUNNEL_URL = '$TunnelUrl';"
Set-Content -Path $HtmlFile -Value $NewContent -Encoding UTF8
Write-Host "   - File Updated Successfully!" -ForegroundColor Green

# 5. Completion
Write-Host "`nV OK! All services started." -ForegroundColor Cyan
Write-Host "You can now run git commands in a NEW terminal:" -ForegroundColor White
Write-Host "   git commit -am 'Update tunnel url'" -ForegroundColor Gray
Write-Host "   git push" -ForegroundColor Gray
Write-Host "`n! Script is running to keep tunnel alive. Press [Enter] to stop and exit." -ForegroundColor Yellow

Read-Host

# 6. Cleanup
Write-Host "Stopping all services..." -ForegroundColor Cyan
Stop-Process -Id $AppProcess.Id -ErrorAction SilentlyContinue
Stop-Job -Job $TunnelJob
Remove-Job -Job $TunnelJob
if (Test-Path $CloudflaredLog) { Remove-Item $CloudflaredLog }
Write-Host "Exited."
