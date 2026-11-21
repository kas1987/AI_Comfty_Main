# Art Dev worktree: newest stable ComfyUI tag, production checkout left untouched.
# Repeat this script to create a missing tree. Pass -Update to fast-forward an existing tree.
param([switch]$Update)

$ErrorActionPreference = "Stop"
$Art = "D:\.000_AI\ComfyUI-Art"
$Dev = "D:\.000_AI\ComfyUI-Art-Dev"
$Py = "C:\Users\kas41\AppData\Local\Programs\Python\Python311\python.exe"
$Index = "https://download.pytorch.org/whl/cu130"

function Get-LatestComfyTag {
    $lines = git -C $Art ls-remote --tags origin "refs/tags/v*"
    $best = $null
    $bestV = $null
    foreach ($line in $lines) {
        if ($line -match "refs/tags/(v\d+\.\d+\.\d+)$") {
            $name = $Matches[1]
            $ver = [version]($name.Substring(1))
            if ($null -eq $bestV -or $ver -gt $bestV) {
                $bestV = $ver
                $best = $name
            }
        }
    }
    if (-not $best) { throw "No vX.Y.Z tag on origin" }
    return $best
}

Write-Host "Resolving newest ComfyUI release tag..."
$tag = Get-LatestComfyTag
Write-Host "Newest tag: $tag"
git -C $Art fetch origin "refs/tags/${tag}:refs/tags/${tag}"

if (Test-Path $Dev) {
    if (-not (Test-Path (Join-Path $Dev "main.py"))) {
        throw "$Dev exists but is not a ComfyUI worktree"
    }
    if ($Update) {
        git -C $Dev checkout --detach $tag
    } else {
        $here = git -C $Dev describe --tags --always
        Write-Host "Worktree already present at $here. Pass -Update to move it to $tag."
    }
} else {
    git -C $Art worktree add --detach $Dev $tag
}

$nodes = Join-Path $Dev "custom_nodes"
New-Item -ItemType Directory -Force -Path $nodes | Out-Null
$own = @("ComfyUI-Impact-Pack", "ComfyUI-Impact-Subpack", "rgthree-comfy", "__pycache__")
Get-ChildItem (Join-Path $Art "custom_nodes") -Force | ForEach-Object {
    if ($own -contains $_.Name) { return }
    $dest = Join-Path $nodes $_.Name
    if (Test-Path $dest) { return }
    if ($_.PSIsContainer) {
        New-Item -ItemType Junction -Path $dest -Target $_.FullName | Out-Null
    } elseif ($_.Name -eq "websocket_image_save.py") {
        Copy-Item $_.FullName $dest
    }
}

$clones = @{
    "ComfyUI-Impact-Pack"    = "https://github.com/ltdrdata/ComfyUI-Impact-Pack.git"
    "ComfyUI-Impact-Subpack" = "https://github.com/ltdrdata/ComfyUI-Impact-Subpack.git"
    "rgthree-comfy"          = "https://github.com/rgthree/rgthree-comfy.git"
}
foreach ($name in $clones.Keys) {
    $dest = Join-Path $nodes $name
    if (Test-Path (Join-Path $dest ".git")) {
        if ($Update) {
            git -C $dest pull --ff-only
        }
    } else {
        git clone --depth 1 $clones[$name] $dest
    }
}

$modelsLink = Join-Path $Dev "models"
if (Test-Path $modelsLink) {
    $item = Get-Item $modelsLink -Force
    $isLink = [bool]($item.Attributes -band [IO.FileAttributes]::ReparsePoint)
    if (-not $isLink) {
        Remove-Item $modelsLink -Recurse -Force
        New-Item -ItemType Junction -Path $modelsLink -Target (Join-Path $Art "models") | Out-Null
    }
} else {
    New-Item -ItemType Junction -Path $modelsLink -Target (Join-Path $Art "models") | Out-Null
}

$extraPaths = Join-Path $Dev "extra_model_paths.yaml"
Copy-Item (Join-Path $Art "extra_model_paths.yaml") $extraPaths -Force
$sam2Block = @"

