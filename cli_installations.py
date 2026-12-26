"""Local Windows CLI installation discovery (no CLI launch or credentials access).

Only fixed official package/native signature checks. PATH wrappers are never run.
A detected installation is not a runnable isolated provider.
"""
from pathlib import Path
import hashlib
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
try {
  $pkg=Get-AppxPackage -Name OpenAI.Codex | Where-Object {$_.PublisherId -eq '2p2nqsd0c76g0' -and $_.Status -eq 'Ok' -and $_.SignatureKind -eq 'Store'} | Select-Object -First 1
  if ($pkg) {
    $exe=Join-Path $pkg.InstallLocation 'app\resources\codex.exe'
    $sig=Get-AuthenticodeSignature -LiteralPath $exe
    $out+=@{provider='codex';path=$exe;version=[string]$pkg.Version;signature=[string]$sig.Status;signer=$sig.SignerCertificate.Subject;publisherId=$pkg.PublisherId;kind='store-package'}
  }
} catch {$out+=@{provider='codex';kind='metadata-unavailable'}}
try {
  $cmd=Get-Command claude -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($cmd -and [IO.Path]::GetExtension($cmd.Path) -eq '.exe') {
    $sig=Get-AuthenticodeSignature -LiteralPath $cmd.Path
    $out+=@{provider='claude';path=$cmd.Path;version=(Get-Item -LiteralPath $cmd.Path).VersionInfo.FileVersion;signature=[string]$sig.Status;signer=$sig.SignerCertificate.Subject;kind='native-executable'}
  } elseif ($cmd) {$out+=@{provider='claude';kind='unsupported-wrapper'}}
} catch {$out+=@{provider='claude';kind='metadata-unavailable'}}
ConvertTo-Json -InputObject @($out) -Compress
'''


def classify(rows):
    result=[]
    for provider in ('codex','claude'):
        row=next((r for r in rows if r.get('provider')==provider),{})
        path=Path(row.get('path') or '')
        kind=row.get('kind','missing')
        signer=row.get('signer') or ''
        trusted=(row.get('signature')=='Valid' and path.is_absolute() and path.suffix.lower()=='.exe' and (
            provider=='codex' and kind=='store-package' and row.get('publisherId')=='2p2nqsd0c76g0' and path.name.lower()=='codex.exe' and 'OpenAI OpCo, LLC' in signer or
            provider=='claude' and kind=='native-executable' and path.name.lower()=='claude.exe' and re.search(r'(?:^|,\s*)O="?Anthropic(?:,? PBC)?"?(?:,|$)',signer,re.I)))
        install_id=hashlib.sha256(json.dumps([provider,str(path),row.get('version'),signer],ensure_ascii=False).encode()).hexdigest() if trusted else None
        result.append(dict(provider=provider,installed=kind!='missing',kind=kind,trusted=bool(trusted),installId=install_id,
                           path=str(path) if trusted else None,version=row.get('version') if trusted else None,
                           status='detected-unconfigured' if trusted else kind if kind in ('missing','unsupported-wrapper','metadata-unavailable') else 'signature-unverified',
                           actualMcp=None,canStart=False))
    return result


def _read():
    if os.name!='nt':return []
    from cli_process import _windows_directory
    exe=Path(_windows_directory())/'System32'/'WindowsPowerShell'/'v1.0'/'powershell.exe'
    raw=subprocess.run([str(exe),'-NoLogo','-NoProfile','-NonInteractive','-Command',_SCRIPT],shell=False,stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20,check=True,creationflags=subprocess.CREATE_NO_WINDOW).stdout
    if len(raw)>65536:raise ValueError('metadata limit')
    rows=json.loads(raw.decode('utf8',errors='strict'))
    if not isinstance(rows,list) or any(not isinstance(r,dict) for r in rows):raise ValueError('metadata shape')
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
