"""Exercise the real desktop -> WSL -> firmware -> RTL -> desktop flow."""
from datetime import datetime, timezone
import gc
import json
import time
import tkinter as tk
from unittest.mock import patch

from app import App
from model import HERE
from rtl_backend import validate_result


def wait(root,app,timeout=900):
    end=time.monotonic()+timeout
    while app.busy and time.monotonic()<end:
        root.update()
        time.sleep(.05)
    root.update()
    if app.busy:
        app.cancel()
        raise TimeoutError('UI/WSL measurement did not finish')


def main():
    root=tk.Tk()
    root.withdraw()
    app=App(root)
    errors=[]
    try:
        time.sleep(.25)
        root.update()
        wait(root,app,30)
        with patch('app.messagebox.showerror',side_effect=lambda title,message,**kw:errors.append(message)):
            app.digit.set('3')
            app.sample_variant=0
            app.load_sample()
            app.measure()
            if app.compare_button.cget('state')!='disabled':
                raise ValueError('Measure button must be locked while running')
            wait(root,app)
            if errors:
                raise ValueError(errors)
            record=validate_result(app.run_folder/'result.json')
            if app.rtl_result is None or record['input_sha256']!=app.reference['input_sha256']:
                raise ValueError('UI did not bind RTL result to current input')
            measured=str(app.run_folder.relative_to(HERE))
            app.clear()
            app.digit.set('5')
            app.load_sample()
            app.measure()
            cancelled=app.run_folder
            root.after(800,app.cancel)
            wait(root,app,60)
            if app.rtl_result is not None or not (cancelled/'cancel_requested').exists():
                raise ValueError('Cancellation did not keep unmeasured result empty')
            if errors:
                raise ValueError(errors)
        result=dict(status='PASS',finished_utc=datetime.now(timezone.utc).isoformat(),
                    flow='Tkinter desktop -> Windows WSL invocation -> RV64 compile -> CPU/NPU RTL -> validated UI result',
                    measured=measured,prediction=record['reference']['prediction'],speedup=record['speedup'],
                    cancel_test=str(cancelled.relative_to(HERE)),errors=errors)
        (HERE/'INTERACTIVE_VALIDATION.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result,indent=2))
    finally:
        app.close()
        app=None
        root=None
        gc.collect()


if __name__=='__main__':
    main()
