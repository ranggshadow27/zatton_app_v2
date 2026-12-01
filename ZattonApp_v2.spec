# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.hooks import collect_all

datas = [('D:\\Mahaga\\program\\zatton_app_v2\\.env', '.'), ('D:\\Mahaga\\program\\zatton_app_v2\\mhg-zabbix-capture.ico', '.')]
binaries = []
hiddenimports = ['ui', 'ui.zatracap', 'core', 'core.utils', 'core.automation_core', 'customtkinter', 'selenium', 'webdriver_manager', 'webdriver_manager.chrome', 'ntplib', 'openpyxl', 'pandas', 'requests', 'dotenv', 'pyarmor_runtime_000000']
hiddenimports += collect_submodules('selenium')
hiddenimports += collect_submodules('webdriver_manager')
tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('pyarmor_runtime_000000')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['dist_obf\\main.py'],
    pathex=['dist_obf'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='ZattonApp_v2',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['D:\\Mahaga\\program\\zatton_app_v2\\mhg-zabbix-capture.ico'],
)
