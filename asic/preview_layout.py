"""Render the actual routed GDS with KLayout; optional visualization only."""
from pathlib import Path

HERE = Path(__file__).resolve().parent

if "ASIC_PREVIEW_WORKER" in globals():
    import pya
    window = pya.Application.instance().main_window()
    window.load_layout(str(HERE / "build/npu_asic_top.gds"), 0)
    view = window.current_view()
    view.load_layer_props(str(HERE / "toolchain/layout_assets/platforms/nangate45/FreePDK45.lyp"))
    view.max_hier()
    view.zoom_fit()
    view.save_image(str(HERE / "reports/LAYOUT_PREVIEW.png"), 1400, 1400)
    pya.Application.instance().exit(0)
else:
    import json
    import subprocess
    from common import REPORTS, sha, save
    from streamout import layout_environment
    binary = HERE / "toolchain/layout_native/root/usr/lib/klayout/klayout"
    gds = HERE / "build/npu_asic_top.gds"
    digest = sha(gds)
    args = [str(binary), "-z", "-nc", "-rx", "-rd", "ASIC_PREVIEW_WORKER=1", "-r", str(Path(__file__))]
    result = subprocess.run(args, env=layout_environment(), capture_output=True, text=True, timeout=300)
    (REPORTS / "preview.log").write_text(result.stdout + result.stderr)
    if result.returncode:
        print(result.stderr[-2000:])
        raise SystemExit(result.returncode)
    if sha(gds) != digest:
        raise RuntimeError("GDS changed during rendering")
    image = REPORTS / "LAYOUT_PREVIEW.png"
    save(REPORTS / "preview.json", {"status": "PASS", "source_gds_sha256": digest,
        "image_sha256": sha(image), "driver_sha256": sha(__file__),
        "scope": "Visualization of actual routed GDS only; no verification/sign-off claim"})
    print("Actual GDS preview:", image)
