param(
    [ValidateSet('Main','Verify','NoWalk','NoDrive')][string]$Variant='Main',
    [ValidateSet('Build','Run','Probe','Inspect')][string]$Action='Build'
)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$folder=Join-Path $root 'restaurant_project/v2'
$inputs=Get-Content (Join-Path $folder 'service_inputs.json') -Raw | ConvertFrom-Json
$filename=switch($Variant){'Main'{'FF_V2.doe'} 'Verify'{'FF_Check.doe'} 'NoWalk'{'FF_NoWalk.doe'} 'NoDrive'{'FF_NoDrive.doe'}}
if($Variant -ne 'Main') {$folder=Join-Path $folder 'checks';New-Item -ItemType Directory -Force -Path $folder | Out-Null}
$path=Join-Path $folder $filename
$app=New-Object -ComObject Arena.Application
$app.Visible=$true
function F([double]$n) {return $n.ToString('R',[Globalization.CultureInfo]::InvariantCulture)}
function Module($kind,$name,$x=0,$y=0) {
    $item=$script:m.Modules.Create('BasicProcess',$kind,$x,$y)
    $item.Data('Name')=$name
    return $item
}
function Link($from,$to,$operand=$null) {
    $src=if($operand){$operand}else{[Type]::Missing}
    $script:m.Connections.Create($from,$to,$src,[Type]::Missing,[Type]::Missing,[Type]::Missing,[Type]::Missing,[Type]::Missing) | Out-Null
}
function Variable($name,$value) {
    $v=Module 'Variable' $name
    $v.Data('Initial Value(1)')=F $value
}
function Resource($name,$capacity) {
    $r=Module 'Resource' $name
    $r.Data('Capacity')=[string]$capacity
}
function Process($name,$expression,$resources,$x,$y) {
    $p=Module 'Process' $name $x $y
    $p.Data('Action')='Seize Delay Release'
    $p.Data('Units')='Minutes'
    $p.Data('DelayType')='Expression'
    $p.Data('Expression')=$expression
    for($i=0;$i -lt $resources.Count;$i++) {
        $p.Data("Resource Name($($i+1))")=$resources[$i]
        $p.Data("Quantity($($i+1))")='1'
    }
    $p.UpdateShapes()
    return $p
}
function Assign($name,$items,$x,$y) {
    $a=Module 'Assign' $name $x $y
    for($i=0;$i -lt $items.Count;$i++) {
        $k=$i+1
        $a.Data("Type($k)")=$items[$i].type
        if($items[$i].type -eq 'Variable') {$a.Data("VName($k)")=$items[$i].name}
        else {$a.Data("AName($k)")=$items[$i].name}
        $a.Data("Value($k)")=$items[$i].value
    }
    $a.UpdateShapes()
    return $a
}
function Entry($prefix,$entity,$rateVariable,$counter,$y) {
    $c=Module 'Create' "$prefix Arrivals" 0 $y
    $c.Data('Entity Type')=$entity
    $c.Data('Units')='Minutes'
    $c.Data('Interarrival Type')='Expression'
    if($Variant -eq 'Verify') {
        $c.Data('First Creation')='1';$c.Data('Expression')='2';$c.Data('Max Batches')='3'
    } else {
        $interval="EXPO(60/MAX($rateVariable,1e-9))"
        $c.Data('First Creation')=$interval
        $c.Data('Expression')="(TNOW < vCloseMinute)*$interval+(TNOW >= vCloseMinute)*1e10"
    }
    $gate=Module 'Decide' "$prefix Before Closing" 1000 $y
    $gate.Data('Type')='If';$gate.Data('If')='Expression';$gate.Data('Value')='TNOW < vCloseMinute'
    $admit=Assign "$prefix Admit" @(
        @{type='Variable';name='vInSystem';value='vInSystem+1'},
        @{type='Variable';name=$counter;value="$counter+1"},
        @{type='Attribute';name='aArrivalTime';value='TNOW'}
    ) 2100 $y
    $reject=Module 'Dispose' "$prefix Excluded After Closing" 1000 ($y+650)
    $reject.Data('EntStats')='No'
    Link $c $gate
    Link $gate $admit 'Next Label Yes'
    Link $gate $reject 'Next Label No'
    return $admit
}
function Leave($prefix,$from,$counter,$x,$y) {
    $leave=Assign "$prefix Finish" @(
        @{type='Variable';name='vInSystem';value='vInSystem-1'},
        @{type='Variable';name=$counter;value="$counter+1"}
    ) $x $y
    $d=Module 'Dispose' "$prefix Depart" ($x+900) $y
    Link $from $leave;Link $leave $d
}
function Find-OpenModel($file) {
    for($i=1;$i -le $app.Models.Count;$i++) {if($app.Models.Item($i).FullName -eq $file){return $app.Models.Item($i)}}
    return $null
}
if($Action -in @('Run','Inspect')) {
    $script:m=Find-OpenModel $path
    if(-not $script:m) {$script:m=$app.Models.Open($path)}
    if($script:m.State -ne 0) {throw 'Model has an active simulation; end it in Arena before running automation.'}
} else {
    if(Test-Path -LiteralPath $path) {throw "Preserving existing model $path. Use -Action Run to recheck it."}
    $script:m=$app.Models.Add();$script:m.Activate();$script:m.QuietMode=$true
    $script:m.SaveAs($path)
    if($script:m.FullName -ne $path) {throw 'Arena did not save the new model. Check for an open Arena dialog.'}
    if($Action -eq 'Probe') {
        $record=Module 'Record' 'Probe Record'
        foreach($kind in @('Record','Entity','Process')) {
            $obj=if($kind -eq 'Record'){$record}else{Module $kind "Probe $kind"}
            "MODULE $kind"
            for($i=1;$i -le $obj.Definition.Operands.Count;$i++) {
                $o=$obj.Definition.Operands.Item($i)
                "FIELD $($o.Name) DEFAULT $($o.DefaultValue)"
                if($o.PickListCount -gt 0) {$vals=$null;$o.PickList([ref]$vals);$vals | ConvertTo-Json -Compress}
            }
        }
        $script:m.Save();exit
    }
    $script:m.ProjectTitle="Fast Food V2 $Variant - FDOT Appendix B Palm Bay"
    $script:m.AnalystName='Project Group 191'
    $script:m.ProjectDescription='Appendix B site 15, Palm Bay. Grouped lognormal service fits. Walk-in arrival and service proxies; staffing assumptions in README_V2.txt. FIFO; close and drain; no explicit kitchen or lane blocking.'
    $script:m.BaseTimeUnits=2;$script:m.ReplicationLengthTimeUnits=2;$script:m.WarmUpPeriodTimeUnits=2
    $script:m.WarmUpPeriod='0';$script:m.ReplicationLength='10000'
    $script:m.NumberOfReplications=if($Variant -eq 'Main'){'30'}elseif($Variant -eq 'Verify'){'1'}else{'3'}
    $script:m.TerminatingCondition='TNOW >= vCloseMinute && vInSystem == 0'
    $script:m.InitializeStatisticsBetweenReplications=$true
    $script:m.InitializeSystemBetweenReplications=$true
    $script:m.ActiveView.AutoConnect=$false;$script:m.ActiveView.Grid=$false;$script:m.ActiveView.Snap=$false
    $script:m.ActiveView.BackgroundColor=16777215
    Variable 'vCloseMinute' $(if($Variant -eq 'Verify'){10}else{60})
    Variable 'vDriveRate' $(if($Variant -eq 'NoDrive'){0}else{$inputs.traffic.drive_rate_per_hour})
    Variable 'vWalkRate' $(if($Variant -eq 'NoWalk'){0}else{$inputs.traffic.walk_rate_per_hour})
    foreach($name in @('vInSystem','vAdmittedDT','vAdmittedWalk','vCompletedDT','vCompletedWalk')) {Variable $name 0}
    Variable 'vWalkCounterScale' 1
    Variable 'vWalkHandoffScale' 1
    foreach($stage in @('order','payment','pickup')) {
        $fit=$inputs.stages.$stage.fitted_lognormal
        Variable "v${stage}Mean" ($fit.mean_seconds/60)
        Variable "v${stage}SD" ($fit.sd_seconds/60)
    }
    foreach($name in @('aArrivalTime')) {Module 'Attribute' $name | Out-Null}
    $dtEntity=Module 'Entity' 'Drive Thru Customer';$dtEntity.Data('Picture')='Picture.Van'
    $wiEntity=Module 'Entity' 'Walk In Customer';$wiEntity.Data('Picture')='Picture.Person'
    Resource 'DT Order Takers' 2
    Resource 'DT Cashier' 1
    Resource 'Counter Cashier' 1
    Resource 'Shared Expediter' 1
    Resource 'DT Pickup Window' 1
    $orderExpr=if($Variant -eq 'Verify'){'vorderMean'}else{'LOGN(vorderMean,vorderSD)'}
    $payExpr=if($Variant -eq 'Verify'){'vpaymentMean'}else{'LOGN(vpaymentMean,vpaymentSD)'}
    $pickupExpr=if($Variant -eq 'Verify'){'vpickupMean'}else{'LOGN(vpickupMean,vpickupSD)'}
    $dtAdmit=Entry 'DT' 'Drive Thru Customer' 'vDriveRate' 'vAdmittedDT' 0
    $dtOrder=Process 'DT Order' $orderExpr @('DT Order Takers') 3100 0
    $dtPay=Process 'DT Pay' $payExpr @('DT Cashier') 4100 0
    $dtPickup=Process 'DT Pickup' $pickupExpr @('DT Pickup Window','Shared Expediter') 5100 0
    Link $dtAdmit $dtOrder;Link $dtOrder $dtPay;Link $dtPay $dtPickup
    Leave 'DT' $dtPickup 'vCompletedDT' 6100 0
    $wiAdmit=Entry 'Walk' 'Walk In Customer' 'vWalkRate' 'vAdmittedWalk' 1900
    $wiCounter=Process 'Walk Order And Pay' "vWalkCounterScale*($orderExpr+$payExpr)" @('Counter Cashier') 3100 1900
    $wiHandoff=Process 'Walk Food Handoff' "vWalkHandoffScale*$pickupExpr" @('Shared Expediter') 5100 1900
    Link $wiAdmit $wiCounter;Link $wiCounter $wiHandoff
    Leave 'Walk' $wiHandoff 'vCompletedWalk' 6100 1900
    $clock=Module 'Create' 'Closing Clock' 0 4000
    $clock.Data('First Creation')='vCloseMinute';$clock.Data('Units')='Minutes';$clock.Data('Max Batches')='1'
    $discard=Module 'Dispose' 'Closing Clock Excluded' 1100 4000;$discard.Data('EntStats')='No'
    Link $clock $discard
    function Label($x,$y,$text,$height=85,$bold=$false) {
        $script:m.Shapes.CreateText($x,$y,$text,'Arial',$height,0,$bold,$false,$false) | Out-Null
    }
    Label 0 -1250 'FAST FOOD RESTAURANT | GROUP 191' 180 $true
    Label 0 -1000 "VARIABLE SERVICES + WALK INS | $Variant" 110 $true
    Label 0 -750 'FDOT Appendix B / site 15 / Palm Bay | Minutes | Admit for 60 minutes then drain' 85
    Label 3100 -250 'DRIVE THRU: 2 ORDER TAKERS / 1 CASHIER / 1 PICKUP WINDOW' 85 $true
    Label 3100 1650 'WALK INS: 1 COUNTER CASHIER / SHARED FOOD EXPEDITER' 85 $true
    Label 4000 1100 'Both handoffs require Shared Expediter (assumed capacity 1)' 85 $true
    Label 2100 3100 'Walk-in rate, service proxies and staffing are assumptions; see README_V2.txt.' 85
    Label 2100 3300 'No extra kitchen delay. Handoff occupancy can include waiting for food.' 85
    Label 2100 3500 'Start empty; unlimited queues; no lane blocking. Utilization includes drain time.' 85
    foreach($obj in @($dtEntity,$wiEntity,$dtAdmit,$wiAdmit)) {$obj.UpdateShapes()}
    $script:m.ActiveView.Selection.DeselectAll();$script:m.ActiveView.ZoomAll()
    $script:m.Save()
    if(-not $script:m.Saved){throw 'Arena did not save changes'}
    "SAVED $path modules=$($script:m.Modules.Count) connections=$($script:m.Connections.Count)"
}
if($Action -eq 'Inspect') {
    if(-not $script:m.Saved) {throw 'Unsaved model changes detected; refusing to close for readback'}
    $script:m.Close()
    $script:m=$app.Models.Open($path)
    $manifest=@{Filename=$filename;BaseTimeUnits=[int]$script:m.BaseTimeUnits;Replications=$script:m.NumberOfReplications;AnimatedQueues=$script:m.Queues.Count;Variables=@{};Processes=@{};Resources=@{}}
    for($i=1;$i -le $script:m.Modules.Count;$i++) {
        $o=$script:m.Modules.Item($i)
        $name=$o.Data('Name')
        switch($o.Definition.Name) {
            'Variable' {$manifest.Variables[$name]=$o.Data('Initial Value(1)')}
            'Process' {$manifest.Processes[$name]=$o.Data('Expression')}
            'Resource' {$manifest.Resources[$name]=$o.Data('Capacity')}
        }
    }
    if($manifest.BaseTimeUnits -ne 2 -or $manifest.Processes.Count -ne 5 -or $manifest.Resources.Count -ne 5 -or $manifest.AnimatedQueues -ne 5) {throw 'Saved model structure failed readback'}
    $manifest | ConvertTo-Json -Depth 6 | Set-Content ($path -replace '\.doe$','_manifest.json')
    $script:m.Activate();$script:m.Show()
    "REOPENED $path saved=$($script:m.Saved) units=$($script:m.BaseTimeUnits) replications=$($script:m.NumberOfReplications) queues=$($script:m.Queues.Count)"
    exit
}
$script:m.QuietMode=$true;$script:m.BatchMode=$true;$script:m.DisplayDefaultReport=1
$script:m.Save();$script:m.WriteSIMAN();$script:m.Go(2)
for($step=0;$step -lt 450 -and $script:m.State -notin @(0,7,12);$step++){Start-Sleep -Milliseconds 100}
"RUN $Variant state=$($script:m.State) time=$($script:m.SIMAN.RunCurrentTime)"
if($script:m.State -ne 12) {throw "Arena run failed. Inspect $($path -replace '\.doe$','.err')"}
$runCheck=@{Variant=$Variant;State=[int]$script:m.State;EndTime=[double]$script:m.SIMAN.RunCurrentTime;Replications=$script:m.NumberOfReplications;Counters=@{}}
foreach($name in @('vAdmittedDT','vAdmittedWalk','vCompletedDT','vCompletedWalk','vInSystem')) {
    $runCheck.Counters[$name]=[double]$script:m.SIMAN.StringEvaluateFormula($name)
}
if($runCheck.Counters.vInSystem -ne 0 -or $runCheck.Counters.vAdmittedDT -ne $runCheck.Counters.vCompletedDT -or $runCheck.Counters.vAdmittedWalk -ne $runCheck.Counters.vCompletedWalk) {throw 'End-of-run customer conservation failed'}
$runCheck | ConvertTo-Json -Depth 5 | Set-Content ($path -replace '\.doe$','_runcheck.json')
$script:m.End();$script:m.BatchMode=$false;$script:m.DisplayDefaultReport=2
$script:m.Save();$script:m.ActiveView.ZoomAll();$script:m.Activate();$script:m.Show()
"VERIFIED $path"
