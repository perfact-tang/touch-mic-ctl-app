"""Build a self-contained, per-user NSIS installer on macOS or Linux."""
import hashlib
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

here = Path(__file__).resolve().parent
dist = here.parents[1]/'dist'
dist.mkdir(exist_ok=True)
cache = Path(sys.argv[1]).resolve()
cache.mkdir(exist_ok=True, parents=True)
python = cache/'python.zip'
if not python.is_file():
    urllib.request.urlretrieve('https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip',python)
if hashlib.sha256(python.read_bytes()).hexdigest() != '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964':
    raise ValueError('Unexpected CPython archive')
subprocess.run([sys.executable, '-m','pip','download','--only-binary=:all:', '--platform','win_amd64',
                '--python-version','314','--implementation','cp','--require-hashes','--no-deps',
                '-r',str(here/'windows.lock'),'-d',str(cache)],check=True)
with tempfile.TemporaryDirectory() as temp:
    base = Path(temp)
    with zipfile.ZipFile(python) as src:
        src.extractall(base)
    for line in (here/'windows.lock').read_text().splitlines():
        digest = line.split('sha256:')[1]
        wheel = next(p for p in cache.glob('*.whl') if hashlib.sha256(p.read_bytes()).hexdigest()==digest)
        with zipfile.ZipFile(wheel) as src:
            for name in src.namelist():
                if name.startswith(('pythonwin/', 'adodbapi/', 'isapi/', 'win32comext/', 'win32/Demos/', 'win32/test/')):
                    continue
                src.extract(name, base)
    for dll in (base/'pywin32_system32').glob('*.dll'):
        shutil.copy(dll,base)
    (base/'python314._pth').write_text('python314.zip\n.\nwin32\nwin32/lib\n')
    for f in ('touchmic.py','languages.py','media_store.py','windows_media.py','windows_bt.py','wifi_server.py','wifi_input_win.py','windows_input.py','windows_gui.py','README.md'):
        shutil.copy(here.parent/f,base)
    shutil.copy(here/'assets/touchmic.ico',base)
    shutil.copy(here.parents[1]/'LICENSE',base/'TouchMic-LICENSE.txt')
    subprocess.run(['makensis','-V2','-INPUTCHARSET','UTF8','-DPAYLOAD='+str(base),
                    '-DOUTPUT='+str(dist/'TouchMic-Windows-x64-1.4.0.exe'),str(here/'windows.nsi')],check=True)
