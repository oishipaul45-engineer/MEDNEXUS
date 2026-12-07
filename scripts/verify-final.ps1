$ErrorActionPreference='Stop'
Set-Location "$HOME\OneDrive\Desktop\MEDNEXUS"
$base='http://127.0.0.1:18000/api/v1/intelligence'
foreach($budget in @(0,10000)){
 $elapsed=Measure-Command {$script:r=Invoke-RestMethod "$base/joint?medicines=MED-001,MED-002,MED-003&horizon_days=14&budget=$budget"}
 if($r.procurement_cost_inr -gt $budget){throw 'Budget exceeded'}
 foreach($v in $r.remaining_storage.PSObject.Properties.Value){if($v -lt 0){throw 'Storage exceeded'}}
 Write-Host "Budget $budget passed; elapsed $($elapsed.TotalSeconds) seconds"
}
foreach($surge in @(1,1.5,2)){
 $r=Invoke-RestMethod "$base/parallel/MED-001?horizon_days=14&surge=$surge"
 foreach($ledger in @($r.baseline_ledger,$r.intervention_ledger)){if($null -eq $ledger -or [math]::Abs($ledger.conservation_residual) -gt 0.000001){throw 'Conservation failed'}}
 Write-Host "Conservation passed: surge $surge"
}