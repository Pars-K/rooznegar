"""Build a portable Windows GUI executable from a Python environment with PySide6."""
from pathlib import Path
import os
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def make_icon(target):
    from qt import W,C
    from shell import app_icon
    app = W.QApplication([])
    icon = app_icon(True)
    entries = []
    for size in (16,24,32,48,64,96):
        buffer = C.QBuffer()
        buffer.open(C.QIODevice.OpenModeFlag.WriteOnly)
        if not icon.pixmap(size,size).save(buffer,'PNG'):
            raise RuntimeError('Could not generate the Windows application icon')
        entries.append((size,bytes(buffer.data())))
    offset = 6+16*len(entries)
    with target.open('wb') as file:
        file.write(struct.pack('<HHH',0,1,len(entries)))
        for size,data in entries:
            file.write(struct.pack('<BBBBHHII',size,size,0,0,1,32,len(data),offset))
            offset += len(data)
        for _,data in entries:
            file.write(data)
    app.quit()


if __name__ == '__main__':
    if sys.platform != 'win32' or struct.calcsize('P') != 8:
        raise SystemExit('Use 64-bit Python on Windows.')
    os.chdir(ROOT)
    sys.path.insert(0,str(ROOT))
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    build = ROOT/'build'/'windows'
    build.mkdir(exist_ok=True,parents=True)
    make_icon(build/'rooznegar.ico')
    subprocess.run([
        sys.executable,'-m','PyInstaller','--noconfirm','--onefile','--windowed',
        '--noupx','--name','Rooznegar','--icon',str(build/'rooznegar.ico'),
        '--specpath',str(build),'--workpath',str(build/'work'),'--distpath',str(ROOT/'dist'),
        '--add-data',str(ROOT/'fonts')+':fonts','--add-data',str(ROOT/'check-light.png')+':.',
        '--add-data',str(ROOT/'check-dark.png')+':.','--exclude-module','PyQt6',
        '--exclude-module','kde','--exclude-module','dbus','--exclude-module','gi',
        '--exclude-module','tkinter','--exclude-module','numpy','--exclude-module','PIL',
        '--log-level','WARN',str(ROOT/'main.py')],check=True)
