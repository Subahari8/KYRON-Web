<#
After something was moved into a protected folder: gives items with OUTDATED inherited rules the rules of their folder.
The complete new access list is computed first and written as a whole; an empty list is never written.
Items with special rules, an empty list, links, hard links or another owner are reported and stay as they are. Special
rules and empty lists are replaced only with -ReplaceSpecialRules, after you have read the list. A folder with an empty list
cannot be held, so it is never repaired here (see the recovery instructions).
The old state is recorded first; Restore-Folder.ps1 undoes it.
Exit codes: 0 everything as intended and confirmed, 1 something still needs your decision or failed, 2 refused, nothing changed,
3 rules right but some opening attempts inconclusive.
#>
param([Parameter(Mandatory)][AllowEmptyString()][string]$Target, [Parameter(Mandatory)][string]$RecordFolder, [Parameter(Mandatory)][string]$ReferenceFolder, [switch]$ReplaceSpecialRules)
. (Join-Path $PSScriptRoot 'AclCommon.ps1')
$changing = $false; $failures = 0
try {
    $t = Resolve-Target $Target; $ledger = Open-Ledger $t $RecordFolder $ReferenceFolder
    $items = [FolderAcl]::Scan($t.Path); $problems = Find-Problems $items 'protected'
    if (-not $problems.Count) { 'Nothing to normalize.' } else {
        if (@($problems | Where-Object { Test-Same $_.Path $t.Path }).Count) { Write-Problems $problems; Stop-Refused 'the folder itself is not protected; use Protect-Folder.ps1' }
        $p = New-InheritPlan $items $problems (@('outdated') + $(if ($ReplaceSpecialRules) { 'explicit', 'empty' })) $t.Path
        if ($p.Changes) {
            if (@($items | Where-Object { $_.Error }).Count) { Write-Problems $problems; Stop-Refused 'some items cannot be read, so the old state cannot be recorded completely' }
            "Old state recorded: $(Save-Record $t @($items | Where-Object { -not $_.IsLink }) $ledger 'before-normalizing')"
            $changing = $true; $failures = [FolderAcl]::Apply($t.Path, $p.Plan, $false)
            'Change finished, checking the result'
            foreach ($c in $p.Plan.GetEnumerator()) { if ($c.Value.Result -cne 'checked') { "  $($c.Value.Result): $($c.Key)" } }
        }
    }
    $items = [FolderAcl]::Scan($t.Path); $problems = Find-Problems $items 'protected'; $access = Test-OpenAccess $items $t
    "Items $($items.Count) | wrong rules: $($problems.Count) | items with wrong opening rights: $($access.Wrong.Count) | items not confirmed: $($access.Unsure.Count) | failed: $failures"
    Write-Problems $problems; Write-Access $access
    if ($failures -or $problems.Count -or $access.Wrong.Count) { 'YOUR DECISION IS NEEDED'; exit 1 }
    if ($access.Unsure.Count) { 'RULES AS INTENDED, OPENING NOT FULLY CONFIRMED'; exit 3 }
    'AS INTENDED'; exit 0
} catch { "$($_.Exception.Message)"; if ($changing) { exit 1 }; exit 2 }
