<#
Protects ONE designated folder: full control for you, SYSTEM and Administrators, nothing for anybody else.
Exit codes: 0 protected (now or already before); rules and all 14 opening rights confirmed for every item. One exception is
              counted in the output: Windows refuses writing to files marked read-only, so there those two rights are only calculated
            3 protected and all rules right, but some opening attempts were inconclusive (each is listed; for example a file in use)
            1 changed but NOT right (use Restore-Folder.ps1)
            2 refused, nothing changed
It stops at anything unexpected and never removes a special permission. Programs that already have a file or folder open keep
that access until they close it.
-RecordFolder and -ReferenceFolder are two separate existing folders that only you, SYSTEM and Administrators can change.
-StartNewHistory: only if the ledger or its reference is lost or damaged. The old files are kept under another name.
#>
param([Parameter(Mandatory)][AllowEmptyString()][string]$Target, [Parameter(Mandatory)][string]$RecordFolder, [Parameter(Mandatory)][string]$ReferenceFolder, [switch]$StartNewHistory)
. (Join-Path $PSScriptRoot 'AclCommon.ps1')
$changing = $false
try {
    $t = Resolve-Target $Target; $ledger = Open-Ledger $t $RecordFolder $ReferenceFolder
    $items = [FolderAcl]::Scan($t.Path)
    "Checked $($items.Count) items below $($t.Path)"
    if (-not (Find-Problems $items 'protected').Count) {
        $access = Test-OpenAccess $items $t; Write-Access $access; $code = if ($access.Wrong.Count) { 1 } elseif ($access.Unsure.Count) { 3 } else { 0 }
        "Its rules are already exactly as intended. Nothing was changed. Opening rights: $(@{ 0 = 'confirmed'; 1 = 'WRONG'; 3 = 'not fully confirmed' }[$code])"; exit $code
    }
    $problems = Find-Problems $items 'original'
    if ($problems.Count) {
        Write-Problems $problems; $open = @($ledger.Entries | Where-Object { $_.state -ceq 'open' }); if ($open.Count) { "An earlier change of this folder is still open. Undo it first, with the record: $(Join-Path $ledger.Folder $open[-1].name)" }
        Stop-Refused "$($problems.Count) unexpected permissions or items. Nothing was changed."
    }
    # the complete new rules of every item: strict for the folder, and what Windows computes from them for the items below
    $plan = New-Plan; $folderDacl = Get-Expected $StrictDacl $true; $fileDacl = Get-Expected $StrictDacl $false
    foreach ($i in $items) { Add-Change $plan $i.Path $i.IsFolder $i.Volume $i.Id $(if (Test-Same $i.Path $t.Path) { $StrictDacl } elseif ($i.IsFolder) { $folderDacl } else { $fileDacl }) $i.Sddl }
    if ((Get-Expected $folderDacl $true) -cne $folderDacl -or (Get-Expected $folderDacl $false) -cne $fileDacl) { throw 'the computed rules are not stable' }
    if ($ledger.Problem -and $StartNewHistory) { "A new history begins, because: $($ledger.Problem)"; Reset-Ledger $ledger }
    $record = Save-Record $t $items $ledger 'before-protection'
    "Original permissions recorded: $record"
    $undo = "Undo with: Restore-Folder.ps1 -Record '$record' -ReferenceFolder '$([IO.Path]::GetDirectoryName($ledger.Reference))'"
    $changing = $true
    $failures = [FolderAcl]::Apply($t.Path, $plan, $true)
    'Change finished, checking the result'
    $plan.GetEnumerator() | Where-Object { $_.Value.Result -notin 'written', 'already right', 'not reached or missing' } | Select-Object -First 50 | ForEach-Object { "  FAILED $($_.Key)`n        $($_.Value.Result)" }
    [FolderAcl]::Unplanned | Select-Object -First 50 | ForEach-Object { "  FAILED $_`n        new since the check" }
    $after = [FolderAcl]::Scan($t.Path); $problems = Find-Problems $after 'protected'
    $ids = New-Map; foreach ($i in $after) { $ids[$i.Path] = "$($i.Volume) $($i.Id)" }; $other = @($items | Where-Object { $ids[$_.Path] -cne "$($_.Volume) $($_.Id)" })
    if ($failures -or $problems.Count -or $other.Count -or $after.Count -ne $items.Count) {
        Write-Problems $problems; "NOT PROTECTED AS INTENDED: $failures failures, $($problems.Count) problems, $($other.Count) items replaced or missing, $($after.Count) items now and $($items.Count) before. $undo"; exit 1
    }
    $access = Test-OpenAccess $after $t; Write-Access $access
    if ($access.Wrong.Count) { "NOT PROTECTED AS INTENDED: wrong opening rights on $($access.Wrong.Count) items. $undo"; exit 1 }
    if ($access.Unsure.Count) { "PROTECTED, NOT FULLY CONFIRMED: $($after.Count) items have the intended rules; the attempts listed above were inconclusive. Close the programs and run Verify-Folder.ps1. $undo"; exit 3 }
    "PROTECTED AND CONFIRMED: $($after.Count) items. $undo"
    exit 0
} catch {
    "$($_.Exception.Message)"
    if ($changing) { 'The change may be incomplete. Undo it with Restore-Folder.ps1 and the record above.'; exit 1 }
    exit 2
}
