"""Extract a native debugger locally for read-only inspection of our DRC job."""
from pathlib import Path
import shutil
import bootstrap_runtime

HERE = Path(__file__).resolve().parents[1]
dest = HERE / "toolchain/debug_runtime"
dest.mkdir(parents=True, exist_ok=True)
for name in ("main_Packages.xz", "universe_Packages.xz"):
    source = HERE / "toolchain/layout_native" / name
    target = dest / name
    if source.exists() and not target.exists():
        shutil.copyfile(source, target)
bootstrap_runtime.DEST = dest
bootstrap_runtime.DISTRO = "resolute"
bootstrap_runtime.main(["gdb"])
