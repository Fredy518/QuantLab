# PowerShell script to migrate historical experiments from archive/results/ to research/
# This script organizes experiments by type and preserves their original structure

param(
    [string]$SourceDir = "archive/results",
    [string]$TargetDir = "research/ideas",
    [switch]$DryRun = $false
)

# Verify source directory exists
if (-not (Test-Path $SourceDir)) {
    Write-Error "Source directory not found: $SourceDir"
    exit 1
}

# Create target directory if it doesn't exist
if (-not (Test-Path $TargetDir)) {
    New-Item -ItemType Directory -Path $TargetDir -Force | Out-Null
    Write-Host "Created target directory: $TargetDir"
}

# Get all experiment directories
$experiments = Get-ChildItem -Path $SourceDir -Directory

# Group experiments by type (prefix before the timestamp)
$groupedExperiments = @{}

foreach ($exp in $experiments) {
    # Extract experiment type from directory name
    # Format: <type>_<timestamp>
    $parts = $exp.Name -split '_'
    
    # Find where the timestamp starts (timestamps are like 20251210_115841)
    $typeEndIndex = -1
    for ($i = $parts.Count - 1; $i -ge 0; $i--) {
        if ($parts[$i] -match '^\d{8}$') {
            $typeEndIndex = $i - 1
            break
        }
    }
    
    if ($typeEndIndex -ge 0) {
        $expType = $parts[0..$typeEndIndex] -join '_'
    } else {
        $expType = $exp.Name
    }
    
    if (-not $groupedExperiments.ContainsKey($expType)) {
        $groupedExperiments[$expType] = @()
    }
    
    $groupedExperiments[$expType] += $exp
}

# Migrate experiments
$totalMigrated = 0
$totalSkipped = 0

foreach ($expType in $groupedExperiments.Keys | Sort-Object) {
    $typeDir = Join-Path $TargetDir $expType
    
    # Create type-specific directory
    if (-not (Test-Path $typeDir)) {
        if ($DryRun) {
            Write-Host "[DRY RUN] Would create directory: $typeDir"
        } else {
            New-Item -ItemType Directory -Path $typeDir -Force | Out-Null
            Write-Host "Created directory: $typeDir"
        }
    }
    
    # Move experiments of this type
    foreach ($exp in $groupedExperiments[$expType]) {
        $targetPath = Join-Path $typeDir $exp.Name
        
        # Check if target already exists
        if (Test-Path $targetPath) {
            Write-Host "⊘ Skipping (already exists): $($exp.Name)"
            $totalSkipped++
        } else {
            if ($DryRun) {
                Write-Host "[DRY RUN] Would move: $($exp.FullName) → $targetPath"
            } else {
                Move-Item -Path $exp.FullName -Destination $targetPath -Force
                Write-Host "✓ Migrated: $($exp.Name) → $expType/"
            }
            $totalMigrated++
        }
    }
}

# Summary
Write-Host ""
Write-Host "Migration Summary:"
Write-Host "  Total migrated: $totalMigrated"
Write-Host "  Total skipped: $totalSkipped"
Write-Host "  Target directory: $TargetDir"

if ($DryRun) {
    Write-Host ""
    Write-Host "This was a DRY RUN. Use -DryRun:`$false to actually migrate."
}
