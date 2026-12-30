"""Local Windows CLI installation discovery (no CLI launch or credentials access).

Only fixed official package/native signature checks. PATH wrappers are never run.
A detected installation is not a runnable isolated provider.
"""
from pathlib import Path, PureWindowsPath
import hashlib
import stat
import json
import os
import re
import subprocess
import threading
from time import monotonic


_SCRIPT=r'''
$ErrorActionPreference='Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$out=@()
# QueryDosDevice returns the current DOS mapping as its first string. Refuse
# SUBST/UNC/device aliases and unrecognized mappings before any root walk.
$guardSource=@'
using System;
using System.Runtime.InteropServices;
using System.Text.RegularExpressions;
public static class CognisphereLocalVolumeGuard {
  [DllImport("kernel32.dll", EntryPoint="QueryDosDeviceW", CharSet=CharSet.Unicode, ExactSpelling=true, SetLastError=true)]
  private static extern uint QueryDosDevice(string name, IntPtr target, uint count);
  public static bool IsPhysicalVolume(string name) {
    if (name == null || name.Length != 2 || name[1] != ':') return false;
    const int capacity = 32768;
    IntPtr target = Marshal.AllocHGlobal(capacity * 2);
    try {
      uint count = QueryDosDevice(name, target, (uint)capacity);
      if (count == 0 || count > capacity) return false;
      string mappings = Marshal.PtrToStringUni(target, (int)count);
      int end = mappings.IndexOf('\0');
      if (end <= 0) return false;
      return Regex.IsMatch(mappings.Substring(0, end), @"\A\\Device\\HarddiskVolume[0-9]+\z", RegexOptions.CultureInvariant);
    } finally { Marshal.FreeHGlobal(target); }
  }
}
'@
$null=Microsoft.PowerShell.Utility\Add-Type -TypeDefinition $guardSource -ErrorAction Stop
# Do not resolve a leaf first: a parent may be an UNC-directed junction.
function LocalFixedItem($candidate) {
  if (!$candidate -or $candidate.Length -gt 1024 -or $candidate -notmatch '^[A-Za-z]:[\\/]') { throw 'not a local drive path' }
  $root=$candidate.Substring(0,3).Replace('/','\')
  if ([IO.DriveInfo]::new($root).DriveType -ne [IO.DriveType]::Fixed -or -not [CognisphereLocalVolumeGuard]::IsPhysicalVolume($root.Substring(0,2))) { throw 'not a physical local fixed volume' }
  $item=Microsoft.PowerShell.Management\Get-Item -LiteralPath $root -Force -ErrorAction Stop
  if (!$item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'redirected root' }
  if ($candidate.Length -gt 3) {
    foreach ($segment in ($candidate.Substring(3) -split '[\\/]')) {
      if (!$segment -or $segment -eq '.' -or $segment -eq '..' -or $segment -match '[. ]$|[<>:"|?*&$`;%\x00-\x1f\x7f\u0085\u2018-\u201f\u2028\u2029]|^(?:CON|PRN|AUX|NUL|COM[1-9\u00b9\u00b2\u00b3]|LPT[1-9\u00b9\u00b2\u00b3])(?:\.|$)' -or !$item.PSIsContainer) { throw 'unsafe path component' }
      $item=Microsoft.PowerShell.Management\Get-Item -LiteralPath ([IO.Path]::Combine($item.FullName,$segment)) -Force -ErrorAction Stop
      if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'redirected path' }
    }
  }
  return $item
}
function NativeRow($provider, $candidate, $kind, $version, $publisherId) {
  $item=LocalFixedItem $candidate
  if ($item.PSIsContainer -or $item.Name -ne ($provider+'.exe')) { throw 'not native' }
  $path=$item.FullName
  if (!$version) { $version=$item.VersionInfo.FileVersion }
  elseif ($provider -eq 'claude') {
    $pe=$item.VersionInfo.FileVersion
    if ($pe -ne $version -and $pe -ne ($version+'.0')) { throw 'package version mismatch' }
  }
  $sig=Microsoft.PowerShell.Security\Get-AuthenticodeSignature -LiteralPath $path -ErrorAction Stop
  return @{provider=$provider;path=$path;version=[string]$version;signature=[string]$sig.Status;signer=$sig.SignerCertificate.Subject;
    publisherId=$publisherId;kind=$kind;fileChecked=$true;localFixed=$true;sha256=(Microsoft.PowerShell.Utility\Get-FileHash -LiteralPath $path -Algorithm SHA256 -ErrorAction Stop).Hash.ToLowerInvariant()}
}
try {
  if ($env:SKY_PACKAGE_EXE) { $out+=NativeRow 'codex' $env:SKY_PACKAGE_EXE 'registered-msix' $env:SKY_PACKAGE_VERSION '2p2nqsd0c76g0' }
} catch {$out+=@{provider='codex';kind='metadata-unavailable'}}
# PATH has already been restricted to fixed local non-reparse directories by
# Python. Recheck each directory and each leaf before metadata access; never
# ask shell command resolution or execute wrappers. Preserve case-sensitive
# spellings; uncertain aliases remain distinct/ambiguous instead of merging.
$claudeCandidates=[Collections.Generic.Dictionary[string,object]]::new([StringComparer]::Ordinal)
$manualKinds=@{}
foreach ($provider in @('codex','claude')) {
  foreach ($directory in ($env:PATH -split ';')) {
    if (!$directory) { continue }
    try { $folder=LocalFixedItem $directory; if(!$folder.PSIsContainer){continue} } catch {continue}
    foreach ($extension in @('.com','.exe','.bat','.cmd')) {
      try {
        $entry=LocalFixedItem ([IO.Path]::Combine($folder.FullName,$provider+$extension))
        if ($entry.PSIsContainer) {continue}
        if (!$manualKinds.ContainsKey($provider)) {$manualKinds[$provider]=if($extension -eq '.exe'){'native-executable'}else{'path-wrapper'}}
        if ($provider -eq 'claude' -and $extension -eq '.exe') {$claudeCandidates[$entry.FullName]=@{path=$entry.FullName;version=$null}}
      } catch {}
    }
  }
}
# Standard local per-user npm native package: metadata is public installed
# package data only, never npm configuration or account profiles.
try {
  $appData=[Environment]::GetFolderPath([Environment+SpecialFolder]::ApplicationData,[Environment+SpecialFolderOption]::DoNotVerify)
  if ($appData) {
    foreach ($package in @('claude-code-win32-x64','claude-code-win32-arm64')) {
      try {
        $root=[IO.Path]::Combine($appData,'npm\node_modules\@anthropic-ai\'+$package)
        $mf=LocalFixedItem ([IO.Path]::Combine($root,'package.json'))
        $ef=LocalFixedItem ([IO.Path]::Combine($root,'claude.exe'))
        if ($mf.PSIsContainer -or $ef.PSIsContainer -or $mf.Length -gt 65536) {continue}
        $m=Microsoft.PowerShell.Management\Get-Content -LiteralPath $mf.FullName -Raw -Encoding UTF8 -ErrorAction Stop | Microsoft.PowerShell.Utility\ConvertFrom-Json
        $v=[string]$m.version
        if ($m.name -ne ('@anthropic-ai/'+$package) -or $v -notmatch '^[0-9]+\.[0-9]+\.[0-9]+(?:[-.][A-Za-z0-9.-]+)?$') {continue}
        $claudeCandidates[$ef.FullName]=@{path=$ef.FullName;version=$v}
      } catch {}
    }
  }
} catch {$out+=@{provider='claude';kind='metadata-unavailable'}}
foreach ($row in $claudeCandidates.Values) {
  try {$out+=NativeRow 'claude' $row.path 'native-executable' $row.version $null}
  catch {$out+=@{provider='claude';kind='metadata-unavailable'}}
}
foreach ($provider in @('codex','claude')) {
  if ($manualKinds.ContainsKey($provider)) {
    $out+=@{provider=$provider;manualOnly=$true;manualCommandKind=$manualKinds[$provider]}
    if ($provider -eq 'claude' -and $manualKinds[$provider] -eq 'path-wrapper' -and $claudeCandidates.Count -eq 0) {$out+=@{provider='claude';kind='unsupported-wrapper'}}
  }
}
Microsoft.PowerShell.Utility\ConvertTo-Json -InputObject @($out) -Compress
'''

