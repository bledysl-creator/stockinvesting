# Windows 업데이트 재부팅 방지 (2026-12-22, 사용자 승인) — 관리자 PowerShell로 실행
# 1) 사용 시간 07:00~01:00 (최대 18시간: 장전 08:00 ~ 야간 작업까지)
# 2) 로그인 중 자동 재시작 안 함 (정책) — 되돌리기: 아래 값들을 Remove-ItemProperty
$log = 'C:\stockinvesting\tools\wu_active_hours.log'
try {
    $p = 'HKLM:\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings'
    Set-ItemProperty -Path $p -Name ActiveHoursStart -Value 7 -Type DWord
    Set-ItemProperty -Path $p -Name ActiveHoursEnd -Value 1 -Type DWord
    Set-ItemProperty -Path $p -Name SmartActiveHoursState -Value 0 -Type DWord
    $w = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate'; $a = "$w\AU"
    if (-not (Test-Path $w)) { New-Item -Path $w | Out-Null }
    if (-not (Test-Path $a)) { New-Item -Path $a | Out-Null }
    Set-ItemProperty -Path $w -Name SetActiveHours -Value 1 -Type DWord
    Set-ItemProperty -Path $w -Name ActiveHoursStart -Value 7 -Type DWord
    Set-ItemProperty -Path $w -Name ActiveHoursEnd -Value 1 -Type DWord
    Set-ItemProperty -Path $a -Name NoAutoRebootWithLoggedOnUsers -Value 1 -Type DWord
    $r = Get-ItemProperty $p | Select-Object ActiveHoursStart, ActiveHoursEnd, SmartActiveHoursState
    $q = Get-ItemProperty $a | Select-Object NoAutoRebootWithLoggedOnUsers
    "$(Get-Date -Format s) 완료 · 사용 시간 $($r.ActiveHoursStart)~$($r.ActiveHoursEnd) · 자동 재시작 금지 $($q.NoAutoRebootWithLoggedOnUsers)" | Out-File $log -Encoding utf8
} catch { "$(Get-Date -Format s) 실패 $_" | Out-File $log -Encoding utf8 }
