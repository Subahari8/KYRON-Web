<#
Writes back the recorded access lists and compares every item with the record, character by character, in a new reading.
Restored: access list and inheritance. Compared only: owner, group and the identity of every item. Not covered: audit settings.
An item that was replaced by another one is not changed, even if name, type and permissions are the same. The same holds for
items that are not in the record. It may be repeated, also after an interruption.
Exit codes: 0 RESTORED EXACTLY: every original item is there, is the same item and is exactly as recorded, and nothing else is there
            3 every original item still in its place is exactly as recorded and nothing failed, but items were replaced, removed,
              moved or added since. They are left alone. An original moved out of the folder keeps its strict rules.
            1 anything else (each point is listed)
            2 refused, nothing changed
-FollowFolder: only for result 3 after protection. Replaced and added items with plain inherited rules then get the rules of their
  restored folder, as if they had been made there now. Their old rules are recorded first. The result stays 3, never 0, and the
  record is ended, so that the folder can be protected again.
-AcceptOutdatedRecord: only the newest open record of the folder is accepted. For any other one read the reason first.
#>
param([Parameter(Mandatory)][string]$Record, [Parameter(Mandatory)][string]$ReferenceFolder, [switch]$AcceptOutdatedRecord, [switch]$FollowFolder)
. (Join-Path $PSScriptRoot 'AclCommon.ps1')
$changing = $false
try {
    $file = [IO.Path]::GetFullPath($Record); $r = Read-Record $file
    if ($FollowFolder -and $r.Reason -cne 'before-protection') { Stop-Refused '-FollowFolder is only for a record made before protection' }
    $t = Resolve-Target $r.Target
    if ($t.Id -cne $r.Id -or $t.Volume -cne $r.Volume) { Stop-Refused 'the folder with this name is not the recorded one' }
    $ledger = Open-Ledger $t ([IO.Path]::GetDirectoryName($file)) $ReferenceFolder; $name = [IO.Path]::GetFileName($file); $why = Get-Standing $ledger $name $r.Sha
    if ($why) { "This record of $($r.Made) is not confirmed as the newest open one: $why"; if (-not $AcceptOutdatedRecord) { Write-Lifecycle $ledger; Stop-Refused 'an outdated or unconfirmed record. Nothing was changed.' }; 'Accepted because of -AcceptOutdatedRecord.' }
    $plan = New-Plan; foreach ($i in $r.Items) { Add-Change $plan ($t.Path + $i.path) $i.folder $i.volume $i.id ([FolderAcl]::Dacl($i.sddl)) $null }
    "Restoring $($plan.Count) recorded items below $($t.Path)"
    $changing = $true
    $null = [FolderAcl]::Apply($t.Path, $plan, $false)
    'Change finished, checking the result'
    # judged only by a new reading, never by what the step above believes
    $now = New-Map; $unreadable = @(); $read = 0; foreach ($i in [FolderAcl]::Scan($t.Path)) { $read++; $now[$i.Path.Substring($t.Path.Length)] = $i; if ($i.Error) { $unreadable += "$($i.Path) : $($i.Error)" } }
    $known = New-Map; $missing = @(); $type = @(); $replaced = @(); $different = @(); $exact = 0; $gone = New-Map
    foreach ($i in $r.Items) {
        $known[$i.path] = 1; $n = $now[$i.path]; $full = $t.Path + $i.path
        if ($null -eq $n) { $missing += $full; $gone[$full] = 1 } elseif ($n.Error) { } elseif ($n.IsLink -or $n.IsFolder -ne $i.folder) { $type += $full; $gone[$full] = 1 }
        elseif ($n.Id -cne $i.id -or $n.Volume -cne $i.volume) { $replaced += $full; $gone[$full] = 1 }
        elseif ($n.Sddl -cne $i.sddl) { $different += "$full`n        recorded $($i.sddl)`n        now      $($n.Sddl)" } else { $exact++ }
    }
    $new = @($now.Keys | Where-Object { -not $known.ContainsKey($_) } | ForEach-Object { $t.Path + $_ })
    $failed = @($plan.GetEnumerator() | Where-Object { $_.Value.Result -notin 'written', 'already right' -and -not $gone.ContainsKey($_.Key) } | ForEach-Object { "$($_.Key) : $($_.Value.Result)" })
    "Exactly as recorded: $exact of $($r.Items.Count) items (identity, owner, group, access list, inheritance; audit settings are not covered)"
    foreach ($g in @(@('Missing', $missing), @('Replaced by another item', $replaced), @('Not in the record', $new), @('Different type', $type), @('Different permissions', $different), @('Unreadable', $unreadable), @('Failed operations', $failed))) {
        "$($g[0]): $(@($g[1]).Count)"; $g[1] | Select-Object -First 25 | ForEach-Object { "  $_" }
    }
    if ($different.Count + $unreadable.Count + $failed.Count -or $exact + $gone.Count -ne $r.Items.Count) { 'NOT RESTORED EXACTLY'; exit 1 }
    if ($exact -eq $r.Items.Count -and $read -eq $r.Items.Count -and $now.Count -eq $read -and -not $new.Count -and -not $gone.Count) {
        if (-not $ledger.Problem) { try { Close-Record $ledger $t $name 'closed' } catch { "The permissions are back, but the ledger could not be updated: $($_.Exception.Message)"; exit 1 } }
        'RESTORED EXACTLY'; exit 0
    }
    if ($FollowFolder) {
        $items = [FolderAcl]::Scan($t.Path); $p = New-InheritPlan $items (Find-Problems $items 'original') @('outdated') $t.Path; $bad = 0
        if ($p.Changes) {
            "Old rules of the other items recorded: $(Save-Record $t @($items | Where-Object { -not $_.IsLink }) $ledger 'before-normalizing' -Unlisted:([bool]$ledger.Problem))"
            $bad = [FolderAcl]::Apply($t.Path, $p.Plan, $false); foreach ($c in $p.Plan.GetEnumerator()) { if ($c.Value.Result -cne 'checked') { "  $($c.Value.Result): $($c.Key)" } }
        }
        $left = Find-Problems ([FolderAcl]::Scan($t.Path)) 'original'; Write-Problems $left
        if ($bad -or $left.Count) { "NOT RESTORED EXACTLY: $($left.Count) points on $(@($left | ForEach-Object Path | Sort-Object -Unique).Count) items need your decision, $bad failed"; exit 1 }
        if (-not $ledger.Problem) { Close-Record $ledger $t $name 'ended' }
        "NOT RESTORED EXACTLY: $exact original items are exactly as recorded, all others follow their folder now. The record is ended."; exit 3
    }
    'NOT RESTORED EXACTLY: all originals still in their place are, but items were replaced, removed, moved or added. They were left as they are (see -FollowFolder).'; exit 3
} catch { "$($_.Exception.Message)"; if ($changing) { 'NOT RESTORED EXACTLY'; exit 1 }; exit 2 }