def _path_parts(value):
    # Lexical validation before any OS lookup. No UNC/device/relative paths,
    # ADS/traversal or ambiguous names. Apostrophes are escaped for PowerShell.
    if not isinstance(value,str) or len(value)>1024 or not re.match(r'^[A-Za-z]:[\\/]',value):return None
    tail=value[3:].replace('\\','/')
    parts=tail.split('/') if tail else []
    if any(not part or part in ('.','..') or part.endswith(('.',' ')) or
           re.search(r'[<>:"|?*&$`;%\x00-\x1f\x7f\u0085\u2018-\u201f\u2028\u2029]',part) or
           re.match(r'^(?:CON|PRN|AUX|NUL|COM[1-9\u00b9\u00b2\u00b3]|LPT[1-9\u00b9\u00b2\u00b3])(?:\.|$)',part,re.I) for part in parts):return None
    return value[:2]+'\\',parts


def native_path(value,provider):
    result=_path_parts(value)
    if provider not in ('codex','claude') or result is None:return None
    _,parts=result
    if not parts or parts[-1].lower()!=provider+'.exe':return None
    return PureWindowsPath(value).as_posix()


def _drive_type(root):
    import ctypes
    return ctypes.WinDLL('kernel32').GetDriveTypeW(ctypes.c_wchar_p(root))


