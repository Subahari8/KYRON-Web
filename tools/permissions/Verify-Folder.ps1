<#
Checks a protected folder and changes nothing. With -RecordFolder and -ReferenceFolder it also lists the state of its records.
Rules: every item must have exactly the intended rules. Opening: Windows must open every item for you with each of the 14 single
rights that make up Full Control, and must answer "access denied" to a token with only the groups of an ordinary account. Any
other answer is inconclusive and is listed with its Windows error. Files marked read-only refuse writing to everybody; there the
two writing rights are only calculated from the rules, and counted apart. The actions behind these rights are not carried out. It is no
test of a real sign-in as Codex, Guest, SYSTEM or an administrator. Audit settings are not checked. For one moment the folder is
let go, because holding it blocks the "delete" attempt.
Exit codes: 0 everything as intended and confirmed, 1 problems found, 2 refused, 3 rules right but some attempts inconclusive.
#>
param([Parameter(Mandatory)][AllowEmptyString()][string]$Target, [string]$RecordFolder, [string]$ReferenceFolder)
. (Join-Path $PSScriptRoot 'AclCommon.ps1')
try {
    $t = Resolve-Target $Target
    if ($RecordFolder -or $ReferenceFolder) { 'Records:'; Write-Lifecycle (Open-Ledger $t $RecordFolder $ReferenceFolder -ReadOnly) }
    $items = [FolderAcl]::Scan($t.Path)
    $rules = Find-Problems $items 'protected'
    $access = Test-OpenAccess $items $t
    "Items $($items.Count) | wrong rules: $($rules.Count) | items with wrong opening rights: $($access.Wrong.Count) | items not confirmed: $($access.Unsure.Count)"
    Write-Problems $rules; Write-Access $access
    if ($rules.Count -or $access.Wrong.Count) { 'NOT AS INTENDED'; exit 1 }
    if ($access.Unsure.Count) { 'RULES AS INTENDED, OPENING NOT FULLY CONFIRMED'; exit 3 }
    'AS INTENDED (rules, and the 14 opening rights; see the limits at the top of this script)'; exit 0
} catch { "$($_.Exception.Message)"; exit 2 }
