"""Read-only dependency/source probe for the WSL cleanup workflow."""
from pathlib import Path
import importlib.util
import json
import platform
import shutil
import subprocess
import sys

data = {'python':sys.version,'platform':platform.platform(),
        'modules':{name:importlib.util.find_spec(name) is not None for name in
                   ('numpy','torch','torchvision','sklearn','scipy')},
        'tools':{name:shutil.which(name) for name in
                 ('cmake','gcc','g++','verilator','yosys','riscv64-unknown-elf-gcc','clang','curl')}}
for name in ('verilator','yosys','riscv64-unknown-elf-gcc'):
    if data['tools'][name]:
        r=subprocess.run([data['tools'][name], '--version' if name!='yosys' else '-V'],capture_output=True,text=True)
        data[name]=r.stdout.splitlines()[:2]
print(json.dumps(data,indent=2))