def _dos_target(root):
    # Query the current local DOS-device mapping; no opening of its target.
    import ctypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    buf=ctypes.create_unicode_buffer(32768)
    count=kernel.QueryDosDeviceW(ctypes.c_wchar_p(root[:2]),buf,len(buf))
    return buf.value if 0<count<=len(buf) else None


def _physical_volume(target):
    return isinstance(target,str) and re.fullmatch(r'\\Device\\HarddiskVolume[0-9]+',target) is not None


def fixed_local_path(value,*,drive_type=None,dos_target=None,lstat=None,directory=False):
    """No leaf access before its local fixed-drive root and parents are checked."""
    result=_path_parts(value)
    if result is None:return None
    root,parts=result;drive_type=drive_type or _drive_type;dos_target=dos_target or _dos_target;lstat=lstat or os.lstat
    try:
        if drive_type(root)!=3 or not _physical_volume(dos_target(root)):return None # fixed actual volume only; SUBST and unknown fail closed
        current=PureWindowsPath(root);info=lstat(str(current))
        if info.st_file_attributes & 0x400 or not stat.S_ISDIR(info.st_mode):return None
        for i,part in enumerate(parts):
            current=current/part;info=lstat(str(current))
            if info.st_file_attributes & 0x400 or ((directory or i<len(parts)-1) and not stat.S_ISDIR(info.st_mode)):return None
        return str(current)
    except (OSError,ValueError,AttributeError):return None


def local_path_environment(value,*,drive_type=None,dos_target=None,lstat=None):
    # PATH can contain remote or redirected entries; never pass them to the
    # discoverer. Retain exact case spellings, not lossy casefold identities.
    picked=[]
    for entry in value.split(';'):
        if len(entry)>3:entry=entry.rstrip('\\/')
        path=fixed_local_path(entry,drive_type=drive_type,dos_target=dos_target,lstat=lstat,directory=True)
        if path is not None and path not in picked:picked.append(path)
    return ';'.join(picked)


