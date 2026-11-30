param([ValidateSet('Probe','Run','Inspect')][string]$Action='Probe',[string]$Group='pilot')
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$folder=Join-Path $root 'restaurant_project/experiments'
New-Item -ItemType Directory -Force -Path $folder | Out-Null
$app=New-Object -ComObject Arena.Application
$app.Visible=$true
if($Action -eq 'Probe') {
    $file=Join-Path $folder 'Probe.doe'
    if(Test-Path -LiteralPath $file) {throw 'Probe output already exists'}
    Copy-Item -LiteralPath (Join-Path $root 'restaurant_project/v2/FF_V2.doe') -Destination $file
    $m=$app.Models.Open($file);$m.QuietMode=$true
    Get-Member -InputObject $m.SIMAN | Where-Object {$_.Name -match 'Seed|Stream|Random|Replic'} | Format-Table Name,Definition -AutoSize | Out-String -Width 240 | Write-Output
    $seed=$m.Modules.Create('Elements','Seeds',0,0)
    for($i=1;$i -le $seed.Definition.Operands.Count;$i++) {
        $o=$seed.Definition.Operands.Item($i)
        "OPERAND $($o.Name) default=$($o.DefaultValue)"
        if($o.PickListCount -gt 0){$v=$null;$o.PickList([ref]$v);$v | ConvertTo-Json -Compress}
    }
    $m.Save()
}
if($Action -eq 'Run') {
    $plan=Get-Content (Join-Path $folder 'experiment_plan.json') -Raw | ConvertFrom-Json
    $groupConfig=$plan.groups | Where-Object {$_.id -eq $Group}
    if(-not $groupConfig){throw "Unknown experiment group: $Group"}
    $groupFolder=Join-Path $folder $Group
    New-Item -ItemType Directory -Force -Path $groupFolder | Out-Null
    $source=Join-Path $root 'restaurant_project/v2/FF_V2.doe'
    function F([double]$v){return $v.ToString('R',[Globalization.CultureInfo]::InvariantCulture)}
    foreach($policyId in $groupConfig.policies) {
        $policy=$plan.policies | Where-Object {$_.id -eq $policyId}
        $path=Join-Path $groupFolder ($policyId+'.doe')
        $report=$path -replace '\.doe$','.out'
        if((Test-Path -LiteralPath $path) -and (Test-Path -LiteralPath $report)){
            $reportText=Get-Content -LiteralPath $report -Raw
            if($reportText -match 'Simulation run complete\.' -and $reportText.Contains("Summary for Replication $($groupConfig.replications) of $($groupConfig.replications)")){
                for($i=$app.Models.Count;$i -ge 1;$i--){
                    $old=$app.Models.Item($i)
                    if($old.FullName -eq $path){if($old.State -ne 0){$old.End()};$old.Save();$old.Close()}
                }
                "PRESERVED completed report $Group $policyId"
                continue
            }
        }
        if(Test-Path -LiteralPath $path){
            if(($Group -ne 'pilot' -and $Group -notlike 'initial_*') -or (Test-Path -LiteralPath ($path -replace '\.doe$','_runcheck.json'))){throw "Preserving existing experiment file $path"}
            for($i=$app.Models.Count;$i -ge 1;$i--){
                $old=$app.Models.Item($i)
                if($old.FullName -eq $path){if($old.State -ne 0){$old.End()};if(-not $old.Saved){$old.Save()};$old.Close()}
            }
            $oldReport=$path -replace '\.doe$','.out'
            if(Test-Path -LiteralPath $oldReport){Copy-Item -LiteralPath $oldReport -Destination ($oldReport+'.failed') -Force}
        }
        Copy-Item -LiteralPath $source -Destination $path -Force
        $m=$app.Models.Open($path);$m.QuietMode=$true;$m.Activate()
        $m.ProjectTitle="Staffing $Group $policyId - Group 191"
        $m.ProjectDescription="Staffing experiment: $($policy.label). $($groupConfig.replications) matched replications. Walk-rate factor $($groupConfig.walk_rate_factor). See experiment_plan.json."
        $m.NumberOfReplications=[string]$groupConfig.replications
        $m.DisplayDefaultReport=1;$m.BatchMode=$true
        $modules=@{}
        for($i=1;$i -le $m.Modules.Count;$i++){
            $o=$m.Modules.Item($i)
            try{$modules[$o.Data('Name')]=$o}catch{}
        }
        foreach($property in $policy.capacities.PSObject.Properties){$modules[$property.Name].Data('Capacity')=[string]$property.Value}
        $walkRate=[double]$modules['vWalkRate'].Data('Initial Value(1)')*[double]$groupConfig.walk_rate_factor
        $modules['vWalkRate'].Data('Initial Value(1)')=F $walkRate
        foreach($attribute in @('aOrderSample','aPaymentSample','aPickupSample')){
            $a=$m.Modules.Create('BasicProcess','Attribute',0,0);$a.Data('Name')=$attribute
        }
        foreach($spec in @(
            @{prefix='DT';rate='vDriveRate';stream=1;services=@(3,4,5)},
            @{prefix='Walk';rate='vWalkRate';stream=2;services=@(6,7,8)}
        )){
            $arrival=$modules[$spec.prefix+' Arrivals'];$s=$spec.stream;$rate=$spec.rate
            $arrival.Data('First Creation')="EXPO(60/MAX($rate,1e-9),$s)"
            $arrival.Data('Expression')="(TNOW < vCloseMinute)*EXPO(60/MAX($rate,1e-9),$s+8*(TNOW >= vCloseMinute))+(TNOW >= vCloseMinute)*1e10"
            $admit=$modules[$spec.prefix+' Admit']
            $attrs=@('aOrderSample','aPaymentSample','aPickupSample');$stages=@('order','payment','pickup')
            for($k=0;$k -lt 3;$k++){
                $n=$k+4;$stage=$stages[$k];$stream=$spec.services[$k]
                $admit.Data("Type($n)")='Attribute';$admit.Data("AName($n)")=$attrs[$k]
                $admit.Data("Value($n)")="LOGN(v${stage}Mean,v${stage}SD,$stream)"
            }
            $admit.UpdateShapes()
        }
        $modules['DT Order'].Data('Expression')='aOrderSample'
        $modules['DT Pay'].Data('Expression')='aPaymentSample'
        $modules['DT Pickup'].Data('Expression')='aPickupSample'
        $modules['Walk Order And Pay'].Data('Expression')='vWalkCounterScale*(aOrderSample+aPaymentSample)'
        $modules['Walk Food Handoff'].Data('Expression')='vWalkHandoffScale*aPickupSample'
        if($groupConfig.initial_orders){
            # Simple initial-condition stress test, using only standard Create/Assign modules.
            # Existing orders start awaiting order service; elapsed pre-noon waiting is unknown.
            foreach($spec in @(@{prefix='DT';key='drive';entity='Drive Thru Customer';y=-450},@{prefix='Walk';key='walk';entity='Walk In Customer';y=1450})){
                $initial=$m.Modules.Create('BasicProcess','Create',1800,$spec.y)
                $initial.Data('Name')=$spec.prefix+' Initial Orders'
                $initial.Data('Entity Type')=$spec.entity
                $initial.Data('First Creation')='0';$initial.Data('Units')='Minutes'
                $initial.Data('Batch Size')=[string]$groupConfig.initial_orders.($spec.key)
                $initial.Data('Max Batches')='1'
                $m.Connections.Create($initial,$modules[$spec.prefix+' Admit'],[Type]::Missing,[Type]::Missing,[Type]::Missing,[Type]::Missing,[Type]::Missing) | Out-Null
            }
            $m.ProjectDescription += ' Initial queues: '+($groupConfig.initial_orders | ConvertTo-Json -Compress)+'. All start awaiting order service; waiting before time zero excluded.'
        }
        $seed=$m.Modules.Create('Elements','Seeds',0,0)
        for($stream=1;$stream -le 10;$stream++){
            $seed.Data("Stream($stream)")=[string]$stream
            $seed.Data("Seed($stream)")=[string]$plan.initial_seeds."$stream"
            $seed.Data("InitOpt($stream)")='No'
        }
        for($i=1;$i -le $m.Shapes.Count;$i++){
            $shape=$m.Shapes.Item($i)
            if($shape.ParentModule -ne $null){continue}
            $text=$shape.TextValue
            if($text -like 'VARIABLE SERVICES*'){$shape.TextValue="$policyId | $($policy.label) | $($groupConfig.replications) replications"}
            if($text -like 'DRIVE THRU:*'){$shape.TextValue="DRIVE THRU: $($policy.capacities.'DT Order Takers') ORDER TAKERS / 1 CASHIER / 1 PICKUP WINDOW"}
            if($text -like 'WALK INS:*'){$shape.TextValue="WALK INS: $($policy.capacities.'Counter Cashier') COUNTER CASHIERS / SHARED EXPEDITERS: $($policy.capacities.'Shared Expediter')"}
            if($text -like 'Both handoffs*'){$shape.TextValue="Shared Expediter capacity: $($policy.capacities.'Shared Expediter') | Employees: $($policy.employees)"}
        }
        $m.Save();if(-not $m.Saved){throw 'Scenario save failed'}
        $m.WriteSIMAN()
        "RUNNING $Group $policyId ($($groupConfig.replications) replications)"
        $m.Go(2)
        $reportComplete=$false
        for($w=0;$w -lt 3000;$w++){
            if($m.State -eq 12){break}
            if($m.State -eq 7){throw "Arena runtime error: $Group $policyId"}
            Start-Sleep -Milliseconds 100
            if($w%10 -eq 0 -and (Test-Path -LiteralPath $report)){
                if((Get-Content -LiteralPath $report -Tail 4) -match 'Simulation run complete\.'){ $reportComplete=$true;break }
            }
            if($w%200 -eq 0){"PROGRESS $Group $policyId replication $($m.SIMAN.RunCurrentReplication())"}
        }
        if($m.State -ne 12 -and -not $reportComplete){throw "Arena scenario failed: $Group $policyId, state $($m.State); inspect its .err file"}
        $check=@{group=$Group;policy=$policyId;replications=$m.NumberOfReplications;end_time=$m.SIMAN.RunCurrentTime;counters=@{}}
        foreach($v in @('vAdmittedDT','vAdmittedWalk','vCompletedDT','vCompletedWalk','vInSystem')){$check.counters[$v]=$m.SIMAN.StringEvaluateFormula($v)}
        if($check.counters.vInSystem -ne 0 -or $check.counters.vAdmittedDT -ne $check.counters.vCompletedDT -or $check.counters.vAdmittedWalk -ne $check.counters.vCompletedWalk){throw 'End-of-run conservation failed'}
        $check | ConvertTo-Json -Depth 5 | Set-Content ($path -replace '\.doe$','_runcheck.json')
        $m.End();$m.BatchMode=$false;$m.DisplayDefaultReport=2;$m.Save()
        "COMPLETED $Group $policyId"
        $m.Close()
    }
}