# SAM 2.1 checkpoints for Art Dev only. Production's extra_model_paths.yaml does not list this folder.
art_dev_sam2:
    base_path: D:/.000_AI/ComfyUI-Art-Dev/sam2
    is_default: false
    sams: .
"@
if ((Get-Content $extraPaths -Raw) -notmatch "art_dev_sam2:") {
    Add-Content -Path $extraPaths -Value $sam2Block -Encoding utf8
}

$userDefault = Join-Path $Dev "user\default"
New-Item -ItemType Directory -Force -Path $userDefault | Out-Null
$settingsPath = Join-Path $userDefault "comfy.settings.json"
if (-not (Test-Path $settingsPath)) {
    @"
{
    "Comfy.TutorialCompleted": true,
    "Comfy.VueNodes.Enabled": false
}
"@ | Set-Content -Path $settingsPath -Encoding utf8
}

$venvPy = Join-Path $Dev ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPy)) {
    & $Py -m venv (Join-Path $Dev ".venv")
}

$constraint = Join-Path $env:TEMP "comfy-art-dev-torch.txt"
@"
torch==2.14.1+cu130
torchvision==0.29.1+cu130
torchaudio==2.11.0+cu130
"@ | Set-Content $constraint -Encoding ascii

Write-Host "Installing PyTorch CUDA 13 (same build as production Art)..."
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install -c $constraint torch torchvision torchaudio --index-url $Index
if ($LASTEXITCODE -ne 0) { throw "torch install failed" }

Write-Host "Installing ComfyUI $tag requirements..."
& $venvPy -m pip install -r (Join-Path $Dev "requirements.txt") -c $constraint --extra-index-url $Index
if ($LASTEXITCODE -ne 0) { throw "requirements install failed" }

Write-Host "Installing production node dependencies, excluding Comfy pins..."
$freeze = & (Join-Path $Art ".venv\Scripts\python.exe") -m pip freeze
$skip = '^(torch|torchvision|torchaudio|comfyui-frontend-package|comfyui-workflow-templates|comfyui-embedded-docs|comfy-kitchen|comfy-aimdo|comfy-angle|comfyui-manager)([=<>]|$)'
$extra = Join-Path $env:TEMP "comfy-art-dev-extra.txt"
$freeze | Where-Object { $_ -and ($_ -notmatch $skip) -and ($_ -notmatch '^-e ') -and ($_ -notmatch ' @ ') } | Set-Content $extra -Encoding ascii
& $venvPy -m pip install -r $extra -c $constraint --extra-index-url $Index
if ($LASTEXITCODE -ne 0) { throw "extra dependency install failed" }

$impactReq = Join-Path $nodes "ComfyUI-Impact-Pack\requirements.txt"
if (Test-Path $impactReq) {
    $impactFiltered = Join-Path $env:TEMP "comfy-art-dev-impact.txt"
    Get-Content $impactReq | Where-Object { $_ -and ($_ -notmatch 'sam2') } | Set-Content $impactFiltered -Encoding ascii
    & $venvPy -m pip install -r $impactFiltered -c $constraint --extra-index-url $Index
    if ($LASTEXITCODE -ne 0) { throw "Impact Pack requirements failed" }
}
$subReq = Join-Path $nodes "ComfyUI-Impact-Subpack\requirements.txt"
if (Test-Path $subReq) {
    & $venvPy -m pip install -r $subReq -c $constraint --extra-index-url $Index
    if ($LASTEXITCODE -ne 0) { throw "Impact Subpack requirements failed" }
}

Write-Host "Installing current comfyui-manager, then restoring Comfy pins..."
& $venvPy -m pip install -U comfyui-manager
& $venvPy -m pip install -r (Join-Path $Dev "requirements.txt") -c $constraint --extra-index-url $Index
if ($LASTEXITCODE -ne 0) { throw "pin restore failed" }

$out = "D:\.000_AI_Studio_Lib\media\.01_StudioShoot\ArtDev"
New-Item -ItemType Directory -Force -Path $out | Out-Null
Write-Host "Art Dev ready: $Dev on tag $tag"
Write-Host "Start with .00_Starter_BATs\Start_ComfyUI_Art_Dev.bat  ->  http://127.0.0.1:8189"
