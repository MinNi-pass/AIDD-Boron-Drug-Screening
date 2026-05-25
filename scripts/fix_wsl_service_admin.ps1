#Requires -RunAsAdministrator
<#
.SYNOPSIS
Repair the local WSL service state required by bash.exe/wsl.exe.

.DESCRIPTION
This script is intentionally limited to Windows service/feature checks needed
for WSL startup. It does not install Linux distributions, GNINA, Vina, RDKit,
or any project dependency.

Run from an elevated PowerShell window:
  powershell -ExecutionPolicy Bypass -File scripts\fix_wsl_service_admin.ps1

If Windows optional features are disabled and you want this script to enable
them, run:
  powershell -ExecutionPolicy Bypass -File scripts\fix_wsl_service_admin.ps1 -EnableFeatures
#>

param(
    [switch]$EnableFeatures
)

$ErrorActionPreference = "Stop"

function Write-Step {
    param([string]$Message)
    Write-Host "`n===== $Message =====" -ForegroundColor Cyan
}

function Get-FeatureState {
    param([string]$FeatureName)
    try {
        Get-WindowsOptionalFeature -Online -FeatureName $FeatureName |
            Select-Object FeatureName, State
    }
    catch {
        [pscustomobject]@{
            FeatureName = $FeatureName
            State = "QUERY_FAILED: $($_.Exception.Message)"
        }
    }
}

Write-Step "WSL service repair"

$services = @("WSLService", "vmcompute", "hns")
foreach ($serviceName in $services) {
    $svc = Get-Service -Name $serviceName -ErrorAction SilentlyContinue
    if ($null -eq $svc) {
        Write-Host "[MISSING] $serviceName"
        continue
    }

    Write-Host "[FOUND] $serviceName status=$($svc.Status) startType=$($svc.StartType)"

    if ($serviceName -eq "WSLService" -and $svc.StartType -eq "Disabled") {
        Write-Host "[FIX] Set WSLService startup type to Manual"
        Set-Service -Name WSLService -StartupType Manual
    }

    if ($serviceName -in @("WSLService", "vmcompute") -and $svc.Status -ne "Running") {
        Write-Host "[FIX] Start $serviceName"
        Start-Service -Name $serviceName
    }
}

Write-Step "Windows optional features"
$featureNames = @(
    "Microsoft-Windows-Subsystem-Linux",
    "VirtualMachinePlatform",
    "Microsoft-Hyper-V-All"
)

foreach ($featureName in $featureNames) {
    $feature = Get-FeatureState -FeatureName $featureName
    Write-Host "[$($feature.State)] $($feature.FeatureName)"

    if ($EnableFeatures -and $feature.State -eq "Disabled") {
        Write-Host "[FIX] Enable $featureName"
        Enable-WindowsOptionalFeature -Online -FeatureName $featureName -NoRestart
    }
}

Write-Step "WSL status"
wsl --status
wsl -l -v

Write-Step "Done"
Write-Host "If features were enabled, restart Windows before rerunning project shell checks."
