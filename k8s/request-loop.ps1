# Sends a question to the gateway twice a second and counts failures.
# Run it while you kill pods:  .\k8s\request-loop.ps1
# The off-topic question goes through every service but skips the LLM, so it's fast.

$ok = 0
$failed = 0
$body = '{"question": "What is the capital of France?"}'

while ($true) {
    $time = Get-Date -Format "HH:mm:ss"
    try {
        Invoke-RestMethod -Method Post -Uri http://localhost:8080/ask -ContentType "application/json" -Body $body -TimeoutSec 10 | Out-Null
        $ok++
        Write-Host "$time  OK      (ok: $ok, failed: $failed)"
    }
    catch {
        $failed++
        Write-Host "$time  FAILED  (ok: $ok, failed: $failed)  $($_.Exception.Message)" -ForegroundColor Red
    }
    Start-Sleep -Milliseconds 500
}
