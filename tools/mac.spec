# -*- mode: python ; coding: utf-8 -*-
import os
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files,collect_dynamic_libs,collect_all
src=Path(SPECPATH).parent
b=Path(os.environ['XIANGYIN_BUILD']).resolve()
m="sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17"
data=[(str(b/'models'/m/n),m) for n in ('model.int8.onnx','tokens.txt','README.md','LICENSE')]
data += [(str(b/'branding'/'Xiangyin.png'),'.'),(str(b/'licenses'),'licenses')]
data+=collect_data_files("pypinyin")
bins=collect_dynamic_libs("sherpa_onnx")
extra=collect_all("rapidfuzz")
bins+=extra[1]
data+=extra[0]
imp=extra[2]+['sherpa_onnx.lib._sherpa_onnx','_sounddevice','_cffi_backend','_sounddevice_data','certifi']
a=Analysis([str(src/'app'/'xiangyin.py')],pathex=[str(src/'app')],binaries=bins,datas=data,
  hiddenimports=imp,excludes=['AVFoundation','pyobjc_framework_AVFoundation','tkinter','PIL','pytest','setuptools','matplotlib','IPython','sherpa_onnx.bin','torch','scipy','ziglang','pefile','ruff'],noarchive=False)
a.datas = [entry for entry in a.datas if not entry[0].lower().endswith(('.dll','.exe','.lib'))]
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='Xiangyin',debug=False,strip=False,upx=False,console=False)
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='Xiangyin')
app=BUNDLE(coll,name='乡音输入.app',icon=str(b/'branding'/'Xiangyin.icns'),
    bundle_identifier='io.github.xiangyin.dehong',
    info_plist={
      'CFBundleName':'乡音输入','CFBundleDisplayName':'乡音输入','CFBundleShortVersionString':'0.1.0',
      'CFBundleVersion':'1','NSHighResolutionCapable':True,'LSMinimumSystemVersion':'14.0',
      'NSMicrophoneUsageDescription':'仅在您按下快捷键或点击听写时收音，语音在本机识别，不保存录音。',
      'NSHumanReadableCopyright':'乡音输入 · 德宏版',
      'NSRequiresAquaSystemAppearance':True
    })
