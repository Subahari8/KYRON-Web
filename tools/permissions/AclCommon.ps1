# Shared parts of the folder protection scripts, version 2.2. Windows PowerShell 5.1. Loading this file changes nothing.
#
# How a change is made: the target is opened once and held until the script ends; without that hold nothing happens.
# Every item below is opened relative to the open handle of its own folder, never again by a path from the drive. Its
# identity (volume serial number and file ID) must be the recorded one, and it is checked and changed through that same
# handle. A folder that cannot be held is not changed and not entered. Held folders cannot be renamed, moved or deleted.
#
# What is recorded:  volume serial number, file ID, type, relative path, owner, primary group, access list (DACL) with
#                    its inheritance flags.
# What is restored:  the access list with its inheritance flags. Owner and group are compared, never written.
# Seen, not handled: integrity labels, resource attributes, central policies. An item with one of them is refused.
# Not seen at all:   audit entries (SACL). Reading them needs an administrator privilege. They are never written.
$ErrorActionPreference = 'Stop'

# The ONLY targets these scripts accept: disposable test folders, and KYRON Web's own folder (approved for M3, 2026-12-25).
$AllowedTarget = '^C:\\(ACL_TEST_DISPOSABLE_[0-9a-f]{8}|KYRON_WEB)\z'

$Me = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
$Intended = @('S-1-5-18', 'S-1-5-32-544', $Me)      # SYSTEM, Administrators, the current user
$FullControl = 0x1F01FF
# AI is needed: without this mark on the folder, Windows does not mark the rules of new items below it as inherited.
$StrictDacl = "D:PAI(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;$Me)"

