# Access to KYRON Web's files

Only you, SYSTEM and Administrators may use `C:\KYRON_WEB`. KYRON Web checks this at every start and does not start if
it is not so. It never changes a rule itself.

## If KYRON Web does not start because of the access

| Message | What to do |
|---|---|
| Other accounts have access, or an unexpected kind of rule | Another program, for example Codex, added a rule. Run **Verify**, read the list, then **Normalize** with `-ReplaceSpecialRules`, or **Protect** if the whole folder is open |
| A file belongs to another account | Another account made it. Look at it first; then copy what you need and delete the original |
| The data folders have not been accepted | Normal before the very first start. Otherwise the record is gone, so look first: `python -m webui.maintenance folders show`. If they are right: `folders accept` |
| A data folder is missing or not the one used last | Put the old folder back. If you replaced it on purpose: `folders show`, then `folders accept` |
| The record of the data folders is damaged or forged | Look with `folders show` and compare the number of facts and the dates. Only then `folders accept`; the old record is kept in `protection` |
| You do not have Full Control | **Verify** shows the file |

The last 20 refusals are in `runtime\logs\start-refused.log`.

## The scripts

They accept only `C:\KYRON_WEB` and disposable test folders. The records lie outside the folder, in
`%USERPROFILE%\KYRON_WEB_PERMISSIONS`. Stop KYRON Web first. In PowerShell, in this folder:

    $k = "$env:USERPROFILE\KYRON_WEB_PERMISSIONS"
    powershell -ExecutionPolicy Bypass -File Verify-Folder.ps1    C:\KYRON_WEB "$k\records" "$k\reference"
    powershell -ExecutionPolicy Bypass -File Protect-Folder.ps1   C:\KYRON_WEB "$k\records" "$k\reference"
    powershell -ExecutionPolicy Bypass -File Normalize-Incoming.ps1 C:\KYRON_WEB "$k\records" "$k\reference" -ReplaceSpecialRules
    powershell -ExecutionPolicy Bypass -File Restore-Folder.ps1 -Record "$k\records\<name>.record" -ReferenceFolder "$k\reference"

`Restore-Folder.ps1` undoes the protection exactly; KYRON Web then no longer starts.
`..\..\.venv\Scripts\python effective_access.py C:\KYRON_WEB` asks Windows what every local account may do.

If you move `runtime` aside for a test (`tools/m1_acceptance.py`), move `protection` with it, and bring both back
together. In between, `folders accept` is needed for the disposable folder.

## Memory and backups

`python -m webui.maintenance --help` lists the commands. KYRON Web must be stopped.

## What the start check cannot do

- Stop programs that run as you, or administrators. They can change everything, also the check itself.
- Notice a file that was changed while the folder was open. It checks who has access, not what the program code says.
- Notice who has read a file before it was protected.
- Protect a stolen disk. That is what BitLocker is for.
- Check Python itself, Windows, or a folder outside `C:\KYRON_WEB`.

## What the records in `protection` protect against

`folders.sealed` says which data folders you have accepted; `backup-key.sealed` is the key that proves that a backup is
KYRON Web's own. Windows seals both for your account.

| Who | What they can do |
|---|---|
| Another ordinary account | Neither read nor forge them. Deleting them only makes KYRON Web refuse |
| Somebody with only the backup drive | Cannot make or change a backup that is believed. Can delete it, read it (it is not encrypted), or put an older real backup in its place: compare the date in `backup list` |
| A program that runs as you, or an administrator | **Everything.** Windows opens the seals for it, and it can also run `folders accept` |

Without the key no backup can be restored. The key is lost with this computer, or if an administrator resets your Windows
password by force. So use `backup export-key FILE` once and keep the file in a safe place, never beside the backups. On a new
computer: `backup import-key FILE`; the backup itself must first belong to the new account and be closed to others.
