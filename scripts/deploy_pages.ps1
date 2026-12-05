# Reconstruit l'export statique du frontend avec l'URL d'API donnee
# puis publie le resultat sur la branche `gh-pages` (GitHub Pages).
#
# Usage :
#   .\scripts\deploy_pages.ps1 -ApiUrl "https://jobhunter-ai-spain-api.onrender.com/api/v1"
#   .\scripts\deploy_pages.ps1 -ApiUrl "https://xxx.trycloudflare.com/api/v1"

param(
    [Parameter(Mandatory = $true)]
    [string]$ApiUrl,
    [string]$Message = "Deploy frontend to GitHub Pages",
    [string]$Git = "C:\Program Files\Git\cmd\git.exe",
    [string]$Npm = "C:\Users\admin\Documents\Pv2\.tools\node\npm.cmd"
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $root "frontend"
$worktree = Join-Path $root ".ghpages"
$api = $ApiUrl.TrimEnd("/")

Write-Host "== Build de l'export statique ==" -ForegroundColor Cyan
Push-Location $frontend
$env:GITHUB_PAGES = "true"
$env:NEXT_PUBLIC_API_URL = $api
& $Npm run build
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "Le build Next.js a echoue." }
Pop-Location

Write-Host "== Publication sur gh-pages ==" -ForegroundColor Cyan
& $Git -C $root fetch origin gh-pages
if (Test-Path $worktree) { & $Git -C $root worktree remove --force $worktree }
& $Git -C $root worktree add --force $worktree gh-pages
& $Git -C $worktree reset --hard origin/gh-pages

Get-ChildItem $worktree -Force | Where-Object { $_.Name -ne ".git" } | Remove-Item -Recurse -Force
Copy-Item -Path (Join-Path $frontend "out\*") -Destination $worktree -Recurse -Force
if (-not (Test-Path (Join-Path $worktree ".nojekyll"))) {
    New-Item -ItemType File (Join-Path $worktree ".nojekyll") | Out-Null
}

& $Git -C $worktree add -A
& $Git -C $worktree -c user.name="chakirabbou-commits" -c user.email="chakirabbou-commits@users.noreply.github.com" commit -m $Message
& $Git -C $worktree push origin HEAD:gh-pages
& $Git -C $root worktree remove --force $worktree

Write-Host "OK - GitHub Pages pointe maintenant vers : $api" -ForegroundColor Green