def classify(rows):
    result=[]
    for provider in ('codex','claude'):
        candidates=[r for r in rows if r.get('provider')==provider and not r.get('manualOnly')]
        manual=next((r for r in rows if r.get('provider')==provider and r.get('manualOnly') is True and r.get('manualCommandKind') in ('native-executable','path-wrapper')),None)
        verified={}
        for row in candidates:
            path=native_path(row.get('path'),provider);kind=row.get('kind','missing');signer=row.get('signer') or ''
            version=row.get('version');sha=row.get('sha256')
            if not isinstance(signer,str) or len(signer)>2048 or re.search(r'[\x00-\x1f\x7f\u0085\u2018-\u201f\u2028\u2029]',signer):continue
            trusted=(row.get('fileChecked') is True and row.get('localFixed') is True and row.get('signature')=='Valid' and path and
                     isinstance(version,str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]{0,127}',version) and isinstance(sha,str) and re.fullmatch(r'[0-9a-f]{64}',sha) and (
                provider=='codex' and kind in ('store-package','registered-msix') and row.get('publisherId')=='2p2nqsd0c76g0' and re.match(r'^CN="OpenAI OpCo, LLC"(?:,|$)',signer) or
                provider=='claude' and kind=='native-executable' and re.match(r'^CN="?Anthropic(?:,? PBC)?"?(?:,|$)',signer,re.I) and re.search(r'(?:^|,\s*)O="?Anthropic(?:,? PBC)?"?(?:,|$)',signer,re.I)))
            if trusted:
                install_id=hashlib.sha256(json.dumps([provider,path,version,signer,sha],ensure_ascii=False).encode()).hexdigest()
                verified[install_id]=dict(provider=provider,installed=True,kind=kind,trusted=True,installId=install_id,
                    sha256=sha,path=path,version=version,signer=signer,status='detected-unconfigured')
        if len(verified)==1:
            picked=next(iter(verified.values()))
        else:
            kind='ambiguous-installation' if verified else next((r.get('kind') for r in candidates if r.get('kind')=='metadata-unavailable'),None) or next((r.get('kind') for r in candidates),'missing')
            picked=dict(provider=provider,installed=kind!='missing',kind=kind,trusted=False,installId=None,sha256=None,path=None,version=None,signer=None,
                        status=kind if kind in ('missing','unsupported-wrapper','metadata-unavailable','ambiguous-installation') else 'signature-unverified')
        result.append(dict(picked, actualMcp=None,canStart=False,manualAvailable=bool(manual),manualCommandKind=manual['manualCommandKind'] if manual else None))
    return result


def _read():
    if os.name!='nt':return []
    from cli_process import _windows_directory
    exe=Path(_windows_directory())/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
    from cli_windows import codex_package
    env = {key: os.environ[key] for key in ('SYSTEMROOT','WINDIR') if key in os.environ}
    env['PATH']=local_path_environment(os.environ.get('PATH',''))
    env['PATHEXT']='.COM;.EXE;.BAT;.CMD'
    env['PSModulePath'] = str(exe.parent / 'Modules')
    failed = False
    try:
        package = codex_package()
        if package:
            local=fixed_local_path(str(package[0]))
            if not local:raise OSError('package not on an eligible local fixed drive')
            env.update(SKY_PACKAGE_EXE=local, SKY_PACKAGE_VERSION=package[1])
    except (OSError, AttributeError):
        failed = True
    raw=subprocess.run([str(exe),'-NoLogo','-NoProfile','-NonInteractive','-Command',_SCRIPT],shell=False,env=env,stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20,check=True,creationflags=subprocess.CREATE_NO_WINDOW).stdout
    if len(raw)>65536:raise ValueError('metadata limit')
    rows=json.loads(raw.decode('utf8',errors='strict'))
    if not isinstance(rows,list) or any(not isinstance(r,dict) for r in rows):raise ValueError('metadata shape')
    if failed: rows.append(dict(provider='codex',kind='metadata-unavailable'))
    return rows


class Discovery:
    def __init__(self):self.lock=threading.Lock();self.cached=None;self.checked=0
    def list(self,refresh=False):
        with self.lock:
            if not refresh and self.cached is not None and monotonic()-self.checked<60:
                return [dict(item) for item in self.cached]
            try:self.cached=classify(_read())
            except (OSError,subprocess.SubprocessError,ValueError,UnicodeError):
                self.cached=classify([dict(provider=p,kind='metadata-unavailable') for p in ('codex','claude')])
            self.checked=monotonic()
            return [dict(item) for item in self.cached]
