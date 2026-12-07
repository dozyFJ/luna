<#
  LUNA: prepare a computer with Secure Boot ON to boot LUNA, from Windows (run as administrator).

  It asks shim to enroll the LUNA media key (LUNA.cer from the LUNA USB stick or next to this
  script). Nothing is trusted yet: on the next start from the LUNA stick, shim opens MokManager
  (blue screen) and the key is enrolled only after it is confirmed there with the password "luna".
  That works without seeing the screen, the keys are always the same:

     any key, Down, Enter, Down, Enter, Down, Enter, l u n a Enter, Enter

  (show menu, "Enroll MOK", "Continue", "Yes", password, "Reboot"). After the reboot the stick boots.

    .\luna-secureboot.ps1                   request enrollment of LUNA.cer
    .\luna-secureboot.ps1 -Cer D:\EFI\BOOT\LUNA.cer
    .\luna-secureboot.ps1 -Cancel           withdraw the request
#>
param([string]$Cer, [switch]$Cancel)
$ErrorActionPreference = 'Stop'

if (-not ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Run this as administrator.'
}

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class LunaUefi {
    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    static extern bool SetFirmwareEnvironmentVariableExW(string name, string guid, byte[] value, uint size, uint attrs);
    [DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    static extern uint GetFirmwareEnvironmentVariableW(string name, string guid, byte[] buf, uint size);
    [DllImport("advapi32.dll", SetLastError = true)]
    static extern bool OpenProcessToken(IntPtr process, uint access, out IntPtr token);
    [DllImport("advapi32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
    static extern bool LookupPrivilegeValueW(string system, string name, out long luid);
    [DllImport("advapi32.dll", SetLastError = true)]
    static extern bool AdjustTokenPrivileges(IntPtr token, bool disableAll, ref TokenPrivilege state, uint len, IntPtr prev, IntPtr retLen);
    [DllImport("kernel32.dll")] static extern IntPtr GetCurrentProcess();
    [StructLayout(LayoutKind.Sequential, Pack = 4)]
    struct TokenPrivilege { public uint Count; public long Luid; public uint Attr; }

    public static void EnablePrivilege() {
        IntPtr tok; long luid;
        if (!OpenProcessToken(GetCurrentProcess(), 0x28, out tok)) throw new System.ComponentModel.Win32Exception();
        if (!LookupPrivilegeValueW(null, "SeSystemEnvironmentPrivilege", out luid)) throw new System.ComponentModel.Win32Exception();
        var tp = new TokenPrivilege { Count = 1, Luid = luid, Attr = 2 };
        if (!AdjustTokenPrivileges(tok, false, ref tp, 0, IntPtr.Zero, IntPtr.Zero)) throw new System.ComponentModel.Win32Exception();
    }
    public static void Set(string name, string guid, byte[] value) {
        // NON_VOLATILE | BOOTSERVICE_ACCESS | RUNTIME_ACCESS, like mokutil; empty value deletes
        if (!SetFirmwareEnvironmentVariableExW(name, guid, value, value == null ? 0u : (uint)value.Length, 7))
            throw new System.ComponentModel.Win32Exception();
    }
    public static byte[] Get(string name, string guid) {
        var buf = new byte[65536];
        uint n = GetFirmwareEnvironmentVariableW(name, guid, buf, (uint)buf.Length);
        if (n == 0) return null;
        var r = new byte[n]; Array.Copy(buf, r, n); return r;
    }
}
'@

$shim = '{605dab50-e046-4300-abb6-3dd810dd8b23}'
[LunaUefi]::EnablePrivilege()

if ($Cancel) {
    foreach ($v in 'MokNew', 'MokAuth') { try { [LunaUefi]::Set($v, $shim, $null) } catch { } }
    Write-Host 'Request withdrawn.'
    return
}

if (-not $Cer) {
    $cands = @(Join-Path $PSScriptRoot 'LUNA.cer') + (Get-PSDrive -PSProvider FileSystem | ForEach-Object { Join-Path $_.Root 'EFI\BOOT\LUNA.cer' })
    $Cer = $cands | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $Cer) { throw 'LUNA.cer not found: plug in the LUNA USB stick or pass -Cer <path>.' }
}
$der = [IO.File]::ReadAllBytes((Resolve-Path $Cer))
$x509 = [Security.Cryptography.X509Certificates.X509Certificate2]::new($der)
Write-Host "Key: $($x509.Subject)  ($Cer)"

# MokList already holding it? (shim mirrors MokList into MokListRT for the OS)
$rt = [LunaUefi]::Get('MokListRT', $shim)
if ($rt -and ([BitConverter]::ToString($rt)).Contains([BitConverter]::ToString($der))) {
    Write-Host 'This key is already enrolled - nothing to do.'
    return
}

# MokNew = one EFI_SIGNATURE_LIST: type EFI_CERT_X509_GUID, entry owned by shim's GUID
$ms = [IO.MemoryStream]::new(); $w = [IO.BinaryWriter]::new($ms)
$w.Write([Guid]'a5c059a1-94e4-4aa7-87b5-ab155c2bf072'.ToByteArray())
$w.Write([uint32](28 + 16 + $der.Length))   # SignatureListSize
$w.Write([uint32]0)                         # SignatureHeaderSize
$w.Write([uint32](16 + $der.Length))        # SignatureSize
$w.Write(([Guid]$shim.Trim('{}')).ToByteArray())
$w.Write($der); $w.Flush()
$mokNew = $ms.ToArray()

# MokAuth = SHA256(MokNew || password as UCS-2), the format MokManager checks for a 32-byte MokAuth
$pw = [Text.Encoding]::Unicode.GetBytes('luna')
$mokAuth = [Security.Cryptography.SHA256]::Create().ComputeHash([byte[]]($mokNew + $pw))

[LunaUefi]::Set('MokNew', $shim, $mokNew)
[LunaUefi]::Set('MokAuth', $shim, $mokAuth)
Write-Host ''
Write-Host 'Done. Now start the computer from the LUNA USB stick.'
Write-Host 'MokManager (blue screen) appears for 10 seconds; the keys, also without a screen:'
Write-Host '   any key, Down, Enter, Down, Enter, Down, Enter, l u n a Enter, Enter'