Add-Type -AssemblyName System.Security, System.Web.Extensions
if (-not ('FolderAcl' -as [type])) {
    Add-Type -TypeDefinition @'
using System; using System.Collections.Generic; using System.ComponentModel; using System.Runtime.InteropServices; using System.Security.Principal; using System.Text; using System.Text.RegularExpressions;
public class AclItem { public string Path; public bool IsFolder, IsLink, ReadOnlyFile; public uint Names; public string Volume, Id; public string Sddl; public string Error; }
// Dacl null: only check the identity. OnlyIf: the rules the item must still have.
// One item tried: for each of the 14 rights the status Windows gave on opening (0 = opened), and the rights its rules give.
public class AclTry { public string Path; public int[] Status = new int[14]; public uint Rules; }
public class AclChange { public bool IsFolder; public string Volume, Id, OnlyIf, Dacl, Result; }
public static class FolderAcl {
  // owner 1, group 2, access list 4, integrity label 0x10, resource attributes 0x20, central policy 0x40
  public const uint What = 0x77;
  [StructLayout(LayoutKind.Sequential)] struct INFO { public uint Attr,a,b,c,d,e,f,Volume,SizeH,SizeL,Links,IdH,IdL; }
  [StructLayout(LayoutKind.Sequential)] struct ID { public ulong Volume, A, B; }
  [StructLayout(LayoutKind.Sequential)] struct SA { public IntPtr Sid; public uint Attr; }
  [StructLayout(LayoutKind.Sequential)] struct MAP { public uint R,W,X,A; }
  [StructLayout(LayoutKind.Sequential)] struct USTR { public ushort Len, Max; public IntPtr Buf; }
  [StructLayout(LayoutKind.Sequential)] struct OBJ { public int Len; public IntPtr Root, Name; public uint Attr; public IntPtr Sd, Qos; }
  [StructLayout(LayoutKind.Sequential)] struct IOSB { public IntPtr S, I; }
  [DllImport("ntdll")] static extern int NtOpenFile(out IntPtr h, uint access, ref OBJ o, out IOSB s, uint share, uint options);
  [DllImport("ntdll")] static extern int RtlNtStatusToDosError(int s);
  [DllImport("kernel32",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool MoveFileExW(string from, string to, uint flags);
  [DllImport("advapi32",SetLastError=true)] static extern bool DuplicateToken(IntPtr t, int level, out IntPtr o);
  [DllImport("advapi32",SetLastError=true)] static extern bool AccessCheck(IntPtr sd, IntPtr token, uint wanted, ref MAP map, byte[] privileges, ref int n, out uint granted, out bool ok);
  [DllImport("kernel32")] static extern bool CloseHandle(IntPtr h);
  [DllImport("kernel32",SetLastError=true)] static extern bool GetFileInformationByHandle(IntPtr h, out INFO i);
  [DllImport("kernel32",SetLastError=true)] static extern bool GetFileInformationByHandleEx(IntPtr h, int kind, out ID i, int n);
  [DllImport("kernel32",SetLastError=true)] static extern bool GetFileInformationByHandleEx(IntPtr h, int kind, IntPtr b, int n);
  [DllImport("kernel32",CharSet=CharSet.Unicode,SetLastError=true)] static extern uint GetFinalPathNameByHandleW(IntPtr h, StringBuilder b, uint n, uint f);
  [DllImport("advapi32",SetLastError=true)] static extern bool GetKernelObjectSecurity(IntPtr h, uint what, byte[] sd, uint n, out uint need);
  [DllImport("advapi32",SetLastError=true)] static extern bool SetKernelObjectSecurity(IntPtr h, uint what, IntPtr sd);
  [DllImport("advapi32",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool ConvertSecurityDescriptorToStringSecurityDescriptorW(byte[] sd, uint rev, uint what, out IntPtr text, IntPtr len);
  [DllImport("advapi32",CharSet=CharSet.Unicode,SetLastError=true,EntryPoint="ConvertSecurityDescriptorToStringSecurityDescriptorW")] static extern bool ToText(IntPtr sd, uint rev, uint what, out IntPtr text, IntPtr len);
  [DllImport("advapi32",CharSet=CharSet.Unicode,SetLastError=true)] static extern bool ConvertStringSecurityDescriptorToSecurityDescriptorW(string text, uint rev, out IntPtr sd, IntPtr len);
  [DllImport("advapi32",SetLastError=true)] static extern bool GetSecurityDescriptorDacl(IntPtr sd, out bool present, out IntPtr dacl, out bool def);
  [DllImport("advapi32",SetLastError=true)] static extern bool CreatePrivateObjectSecurityEx(byte[] parent, IntPtr creator, out IntPtr sd, IntPtr type, bool folder, uint flags, IntPtr token, ref MAP map);
  [DllImport("advapi32",SetLastError=true)] static extern bool DestroyPrivateObjectSecurity(ref IntPtr sd);
  [DllImport("advapi32",SetLastError=true)] static extern bool OpenProcessToken(IntPtr p, uint a, out IntPtr t);
  [DllImport("advapi32",SetLastError=true)] static extern bool CreateRestrictedToken(IntPtr t, uint f, uint n, SA[] d, uint pn, IntPtr p, uint rn, IntPtr r, out IntPtr o);
  [DllImport("advapi32",SetLastError=true)] static extern bool ImpersonateLoggedOnUser(IntPtr t);
  [DllImport("advapi32",SetLastError=true)] static extern bool RevertToSelf();
  [DllImport("kernel32")] static extern IntPtr GetCurrentProcess();
  [DllImport("kernel32")] static extern IntPtr LocalFree(IntPtr p);
  static readonly IntPtr None = IntPtr.Zero;
  // list, read attributes, read permissions, wait
  const uint Folder = 0x120081, Item = 0x20080, Change = 0x40000, ShareNoDelete = 3, ShareAll = 7;

  // Opens the item itself, never a link's target, with exactly these rights. With a parent handle, name is one plain name
  // below that open folder. Returns the NT status, 0 for success.
  static int Open(IntPtr parent, string name, uint access, uint share, out IntPtr h) {
    var s = parent == None ? @"\??\" + name : name; IntPtr b = Marshal.StringToHGlobalUni(s), n = Marshal.AllocHGlobal(Marshal.SizeOf(typeof(USTR)));
    try { Marshal.StructureToPtr(new USTR { Len = (ushort)(s.Length * 2), Max = (ushort)(s.Length * 2 + 2), Buf = b }, n, false);
      var o = new OBJ { Len = Marshal.SizeOf(typeof(OBJ)), Root = parent, Name = n, Attr = 0x40 }; IOSB i; uint options = 0x204000u | ((access & 0x100000) != 0 ? 0x20u : 0u);
      int r = NtOpenFile(out h, access, ref o, out i, share, options); if (r != 0) h = None; return r;
    } finally { Marshal.FreeHGlobal(n); Marshal.FreeHGlobal(b); } }
  public static int Win32(int status) { return RtlNtStatusToDosError(status); }
  public static string Text(int status) { int e = Win32(status); return "Windows error " + e + ", status 0x" + status.ToString("X8") + ", " + new Win32Exception(e).Message; }

  static void Fill(IntPtr h, AclItem r) {
    INFO i; ID d; if (!GetFileInformationByHandle(h, out i) || !GetFileInformationByHandleEx(h, 18, out d, 24)) { r.Error = new Win32Exception().Message; return; }
    r.IsFolder = (i.Attr & 0x10) != 0; r.IsLink = (i.Attr & 0x400) != 0; r.ReadOnlyFile = !r.IsFolder && (i.Attr & 1) != 0; r.Names = i.Links; r.Volume = d.Volume.ToString("x16"); r.Id = d.B.ToString("x16") + d.A.ToString("x16");
    uint need; GetKernelObjectSecurity(h, What, null, 0, out need); var sd = new byte[need]; if (!GetKernelObjectSecurity(h, What, sd, need, out need)) { r.Error = new Win32Exception().Message; return; }
    IntPtr t; if (!ConvertSecurityDescriptorToStringSecurityDescriptorW(sd, 1, What, out t, None)) { r.Error = new Win32Exception().Message; return; }
    r.Sddl = Marshal.PtrToStringUni(t); LocalFree(t); }
  // Reads one item by its path. For information only; nothing is ever changed on the strength of it.
  public static AclItem Look(string p) { var r = new AclItem { Path = p }; IntPtr h; int e = Open(None, p, Item, ShareAll, out h); if (e != 0) { r.Error = Text(e); return r; } try { Fill(h, r); return r; } finally { CloseHandle(h); } }

  // Names in an open folder, read through its handle; the value tells whether it is a real folder.
  static List<KeyValuePair<string, bool>> Children(IntPtr folder, out string error) {
    error = null; var all = new List<KeyValuePair<string, bool>>(); int size = 65536; IntPtr b = Marshal.AllocHGlobal(size);
    try { int kind = 15; while (GetFileInformationByHandleEx(folder, kind, b, size)) { kind = 14; long at = b.ToInt64(); while (true) { var p = new IntPtr(at); int next = Marshal.ReadInt32(p, 0); uint attr = (uint)Marshal.ReadInt32(p, 56); int len = Marshal.ReadInt32(p, 60); var name = Marshal.PtrToStringUni(new IntPtr(at + 68), len / 2); if (name != "." && name != "..") all.Add(new KeyValuePair<string, bool>(name, (attr & 0x10) != 0 && (attr & 0x400) == 0)); if (next == 0) break; at += next; } }
      int e = Marshal.GetLastWin32Error(); if (e != 18) error = "cannot be listed: Windows error " + e + ", " + new Win32Exception(e).Message;
    } finally { Marshal.FreeHGlobal(b); } all.Sort((x, y) => StringComparer.OrdinalIgnoreCase.Compare(x.Key, y.Key)); return all; }

  // -- the hold on the target -------------------------------------------------------------------------------------
  static IntPtr target = None; static string targetPath;
  // Opens the target and holds it until the program ends. Any failure is an Error, and then nothing is held.
  public static AclItem Take(string path) {
    var r = new AclItem { Path = path }; if (target != None) { r.Error = "a target is already held"; return r; } IntPtr h; int e = Open(None, path, Folder, ShareNoDelete, out h); if (e != 0) { r.Error = "cannot be held: " + Text(e); return r; }
    Fill(h, r); var b = new StringBuilder(32768); uint n = GetFinalPathNameByHandleW(h, b, 32768, 0);
    if (r.Error == null && !r.IsFolder) r.Error = "not a folder"; else if (r.Error == null && r.IsLink) r.Error = "a link or junction"; else if (r.Error == null && (n == 0 || b.ToString() != @"\\?\" + path)) r.Error = "its real path is another one: " + b;
    if (r.Error != null) { CloseHandle(h); return r; } target = h; targetPath = path; return r; }

  // Lets go of the target, for the one right (delete) that the hold itself blocks. Take must follow.
  public static void Release() { if (target != None) CloseHandle(target); target = None; targetPath = null; }
  // Gives a finished file its name in one step, replacing an older one.
  public static void Rename(string from, string to, bool replace) { if (!MoveFileExW(from, to, replace ? 9u : 8u)) throw new Win32Exception(); }

  // -- reading everything -----------------------------------------------------------------------------------------
  // The folder and everything below it, parents first; links are listed and never entered. Uses the hold if there is one.
  public static List<AclItem> Scan(string root) {
    var all = new List<AclItem>(); var i = new AclItem { Path = root }; all.Add(i); IntPtr h = target; bool own = !(target != None && targetPath == root);
    if (own) { int e = Open(None, root, Folder, ShareNoDelete, out h); if (e != 0) { i.Error = "cannot be held: " + Text(e); return all; } }
    try { Fill(h, i); if (i.Error == null && i.IsFolder && !i.IsLink) Below(h, i, all); return all; } finally { if (own) CloseHandle(h); } }
  static void Below(IntPtr folder, AclItem at, List<AclItem> all) {
    string le; var names = Children(folder, out le); if (le != null) { at.Error = le; return; }
    foreach (var c in names) { var i = new AclItem { Path = at.Path + @"\" + c.Key }; all.Add(i); IntPtr h; int e = Open(folder, c.Key, c.Value ? Folder : Item, c.Value ? ShareNoDelete : ShareAll, out h);
      if (e != 0) { if (c.Value) { IntPtr h2; if (Open(folder, c.Key, Item, ShareAll, out h2) == 0) { Fill(h2, i); CloseHandle(h2); } } i.Error = "cannot be " + (c.Value ? "held" : "opened") + ": " + Text(e); continue; }
      try { Fill(h, i); if (i.Error == null && i.IsFolder && !i.IsLink) { if (c.Value) Below(h, i, all); else i.Error = "it changed while it was read"; } } finally { CloseHandle(h); } } }

  // -- changing ---------------------------------------------------------------------------------------------------
  public static readonly List<string> Unplanned = new List<string>(); // items met that are not in the plan; never opened for change, never entered
  // Changes the planned items of the held target, parents first. stopAtFirst: end at the first failure or unplanned item.
  // Every planned item gets Result "written", "already right", "checked" or the failure. Returns the number of failures.
  public static int Apply(string path, Dictionary<string, AclChange> plan, bool stopAtFirst) {
    if (target == None || targetPath != path) throw new InvalidOperationException("the target is not held"); Unplanned.Clear(); int failures = 0; IntPtr h; int e = Open(target, "", Folder | Change, ShareNoDelete, out h); // the same open folder again, with the right to change it
    if (e != 0) { AclChange c; if (plan.TryGetValue(path, out c)) c.Result = "cannot be opened for the change: " + Text(e); failures++; } else try { Go(h, path, true, plan, stopAtFirst, ref failures); } finally { CloseHandle(h); }
    foreach (var c in plan.Values) if (c.Result == null) { c.Result = "not reached or missing"; failures++; } return failures; }
  static void Go(IntPtr h, string p, bool folder, Dictionary<string, AclChange> plan, bool stop, ref int failures) {
    var c = plan[p]; var i = new AclItem { Path = p }; Fill(h, i); string bad = i.Error;
    if (bad == null) { if (i.IsLink) bad = "a link or junction"; else if (c.IsFolder != i.IsFolder || i.IsFolder != folder) bad = "a file where a folder should be, or the reverse"; else if (c.Volume != i.Volume || c.Id != i.Id) bad = "REPLACED: another item has its name now"; else if (!i.IsFolder && i.Names != 1) bad = "a hard link: the same file exists under " + i.Names + " names"; else if (c.OnlyIf != null && c.OnlyIf != i.Sddl) bad = "its rules have changed since they were checked"; }
    if (bad == null) { if (c.Dacl == null) c.Result = "checked"; else { var wanted = Dacl(c.Dacl); if (Dacl(i.Sddl) == wanted) c.Result = "already right"; else { bad = Write(h, c.Dacl); if (bad == null) { var n = new AclItem(); Fill(h, n); if (n.Error != null || Dacl(n.Sddl) != wanted) bad = "Windows stored other rules: " + n.Sddl + n.Error; else c.Result = "written"; } } } }
    if (bad != null) { c.Result = bad; failures++; return; } if (!i.IsFolder) return;
    string le; var names = Children(h, out le); if (le != null) { c.Result = le; failures++; return; }
    foreach (var n in names) { if (stop && failures > 0) return; var q = p + @"\" + n.Key; AclChange d; if (!plan.TryGetValue(q, out d)) { Unplanned.Add(q); if (stop) failures++; continue; }
      IntPtr k; int e = Open(h, n.Key, (n.Value ? Folder : Item) | (d.Dacl == null ? 0u : Change), n.Value ? ShareNoDelete : ShareAll, out k); if (e != 0) { d.Result = (n.Value ? "the folder cannot be held: " : "cannot be opened: ") + Text(e); failures++; continue; }
      try { Go(k, q, n.Value, plan, stop, ref failures); } finally { CloseHandle(k); } } }

  // Writes one complete access list through an open handle. An empty or missing list is never written.
  static string Write(IntPtr h, string dacl) {
    var text = Regex.Replace(dacl, "^D:([A-Z]*)", m => "D:" + (m.Groups[1].Value.Contains("AI") && !m.Groups[1].Value.Contains("AR") ? "AR" : "") + m.Groups[1].Value); // AR lets Windows keep the AI mark
    if (!text.Contains("(")) return "refused to write an empty access list"; IntPtr sd; if (!ConvertStringSecurityDescriptorToSecurityDescriptorW(text, 1, out sd, None)) return "malformed rules: " + new Win32Exception().Message;
    try { bool present, def; IntPtr list; if (!GetSecurityDescriptorDacl(sd, out present, out list, out def) || !present || list == None) return "refused to write a missing access list"; return SetKernelObjectSecurity(h, 4, sd) ? null : new Win32Exception().Message; } finally { LocalFree(sd); } }

  // -- rules as text ----------------------------------------------------------------------------------------------
  // The rules Windows itself computes for a new item below a parent with these rules.
  public static string Inherited(string parentSddl, bool folder) {
    IntPtr token = None, sd = None; try { OpenProcessToken(GetCurrentProcess(), 8, out token);
      var raw = new System.Security.AccessControl.RawSecurityDescriptor(parentSddl); var b = new byte[raw.BinaryLength]; raw.GetBinaryForm(b, 0); var m = new MAP { R = 0x120089, W = 0x120116, X = 0x1200A0, A = 0x1F01FF };
      if (!CreatePrivateObjectSecurityEx(b, None, out sd, None, folder, 1, token, ref m)) throw new Win32Exception();
      IntPtr t; if (!ToText(sd, 1, 4, out t, None)) throw new Win32Exception(); var s = Marshal.PtrToStringUni(t); LocalFree(t); return s;
    } finally { if (sd != None) DestroyPrivateObjectSecurity(ref sd); if (token != None) CloseHandle(token); } }
  // Reads a security text and writes it again as Windows does; an exception if it is malformed.
  public static string Normal(string sddl, uint what) { IntPtr p; if (!ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, out p, None)) throw new Win32Exception(); try { IntPtr t; if (!ToText(p, 1, what, out t, None)) throw new Win32Exception(); var s = Marshal.PtrToStringUni(t); LocalFree(t); return s; } finally { LocalFree(p); } }
  // The access list part of a security text, with the protection and inheritance marks.
  public static string Dacl(string sddl) { var m = Regex.Match(sddl ?? "", @"D:([A-Z_]*)((?:\([^)]*\))*)"); if (!m.Success) return null; var f = m.Groups[1].Value; return "D:" + (f.Contains("P") ? "P" : "") + (f.Contains("AI") ? "AI" : "") + (f.Contains("NO_ACCESS_CONTROL") ? "NULL" : "") + m.Groups[2].Value; }

  // -- trying to open ---------------------------------------------------------------------------------------------
  // A stand-in for an ordinary account: this process's own token, in which its account and the administrators only count
  // for refusals, and without privileges. Users, Authenticated Users, Everyone and INTERACTIVE still count.
  static IntPtr stranger = None;
  static IntPtr Stranger() { if (stranger != None) return stranger; IntPtr t; if (!OpenProcessToken(GetCurrentProcess(), 0xF01FF, out t)) throw new Win32Exception(); var l = new List<SA>();
    foreach (var s in new[] { WindowsIdentity.GetCurrent().User.Value, "S-1-5-32-544", "S-1-5-114" }) { var x = new SecurityIdentifier(s); var b = new byte[x.BinaryLength]; x.GetBinaryForm(b, 0); var q = Marshal.AllocHGlobal(b.Length); Marshal.Copy(b, 0, q, b.Length); l.Add(new SA { Sid = q }); }
    if (!CreateRestrictedToken(t, 1, (uint)l.Count, l.ToArray(), 0, None, 0, None, out stranger)) throw new Win32Exception(); CloseHandle(t); return stranger; }
  // The 14 single rights that together are Full Control (0x1F01FF) for files and folders.
  static readonly uint[] Bits = { 1, 2, 4, 8, 0x10, 0x20, 0x40, 0x80, 0x100, 0x10000, 0x20000, 0x40000, 0x80000, 0x100000 };
  public static readonly string[] Rights = { "read/list", "write/add file", "append/add folder", "read extended attributes", "write extended attributes", "execute/pass through", "delete children", "read attributes", "write attributes", "delete", "read permissions", "change permissions", "take ownership", "synchronize" };
  // Opens every item with each single right in turn and closes it again: Windows decides, nothing is changed. The status is kept
  // as it is. This does not carry out a deletion, a rename or a change of owner.
  public static List<AclTry> Try(IEnumerable<string> paths, bool asStranger) {
    var r = new List<AclTry>(); if (asStranger && !ImpersonateLoggedOnUser(Stranger())) throw new Win32Exception();
    try { foreach (var p in paths) { var t = new AclTry { Path = p }; for (int i = 0; i < Bits.Length; i++) for (int again = 0; ; again++) { IntPtr h; t.Status[i] = Open(None, p, Bits[i], ShareAll, out h); if (t.Status[i] == 0) CloseHandle(h);
          if (t.Status[i] != Sharing || again == 3) break; System.Threading.Thread.Sleep(20); } r.Add(t); } }
    finally { if (asStranger) RevertToSelf(); } return r; }
  public const int Denied = unchecked((int)0xC0000022), Sharing = unchecked((int)0xC0000043);
  // The rights Windows calculates from these rules for this process's account or the stand-in. A calculation, not an attempt:
  // rights that come from the folder above are not in it.
  static IntPtr[] asking = new IntPtr[2]; static readonly Dictionary<string, uint>[] known = { new Dictionary<string, uint>(), new Dictionary<string, uint>() };
  public static uint FromRules(string sddl, bool asStranger) {
    int w = asStranger ? 1 : 0; uint g; if (string.IsNullOrEmpty(sddl)) return 0; if (known[w].TryGetValue(sddl, out g)) return g;
    if (asking[w] == None) { IntPtr t; if (asStranger) t = Stranger(); else if (!OpenProcessToken(GetCurrentProcess(), 0xA, out t)) throw new Win32Exception(); if (!DuplicateToken(t, 2, out asking[w])) throw new Win32Exception(); }
    IntPtr sd; if (!ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, out sd, None)) throw new Win32Exception();
    try { var m = new MAP { R = 0x120089, W = 0x120116, X = 0x1200A0, A = 0x1F01FF }; var b = new byte[1024]; int n = b.Length; bool ok; if (!AccessCheck(sd, asking[w], 0x02000000, ref m, b, ref n, out g, out ok)) throw new Win32Exception(); if (!ok) g = 0; } finally { LocalFree(sd); }
    known[w][sddl] = g; return g; }
}
'@
}

# Names are compared character by character. PowerShell's own tables and -ceq follow language rules and would treat two names as
# equal that differ only in an invisible character.
function New-Map { New-Object Collections.Hashtable ([StringComparer]::Ordinal) }
function Test-Same([string]$A, [string]$B) { [string]::Equals($A, $B) }

function Stop-Refused([string]$Text) { throw "REFUSED: $Text" }

function Resolve-Target([string]$Target) {
    # Accepts exactly one plainly written, existing, designated folder and holds it. No hold, no work: there is no other way on.
    if ([string]::IsNullOrWhiteSpace($Target)) { Stop-Refused 'no target given' }
    if ($Target -match '[\x00-\x1f]' -or $Target -cnotmatch $AllowedTarget) { Stop-Refused "not a designated folder: $Target" }     # nothing has been opened yet
    $item = [FolderAcl]::Take($Target)     # identity, type and real path are all read through the held handle
    if ($item.Error) { Stop-Refused "$Target : $($item.Error)" }
    [pscustomobject]@{ Path = $Target; Volume = $item.Volume; Id = $item.Id }
}

function Read-Rules([string]$Sddl) {
    $sd = New-Object Security.AccessControl.RawSecurityDescriptor($Sddl)
    [pscustomobject]@{ Owner = "$($sd.Owner)"; Dacl = $sd.DiscretionaryAcl; Cut = [bool]($sd.ControlFlags -band 'DiscretionaryAclProtected') }
}
function Get-InheritedPart([string]$Sddl) { -join ([regex]::Matches([FolderAcl]::Dacl($Sddl), '\([^;]*;[A-Z]*ID;[^)]*\)') | ForEach-Object { $_.Value }) }
function Get-Expected([string]$ParentSddl, [bool]$Folder) { [FolderAcl]::Inherited(($ParentSddl -replace 'S:.*$', ''), $Folder) }
function Test-Special([string]$Sddl) { $Sddl -match 'S:' }

function Find-Problems($Items, [ValidateSet('original', 'protected')][string]$Expect) {
    # 'original': only inherited, current rules, nothing special. 'protected': exactly the intended rules, everywhere.
    $problems = New-Object Collections.Generic.List[object]; $rules = New-Map; $cache = New-Map; $seen = New-Object 'Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
    $root = $Items[0].Path
    foreach ($i in $Items) {
        $add = { param($kind, $text) $problems.Add([pscustomobject]@{ Path = $i.Path; Kind = $kind; Problem = $text }) }
        if (-not $seen.Add($i.Path)) { & $add 'unsupported' 'two names that differ only in upper and lower case' }
        if ($i.Error) { & $add 'unreadable' $i.Error }
        if (-not $i.Sddl) { continue }
        $rules[$i.Path] = $i.Sddl
        if ($i.IsLink) { & $add 'link' 'a link or junction' }
        if (-not $i.IsFolder -and $i.Names -ne 1) { & $add 'hard link' "the same file exists under $($i.Names) names; a change would reach the others too" }
        if ($i.Volume -ne $Items[0].Volume) { & $add 'unsupported' 'on another volume' }
        if (Test-Special $i.Sddl) { & $add 'unsupported' 'an integrity label, resource attribute or central policy' }
        $r = Read-Rules $i.Sddl
        if ($r.Owner -ne $Me) { & $add 'owner' "owned by another account: $($r.Owner)" }
        if ($null -eq $r.Dacl) { & $add 'unsupported' 'no access list at all: everybody has full access'; continue }
        if ($r.Dacl.Count -eq 0) { & $add 'empty' 'an empty access list: nobody has access'; continue }
        $isRoot = Test-Same $i.Path $root
        if ($Expect -eq 'protected' -and $isRoot) {
            if (-not $r.Cut) { & $add 'inheritance' 'still inherits from outside' }
            $wrong = @($r.Dacl | Where-Object { "$($_.AceType)" -ne 'AccessAllowed' -or $_.AccessMask -ne $FullControl -or $_.SecurityIdentifier.Value -notin $Intended -or "$($_.AceFlags)" -ne 'ObjectInherit, ContainerInherit' })
            if ($wrong.Count -or $r.Dacl.Count -ne 3 -or @($r.Dacl | ForEach-Object { $_.SecurityIdentifier.Value } | Sort-Object -Unique).Count -ne 3) { & $add 'rules' "not exactly the intended rules: $($i.Sddl)" }
            continue
        }
        if ($r.Cut) { & $add 'explicit' 'does not inherit' }
        foreach ($a in $r.Dacl) { if (-not $a.IsInherited) { & $add 'explicit' "own rule: $($a.AceType) for $(if ($a -is [Security.AccessControl.KnownAce]) { $a.SecurityIdentifier.Value } else { 'an unknown rule type' })" } }
        $parent = if ($isRoot) { [FolderAcl]::Look('C:\').Sddl } else { $rules[$i.Path.Substring(0, $i.Path.LastIndexOf('\'))] }
        if ($parent) {
            $key = "$($i.IsFolder)$parent"; if (-not $cache.ContainsKey($key)) { $cache[$key] = Get-InheritedPart (Get-Expected $parent $i.IsFolder) }
            if (-not $r.Cut -and (Get-InheritedPart $i.Sddl) -cne $cache[$key]) { & $add 'outdated' 'its inherited rules are not those of its folder (moved here from elsewhere?)' }
        }
    }
    , $problems
}

function Write-Problems($Problems, [int]$Most = 50) {
    $Problems | Select-Object -First $Most | ForEach-Object { Write-Output ("  [{0}] {1}`n        {2}" -f $_.Kind, $_.Path, $_.Problem) }
    if ($Problems.Count -gt $Most) { Write-Output "  ... and $($Problems.Count - $Most) more" }
}

function Test-OpenAccess($Items, $Target) {
    # Opens every item with each of the 14 single rights that make up Full Control, once as you and once with a token that has
    # only the groups of an ordinary signed-in account. Each attempt is one of three things:
    #   granted       Windows opened the item
    #   refused       Windows answered "access denied" (status 0xC0000022)
    #   inconclusive  anything else, for example a sharing violation (error 32): it says nothing about the right
    # What the rules would give is calculated as well and shown beside inconclusive results, but it never replaces an attempt.
    # Nothing here carries out what the rights allow, or shows a real sign-in as Codex, Guest, SYSTEM or an administrator.
    $r = [pscustomobject]@{ Wrong = (New-Object Collections.Generic.List[object]); Unsure = (New-Object Collections.Generic.List[object]); ReadOnly = 0; Granted = 0; Refused = 0 }
    $c = [FolderAcl]::Try([string[]]@("$env:SystemRoot\win.ini"), $true)[0]
    if ($c.Status[0] -ne 0 -or $c.Status[1] -ne [FolderAcl]::Denied) { throw 'the access test itself does not work here' }
    $top = $Target.Path; $by = New-Map; foreach ($i in $Items) { $by[$i.Path] = $i }; $rest = [string[]]@($Items | ForEach-Object { $_.Path } | Where-Object { -not (Test-Same $_ $top) }); $bits = 1, 2, 4, 8, 0x10, 0x20, 0x40, 0x80, 0x100, 0x10000, 0x20000, 0x40000, 0x80000, 0x100000
    # The hold on the folder itself blocks "delete" for everybody. All changes are finished here, so it is let go for this moment.
    [FolderAcl]::Release(); $tries = @{ $true = @([FolderAcl]::Try([string[]]@($top), $true)); $false = @([FolderAcl]::Try([string[]]@($top), $false)) }
    $again = [FolderAcl]::Take($top); if ($again.Error -or $again.Id -cne $Target.Id -or $again.Volume -cne $Target.Volume) { throw "the folder could not be held again for the check: $($again.Error)" }
    foreach ($other in $true, $false) {
        foreach ($t in @($tries[$other]) + @([FolderAcl]::Try($rest, $other))) {
            $i = $by[$t.Path]; $given = [FolderAcl]::FromRules($i.Sddl, $other); $wrong = @(); $unsure = @()
            for ($n = 0; $n -lt 14; $n++) {
                $name = [FolderAcl]::Rights[$n]; $s = $t.Status[$n]; $calc = [bool]($given -band $bits[$n])
                if ($s -eq 0) { $r.Granted++; if ($other -and -not ($name -ceq 'read attributes' -and (Test-Same $t.Path $top))) { $wrong += $name } }     # whoever may list C:\ sees the folder's own name and dates
                elseif ($s -eq [FolderAcl]::Denied) { $r.Refused++; if ($other) { if ($calc) { $wrong += "$name (refused now, but its rules allow it)" } } elseif ($i.ReadOnlyFile -and $n -in 1, 2 -and $calc) { $r.ReadOnly++ } else { $wrong += $name } }     # a read-only mark refuses writing to everybody
                else { $unsure += "$name [error $([FolderAcl]::Win32($s)), status 0x$($s.ToString('X8')); its rules would $(if ($calc) { 'allow' } else { 'refuse' }) it]" }
            }
            $who = if ($other) { 'the ordinary-account token got' } else { 'you were refused' }
            if ($wrong.Count) { $r.Wrong.Add([pscustomobject]@{ Path = $t.Path; Kind = 'ACCESS'; Problem = "${who}: $($wrong -join ', ')" }) }
            if ($unsure.Count) { $r.Unsure.Add([pscustomobject]@{ Path = $t.Path; Kind = 'NOT CONFIRMED'; Problem = "$(if ($other) { 'ordinary-account token' } else { 'you' }): $($unsure -join ', ')" }) }
        }
    }
    $r
}
function Write-Access($Access) {
    "Opening attempts: $($Access.Granted) granted, $($Access.Refused) refused ($($Access.ReadOnly) of these only because of a read-only mark), $(($Access.Unsure | ForEach-Object { [regex]::Matches($_.Problem, '\[error').Count } | Measure-Object -Sum).Sum + 0) inconclusive"
    Write-Problems $Access.Wrong; Write-Problems $Access.Unsure
}

function New-Plan { New-Object 'Collections.Generic.Dictionary[string,AclChange]' ([StringComparer]::Ordinal) }
function Add-Change($Plan, [string]$Path, [bool]$Folder, [string]$Volume, [string]$Id, $Dacl, $OnlyIf) {
    if (-not $Volume -or -not $Id) { throw "no identity for $Path" }
    $c = New-Object AclChange; $c.IsFolder = $Folder; $c.Volume = $Volume; $c.Id = $Id
    if ($null -ne $Dacl) { $c.Dacl = $Dacl }; if ($null -ne $OnlyIf) { $c.OnlyIf = $OnlyIf }; $Plan.Add($Path, $c)
}

function New-InheritPlan($Items, $Problems, [string[]]$May, [string]$Root) {
    # Gives items whose only fault is of an allowed kind the rules of their folder. Everything else, and all below it, is left alone.
    $kinds = New-Map; foreach ($p in $Problems) { if (-not $kinds.ContainsKey($p.Path)) { $kinds[$p.Path] = @() }; $kinds[$p.Path] += $p.Kind }
    $plan = New-Plan; $new = New-Map; $blocked = New-Map; $changes = 0
    foreach ($i in $Items) {     # parents first, so the parent's coming rules are known
        $parent = if (Test-Same $i.Path $Root) { '' } else { $i.Path.Substring(0, $i.Path.LastIndexOf('\')) }
        $new[$i.Path] = $i.Sddl
        $foreign = $kinds.ContainsKey($i.Path) -and @($kinds[$i.Path] | Where-Object { $_ -notin $May }).Count
        if ($blocked.ContainsKey($parent) -or $foreign) { $blocked[$i.Path] = 1; continue }
        $dacl = if ($parent) { Get-Expected $new[$parent] $i.IsFolder }
        if ($parent -and [FolderAcl]::Dacl($i.Sddl) -cne [FolderAcl]::Dacl($dacl)) { Add-Change $plan $i.Path $i.IsFolder $i.Volume $i.Id $dacl $i.Sddl; $new[$i.Path] = $dacl; $changes++ }
        else { Add-Change $plan $i.Path $i.IsFolder $i.Volume $i.Id $null $i.Sddl }     # on the way: only its identity and rules are checked
    }
    [pscustomobject]@{ Plan = $plan; Changes = $changes }
}

# -- sealed files --------------------------------------------------------------------------------------------------
# One file: name of its kind, content, checksum, seal. The checksum notices accidental damage. The seal is made with a key
# that Windows keeps for this account (DPAPI): another ordinary account can neither make nor change one. It does NOT protect
# against programs running as this user.
function Get-Sha([string]$Text) { $h = [Security.Cryptography.SHA256]::Create(); try { [BitConverter]::ToString($h.ComputeHash([Text.Encoding]::UTF8.GetBytes($Text))).Replace('-', '').ToLower() } finally { $h.Dispose() } }
function Write-Sealed([string]$File, [string]$Kind, [string]$Json) {
    # Written and flushed under a temporary name, then given its name in one step: an interrupted file is never a valid one.
    $sha = Get-Sha $Json; $seal = [Convert]::ToBase64String([Security.Cryptography.ProtectedData]::Protect([Text.Encoding]::ASCII.GetBytes($sha), [Text.Encoding]::ASCII.GetBytes($Kind), 'CurrentUser'))
    $tmp = "$File.$([Guid]::NewGuid().ToString('N').Substring(0, 8)).incomplete"; $b = [Text.Encoding]::UTF8.GetBytes("$Kind`n$Json`n$sha`n$seal`n")
    $f = New-Object IO.FileStream($tmp, 'CreateNew', 'Write', 'None'); try { $f.Write($b, 0, $b.Length); $f.Flush($true) } finally { $f.Dispose() }
    [FolderAcl]::Rename($tmp, $File, ($Kind -cne $RecordKind))     # a record never replaces another file
    $sha
}
function Read-Sealed([string]$File, [string]$Kind) {
    if (-not [IO.File]::Exists($File)) { Stop-Refused "missing: $File" }
    $p = [IO.File]::ReadAllText($File).Split("`n")
    if ($p.Count -ne 5 -or $p[4] -cne '' -or $p[0] -cne $Kind) { Stop-Refused "incomplete, or not a file of this kind and version: $File" }
    if ((Get-Sha $p[1]) -cne $p[2]) { Stop-Refused "damaged, the checksum does not fit: $File" }
    try { $sealed = [Text.Encoding]::ASCII.GetString([Security.Cryptography.ProtectedData]::Unprotect([Convert]::FromBase64String($p[3]), [Text.Encoding]::ASCII.GetBytes($Kind), 'CurrentUser')) } catch { Stop-Refused "its seal was not made by this Windows account: $File" }
    if ($sealed -cne $p[2]) { Stop-Refused "changed after it was sealed: $File" }
    [pscustomobject]@{ Json = $p[1]; Sha = $p[2] }
}
function Read-Json([string]$Text) { $j = New-Object Web.Script.Serialization.JavaScriptSerializer; $j.MaxJsonLength = [int]::MaxValue; try { $d = $j.DeserializeObject($Text) } catch { Stop-Refused 'the content is not readable' }; , $d }
function Test-Keys($Object, [string]$Names) { $Object -is [Collections.Generic.Dictionary[string, object]] -and (@($Object.Keys | Sort-Object) -join ',') -ceq $Names }
$RecordKind = 'folder-permissions record 4'; $LedgerKind = 'folder-permissions ledger 4'; $AnchorKind = 'folder-permissions reference 4'

# -- the ledger and its reference -----------------------------------------------------------------------------------
# The ledger, beside the records, says which record of a target is valid. States of a record: open (its change may have been made
# and not been undone), closed (undone exactly), ended (the originals are back, other items follow their folder), superseded (a
# newer record of the untouched folder replaced it). Only the newest open record is accepted without asking.
# The reference lies in a second folder. It holds the number and the checksum of the newest ledger, and the number only grows.
# A ledger put back from a copy does not fit it any more. What this does and does not give:
#   noticed      older, exchanged, deleted or damaged ledgers and records, as long as the reference is not put back as well
#   not noticed  ledger AND reference put back together, and anything done on purpose by a program running as this user, who can
#                write both. Only a reference that this account cannot write (kept by an administrator) would change that.
function Resolve-Storage([string]$Folder, [string]$What, $Target) {
    if ([string]::IsNullOrWhiteSpace($Folder)) { Stop-Refused "no $What folder given" }
    $f = [IO.Path]::GetFullPath($Folder).TrimEnd('\'); if (-not [IO.Directory]::Exists($f)) { Stop-Refused "the $What folder does not exist: $f" }
    if ("$f\".StartsWith("$($Target.Path)\", 'OrdinalIgnoreCase')) { Stop-Refused "the $What folder must lie outside the target" }
    $a = New-Object IO.DirectoryInfo($f); while ($a) { if ($a.Attributes -band [IO.FileAttributes]::ReparsePoint) { Stop-Refused "the $What folder is reached through a link: $($a.FullName)" }; $a = $a.Parent }
    $i = [FolderAcl]::Look($f); if ($i.Error -or $i.Id -ceq $Target.Id) { Stop-Refused "the $What folder cannot be used: $($i.Error)" }
    $r = Read-Rules $i.Sddl; $others = @(if ($null -eq $r.Dacl) { 'everybody' } else { $r.Dacl | Where-Object { "$($_.AceType)" -like 'AccessAllowed*' -and $_.SecurityIdentifier.Value -notin $Intended -and ($_.AccessMask -band 0x500D0156) } | ForEach-Object { $_.SecurityIdentifier.Value } })
    if ($others.Count -or $r.Owner -notin $Intended) { Stop-Refused "the $What folder can be changed by others ($(($others + $r.Owner | Where-Object { $_ -notin $Intended } | Sort-Object -Unique) -join ', ')): $f" }
    $f
}
function Open-Ledger($Target, [string]$RecordFolder, [string]$ReferenceFolder, [switch]$ReadOnly) {
    $real = Resolve-Storage $RecordFolder 'record' $Target; $ref = Resolve-Storage $ReferenceFolder 'reference' $Target
    if ("$real\".StartsWith("$ref\", 'OrdinalIgnoreCase') -or "$ref\".StartsWith("$real\", 'OrdinalIgnoreCase')) { Stop-Refused 'the record folder and the reference folder must be apart from each other' }
    # one script at a time per target, whatever folders are given; Windows lets go of it when the program ends, however it ends
    try { $m = New-Object Threading.Mutex($false, "Global\FolderPermissions_$($Target.Volume)_$($Target.Id)"); $mine = try { $m.WaitOne(0) } catch [Threading.AbandonedMutexException] { $true } } catch { $mine = $false }
    if (-not $mine) { Stop-Refused 'another of these scripts is working on this folder' }
    $leaf = Split-Path $Target.Path -Leaf; $name = "${leaf}_$($Target.Id.Substring(16))"
    $l = [pscustomobject]@{ File = "$real\$name.ledger"; Reference = "$ref\$name.reference"; Folder = $real; Lock = $m; Entries = @(); Sequence = 0; Sha = ''; Problem = $null; Unsettled = $false }
    $hasL = [IO.File]::Exists($l.File); $hasR = [IO.File]::Exists($l.Reference)
    try {
        if ($hasR) { $a = Read-ReferenceContent (Read-Sealed $l.Reference $AnchorKind).Json $Target }
        if ($hasL) { $s = Read-Sealed $l.File $LedgerKind; $c = Read-LedgerContent $s.Json $Target }
        if (-not $hasR -and -not $hasL) { if (@([IO.Directory]::GetFiles($real, "${leaf}_*.record")).Count) { Stop-Refused 'there are records of a folder with this name, but neither ledger nor reference' } }
        elseif (-not $hasR) { Stop-Refused 'there is a ledger but no reference' }
        elseif (-not $hasL) { if ($a.current.sha -cne '') { Stop-Refused "the ledger is missing; the reference expects number $($a.current.sequence)" } }     # else the very first ledger was never finished
        elseif ($s.Sha -ceq $a.current.sha -and $c.Sequence -eq $a.current.sequence) { }
        elseif ($a.next -and $s.Sha -ceq $a.next.sha -and $c.Sequence -eq $a.next.sequence) { }                       # interrupted between ledger and reference
        else { Stop-Refused "the ledger (number $($c.Sequence)) is not the one the reference expects (number $($a.current.sequence)): it was put back from a copy or exchanged" }
        if ($hasL) { $l.Entries = @($c.Entries); $l.Sequence = $c.Sequence; $l.Sha = $s.Sha }
        if ($hasR -and $a.next) { $l.Unsettled = $true; if (-not $ReadOnly) { Write-Reference $l $Target $null; $l.Unsettled = $false } }
    } catch { $l.Problem = "$($_.Exception.Message)" -replace '^REFUSED: ' }
    $l
}
function Read-LedgerContent([string]$Json, $Target) {
    $d = Read-Json $Json; if (-not (Test-Keys $d 'entries,id,sequence,target,volume') -or $d.target -cne $Target.Path -or $d.id -cne $Target.Id -or $d.volume -cne $Target.Volume -or $d.sequence -isnot [int]) { Stop-Refused 'the ledger belongs to another folder' }
    $e = @(foreach ($e in $d.entries) { if (-not (Test-Keys $e 'made,name,reason,sha,state') -or $e.name -cnotmatch '^[A-Za-z0-9_.-]+\.record\z' -or $e.sha -cnotmatch '^[0-9a-f]{64}\z' -or $e.state -cnotin 'open', 'closed', 'ended', 'superseded') { Stop-Refused 'the ledger has an invalid entry' }; [pscustomobject]@{ name = $e.name; sha = $e.sha; reason = $e.reason; made = $e.made; state = $e.state } })
    [pscustomobject]@{ Entries = $e; Sequence = $d.sequence }
}
function Read-ReferenceContent([string]$Json, $Target) {
    $d = Read-Json $Json; if (-not (Test-Keys $d 'current,id,next,target,volume') -or $d.target -cne $Target.Path -or $d.id -cne $Target.Id -or $d.volume -cne $Target.Volume) { Stop-Refused 'the reference belongs to another folder' }
    foreach ($x in $d.current, $d.next) { if ($null -ne $x -and (-not (Test-Keys $x 'sequence,sha') -or $x.sequence -isnot [int] -or $x.sha -cnotmatch '^([0-9a-f]{64})?\z')) { Stop-Refused 'the reference has invalid content' } }
    if ($null -eq $d.current) { Stop-Refused 'the reference has invalid content' }
    $d
}
function Write-Reference($Ledger, $Target, $Next) {
    $d = [ordered]@{ target = $Target.Path; volume = $Target.Volume; id = $Target.Id; current = [ordered]@{ sequence = $Ledger.Sequence; sha = $Ledger.Sha }; next = $Next }
    $null = Write-Sealed $Ledger.Reference $AnchorKind (ConvertTo-Json $d -Depth 4 -Compress)
}
function Save-Ledger($Ledger, $Target) {
    # Reference (old and coming ledger), ledger, reference (new ledger). An interruption at any point leaves a pair that fits.
    $n = $Ledger.Sequence + 1; $d = [ordered]@{ target = $Target.Path; volume = $Target.Volume; id = $Target.Id; sequence = $n; entries = @($Ledger.Entries | ForEach-Object { [ordered]@{ name = $_.name; sha = $_.sha; reason = $_.reason; made = $_.made; state = $_.state } }) }
    $json = ConvertTo-Json $d -Depth 4 -Compress; $sha = Get-Sha $json
    Write-Reference $Ledger $Target ([ordered]@{ sequence = $n; sha = $sha })
    $null = Write-Sealed $Ledger.File $LedgerKind $json; $Ledger.Sequence = $n; $Ledger.Sha = $sha
    Write-Reference $Ledger $Target $null
    $l = Read-LedgerContent (Read-Sealed $Ledger.File $LedgerKind).Json $Target; $r = Read-ReferenceContent (Read-Sealed $Ledger.Reference $AnchorKind).Json $Target
    if (@($l.Entries).Count -ne @($Ledger.Entries).Count -or $l.Sequence -ne $n -or $r.current.sha -cne $sha -or $r.next) { throw 'the ledger and its reference could not be read back' }
}
function Reset-Ledger($Ledger) {
    # Only after the folder was found untouched, and only on request. Nothing is deleted: the old files get another name.
    foreach ($f in $Ledger.File, $Ledger.Reference) { if ([IO.File]::Exists($f)) { [FolderAcl]::Rename($f, ("{0}.set-aside-{1:yyyyMMdd-HHmmss-fff}" -f $f, (Get-Date)), $false) } }
    $Ledger.Problem = $null; $Ledger.Entries = @(); $Ledger.Sequence = 0; $Ledger.Sha = ''
}
function Get-Standing($Ledger, [string]$Name, [string]$Sha) {
    # '' if this is the newest open record, else the reason why it is not
    if ($Ledger.Problem) { return "whether it is the newest cannot be told: $($Ledger.Problem)" }
    $mine = @($Ledger.Entries | Where-Object { $_.name -ceq $Name }); if ($mine.Count -ne 1) { return 'it is not in the ledger: its change was never begun, or it comes from elsewhere' }
    if ($mine[0].sha -cne $Sha) { return 'the ledger knows a different content under this name' }
    if ($mine[0].state -cne 'open') { return "it is $($mine[0].state)" }
    $after = $false; $newer = @(foreach ($e in $Ledger.Entries) { if ($after -and $e.state -ceq 'open') { $e.name }; if ($e.name -ceq $Name) { $after = $true } })
    if ($newer.Count) { return "newer open records exist: $($newer -join ', ')" }
    ''
}
function Close-Record($Ledger, $Target, [string]$Name, [string]$State) {
    $on = $false; foreach ($e in $Ledger.Entries) { if ($e.name -ceq $Name) { $e.state = $State; $on = $true } elseif ($on -and $e.state -ceq 'open') { $e.state = 'superseded' } }
    Save-Ledger $Ledger $Target
}
function Write-Lifecycle($Ledger) {
    if ($Ledger.Problem) { "  LEDGER NOT USABLE: $($Ledger.Problem)" } else { "  ledger number $($Ledger.Sequence), fits its reference$(if ($Ledger.Unsettled) { ' (an interruption is still to be settled by the next change)' })" }
    foreach ($e in $Ledger.Entries) { $f = Join-Path $Ledger.Folder $e.name; $s = if (-not [IO.File]::Exists($f)) { 'FILE MISSING' } else { try { if ((Read-Sealed $f $RecordKind).Sha -ceq $e.sha) { 'file good' } else { 'FILE HAS OTHER CONTENT' } } catch { 'FILE DAMAGED' } }; "  $($e.state), $($e.reason), $s : $($e.name)" }
    $leaf = [IO.Path]::GetFileName($Ledger.File) -replace '_[0-9a-f]+\.ledger$'
    foreach ($f in [IO.Directory]::GetFiles($Ledger.Folder, "${leaf}_*")) { $n = [IO.Path]::GetFileName($f); if ($n -like '*.incomplete') { "  left by an interruption, never used, may be deleted: $n" } elseif ($n -like '*.set-aside-*') { "  set aside earlier: $n" } elseif ($n -like '*.record' -and $n -cnotin @($Ledger.Entries | ForEach-Object { $_.name })) { "  not in the ledger, its change was never begun: $n" } }
}

# -- records -------------------------------------------------------------------------------------------------------
function Save-Record($Target, $Items, $Ledger, [ValidateSet('before-protection', 'before-normalizing')][string]$Why, [switch]$Unlisted) {
    # The record is complete, read back, validated and entered in the ledger before anything is changed.
    if ($Ledger.Problem -and -not $Unlisted) { Stop-Refused "the ledger is not usable: $($Ledger.Problem). Nothing was changed." }
    if (-not $Unlisted -and -not [IO.File]::Exists($Ledger.File)) { Save-Ledger $Ledger $Target }     # first, so that a record without any ledger is always a warning sign
    $name = "{0}_{1}_{2:yyyyMMdd-HHmmss-fff}_{3}.record" -f (Split-Path $Target.Path -Leaf), $Why, (Get-Date), [Guid]::NewGuid().ToString('N').Substring(0, 8); $file = Join-Path $Ledger.Folder $name; $made = (Get-Date).ToString('o')
    $data = [ordered]@{ target = $Target.Path; volume = $Target.Volume; id = $Target.Id; account = $Me; made = $made; reason = $Why; count = @($Items).Count
        items = @($Items | ForEach-Object { [ordered]@{ path = $_.Path.Substring($Target.Path.Length); folder = $_.IsFolder; volume = $_.Volume; id = $_.Id; sddl = $_.Sddl } }) }
    $sha = Write-Sealed $file $RecordKind (ConvertTo-Json $data -Depth 5 -Compress)
    $back = (Read-Record $file).Items; $n = 0     # every item, character by character: a name that cannot be stored must stop everything
    if ($back.Count -ne @($Items).Count) { throw 'the record could not be read back completely' }
    foreach ($i in $Items) { $b = $back[$n++]; if (-not (Test-Same $b.path $i.Path.Substring($Target.Path.Length)) -or $b.id -cne $i.Id -or $b.volume -cne $i.Volume -or $b.folder -ne $i.IsFolder -or -not (Test-Same $b.sddl $i.Sddl)) { Stop-Refused "this item cannot be recorded exactly: $($i.Path). Nothing was changed." } }
    if ($Unlisted) { return $file }
    if ($Why -eq 'before-protection') { foreach ($e in $Ledger.Entries) { if ($e.state -ceq 'open') { $e.state = 'superseded' } } }     # the folder was found untouched
    $Ledger.Entries = @($Ledger.Entries) + [pscustomobject]@{ name = $name; sha = $sha; reason = $Why; made = $made; state = 'open' }
    Save-Ledger $Ledger $Target
    $file
}
function Read-Record([string]$File) { $s = Read-Sealed $File $RecordKind; $r = Test-RecordContent $s.Json; $r | Add-Member Sha $s.Sha; $r }

function Test-RecordContent([string]$Text) {
    # Everything in a record is untrusted until the end of this function, whatever its seal says. Nothing in it is opened here.
    $d = Read-Json $Text; $hex16 = '^[0-9a-f]{16}\z'; $hex32 = '^[0-9a-f]{32}\z'
    if (-not (Test-Keys $d 'account,count,id,items,made,reason,target,volume')) { Stop-Refused 'the record has missing or unexpected entries' }
    foreach ($n in 'account', 'id', 'made', 'reason', 'target', 'volume') { if ($d[$n] -isnot [string]) { Stop-Refused "wrong type: $n" } }
    if ($d.account -cne $Me) { Stop-Refused 'made by another account' }
    if ($d.reason -cnotin 'before-protection', 'before-normalizing') { Stop-Refused 'unknown reason' }
    if ($d.target -match '[\x00-\x1f]' -or $d.target -cnotmatch $AllowedTarget) { Stop-Refused "not a designated folder: $($d.target)" }
    if ($d.volume -cnotmatch $hex16 -or $d.id -cnotmatch $hex32) { Stop-Refused 'malformed identity of the folder' }
    $items = $d.items
    if ($items -isnot [object[]] -or $d.count -isnot [int] -or $items.Count -ne $d.count -or $d.count -lt 1) { Stop-Refused 'the record is incomplete' }
    $folders = New-Object 'Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase); $all = New-Object 'Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase); $ids = New-Object 'Collections.Generic.HashSet[string]'
    $texts = @{}; $n = 0
    foreach ($i in $items) {
        $n++; $where = "item $n"
        if (-not (Test-Keys $i 'folder,id,path,sddl,volume')) { Stop-Refused "$where has missing or unexpected entries" }
        $p = $i.path; if ($p -isnot [string] -or $i.folder -isnot [bool] -or $i.sddl -isnot [string] -or $i.id -isnot [string] -or $i.volume -isnot [string]) { Stop-Refused "$where has a wrong type" }
        if ($i.id -cnotmatch $hex32 -or $i.volume -cne $d.volume) { Stop-Refused "$where has a malformed identity or another volume" }
        if ($n -eq 1) { if ($p -cne '' -or -not $i.folder -or $i.id -cne $d.id) { Stop-Refused 'the first item must be the folder itself' } }
        else {
            if ($p -cnotmatch '^(\\[^\\/:*?"<>|\x00-\x1f]+)+\z') { Stop-Refused "$where has an invalid path" }
            if (@($p.Substring(1).Split('\') | Where-Object { $_ -match '^[. ]+\z' }).Count) { Stop-Refused "$where has an invalid path" }     # '.', '..' and the like
            if (-not $folders.Contains($p.Substring(0, $p.LastIndexOf('\')))) { Stop-Refused "${where}: its folder is not recorded before it" }
        }
        if (-not $all.Add($p)) { Stop-Refused "${where}: the same path twice" }
        if (-not $ids.Add($i.id) -and $d.reason -cne 'before-normalizing') { Stop-Refused "${where}: the same file ID twice" }
        if ($i.folder) { $null = $folders.Add($p) }
        if (-not $texts.ContainsKey($i.sddl)) {
            $t = try { [FolderAcl]::Normal($i.sddl, 0x77) } catch { $null }
            if ($t -cne $i.sddl) { Stop-Refused "$where has malformed security information" }
            $r = Read-Rules $i.sddl
            if ($r.Owner -cne $Me -or $i.sddl -notmatch 'G:' -or (Test-Special $i.sddl)) { Stop-Refused "$where has unsupported security information" }
            if ($null -eq $r.Dacl) { Stop-Refused "$where would give everybody access" }
            # an empty list may be noted before normalizing, but the rollback never writes one and reports it as failed
            if ($r.Dacl.Count -eq 0 -and $d.reason -cne 'before-normalizing') { Stop-Refused "$where would give nobody access" }
            if (@($r.Dacl | Where-Object { "$($_.AceType)" -notin 'AccessAllowed', 'AccessDenied' }).Count) { Stop-Refused "$where has an unsupported rule type" }
            $texts[$i.sddl] = 1
        }
    }
    [pscustomobject]@{ Target = $d.target; Volume = $d.volume; Id = $d.id; Reason = $d.reason; Made = $d.made; Items = $items }
}
