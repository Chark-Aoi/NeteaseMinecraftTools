# 读 GPU 进程计数器，看每个进程实际占了多少显存
# 用法：pwsh -File vram_live.ps1 [-TargetPid 8152] [-Top 6]
param([int]$TargetPid = 0, [int]$Top = 6)
$rows = Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory -ErrorAction SilentlyContinue |
    Where-Object { [int64]$_.DedicatedUsage -gt 20MB } |
    ForEach-Object {
        $m = [regex]::Match($_.Name, 'pid_(\d+)_')
        $procId = if ($m.Success) { [int]$m.Groups[1].Value } else { 0 }
        [pscustomobject]@{
            Pid      = $procId
            Name     = (Get-Process -Id $procId -ErrorAction SilentlyContinue).ProcessName
            DedMB    = [int]([int64]$_.DedicatedUsage / 1MB)
            SharedMB = [int]([int64]$_.SharedUsage / 1MB)
        }
    } |
    Sort-Object DedMB -Descending
if ($TargetPid -gt 0) { $rows = $rows | Where-Object { $_.Pid -eq $TargetPid } }
$rows | Select-Object -First $Top | Format-Table -AutoSize
Write-Output ('-- GPU 已用 ' + (nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader))
