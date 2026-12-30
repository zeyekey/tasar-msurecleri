<#
Start the site (or the model trial) with a language model.
The API key is typed at a hidden prompt, kept only in this process and never written to a file.

  powershell -ExecutionPolicy Bypass -File scripts\start_with_llm.ps1             # Gemini API
  powershell -ExecutionPolicy Bypass -File scripts\start_with_llm.ps1 -Local      # Ollama on this computer
  powershell -ExecutionPolicy Bypass -File scripts\start_with_llm.ps1 -Trial      # run the 24-answer trial
  ... -Effort medium                 # minimal, low (default), medium, high, xhigh
  ... -Model gemini-3.1-flash-lite   # another model
#>
param(
    [switch]$Local,
    [switch]$Trial,
    [string]$Model = "",
    [ValidateSet("minimal", "low", "medium", "high", "xhigh")][string]$Effort = "low"
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
if ($Local) {
    if (-not $Model) { $Model = "qwen2.5:7b" }
    $env:LLM_BASE_URL = "http://localhost:11434/v1"
    $env:LLM_API_KEY = ""
} else {
    if (-not $Model) { $Model = "gemini-helium" }
    $env:LLM_EFFORT = $Effort
    $env:LLM_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
    $secret = Read-Host "Gemini API anahtarı (ekranda görünmez)" -AsSecureString
    $env:LLM_API_KEY = [System.Net.NetworkCredential]::new("", $secret).Password
    if (-not $env:LLM_API_KEY) { throw "Anahtar girilmedi." }
}
$env:LLM_MODEL = $Model
try {
    if ($Trial) {
        python scripts/llm_denemesi.py --repeat 3 --out ("runs/" + (Get-Date -Format "yyyy-MM-dd-HHmm") + "-llm")
    } else {
        python -m deadline_engine serve
    }
} finally {
    Remove-Item Env:LLM_API_KEY, Env:LLM_BASE_URL, Env:LLM_MODEL, Env:LLM_EFFORT -ErrorAction SilentlyContinue
}
