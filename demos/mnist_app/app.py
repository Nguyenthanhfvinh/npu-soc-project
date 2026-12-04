"""MNIST NPU Lab: dependency-free Windows desktop demo with real RTL benchmark."""
from datetime import datetime, timezone, timedelta
import hashlib
import json
import logging
import math
import os
from pathlib import Path
import queue
import subprocess
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import uuid

from model import HERE, Models
from preprocess import Ink
from rtl_backend import validate_result

BG='#0b1120'
CARD='#141e30'
PANEL='#1d2a40'
TEXT='#edf3ff'
MUTED='#9dadc6'
ACCENT='#5ee6bd'
BLUE='#79b9ff'
ORANGE='#ffbd7a'


def number(value, decimals=0):
    return f'{value:,.{decimals}f}'


class App:
    def __init__(self, root):
        self.root=root
        self.models=Models()
        self.ink=Ink()
        self.pixels=[0]*784
        self.sample_index=None
        self.sample_variant=0
        self.model=tk.StringVar(value='MLP · 784 → 100 → 10')
        self.digit=tk.StringVar(value='7')
        self.events=queue.Queue()
        self.busy=False
        self.closing=False
        self.rtl_result=None
        self.reference=None
        self.run_folder=None
        self.last_point=None
        self.status=tk.StringVar(value='Ready')
        self.job_started=0
        self.root.title('MNIST · NPU Lab')
        width=min(1160,root.winfo_screenwidth()-60)
        height=min(830,root.winfo_screenheight()-80)
        root.geometry(f'{width}x{height}')
        root.minsize(min(1040,width),min(800,height))
        root.configure(bg=BG)
        root.protocol('WM_DELETE_WINDOW',self.close)
        root.report_callback_exception=self.callback_error
        style=ttk.Style()
        style.theme_use('clam')
        style.configure('TCombobox',fieldbackground=PANEL,background=PANEL,foreground=TEXT,
                        arrowcolor=TEXT,bordercolor=PANEL,padding=7)
        style.map('TCombobox',fieldbackground=[('readonly',PANEL)],selectbackground=[('readonly',PANEL)],
                  selectforeground=[('readonly',TEXT)])
        style.configure('NPU.Horizontal.TProgressbar',background=ACCENT,troughcolor=PANEL,
                        bordercolor=PANEL,lightcolor=ACCENT,darkcolor=ACCENT)
        self.build_ui()
        self.poll_after=self.root.after(100,self.poll)
        self.load_sample()
        self.start_after=self.root.after(200,self.recognize)

    def label(self,parent,text,size=11,color=TEXT,bold=False,**kwargs):
        return tk.Label(parent,text=text,bg=parent.cget('bg'),fg=color,
                        font=('Segoe UI',size,'bold' if bold else 'normal'),**kwargs)

    def button(self,parent,text,command,primary=False):
        return tk.Button(parent,text=text,command=command,bg=ACCENT if primary else PANEL,
                         fg=BG if primary else TEXT,activebackground='#88f4d3' if primary else '#304460',
                         activeforeground=BG if primary else TEXT,disabledforeground='#667792',
                         relief='flat',bd=0,padx=15,pady=10,cursor='hand2',font=('Segoe UI',10,'bold'))

    def build_ui(self):
        header=tk.Frame(self.root,bg=BG)
        header.pack(fill='x',padx=26,pady=(20,8))
        self.label(header,'MNIST / NPU LAB',10,ACCENT,True).pack(anchor='w')
        self.label(header,'Draw a digit. See how the NPU processes it.',23,bold=True).pack(anchor='w',pady=(3,0))
        self.label(header,'Trained INT8 model  •  Recognition on PC  •  CPU / NPU measurement on RTL',10,MUTED).pack(anchor='w',pady=(4,0))
        toolbar=tk.Frame(self.root,bg=BG)
        toolbar.pack(fill='x',padx=26,pady=(4,14))
        self.model_box=ttk.Combobox(toolbar,textvariable=self.model,state='readonly',width=28,
                                  values=['MLP · 784 → 100 → 10','CNN · Conv 3×3 → Pool → FC10'])
        self.model_box.pack(side='left')
        self.model_box.bind('<<ComboboxSelected>>',self.changed_model)
        self.recognize_button=self.button(toolbar,'Recognize',self.recognize,True)
        self.recognize_button.pack(side='left',padx=(12,8))
        self.compare_button=self.button(toolbar,'Measure CPU / NPU · RTL',self.measure)
        self.compare_button.pack(side='left')
        self.cancel_button=self.button(toolbar,'Cancel measurement',self.cancel)
        self.cancel_button.pack(side='left',padx=8)
        self.cancel_button.configure(state='disabled')
        self.button(toolbar,'?',self.help).pack(side='right')
        body=tk.Frame(self.root,bg=BG)
        body.pack(fill='both',expand=True,padx=26)
        body.columnconfigure(0,minsize=355)
        body.columnconfigure(1,weight=1)
        body.rowconfigure(0,weight=1)
        left=tk.Frame(body,bg=CARD,padx=20,pady=16)
        left.grid(row=0,column=0,sticky='nsew',padx=(0,16))
        self.label(left,'01 / INPUT',10,BLUE,True).pack(anchor='w')
        self.label(left,'Draw a large digit 0–9 in the center',10,MUTED).pack(anchor='w',pady=(4,10))
        self.drawing=tk.Canvas(left,width=280,height=280,bg='#030712',highlightthickness=1,
                               highlightbackground='#33445e',cursor='pencil')
        self.drawing.pack()
        self.drawing.bind('<Button-1>',self.begin_stroke)
        self.drawing.bind('<B1-Motion>',self.stroke)
        self.drawing.bind('<ButtonRelease-1>',self.end_stroke)
        actions=tk.Frame(left,bg=CARD)
        actions.pack(fill='x',pady=(10,10))
        self.clear_button=self.button(actions,'Clear',self.clear)
        self.clear_button.pack(side='left',fill='x',expand=True,padx=(0,8))
        self.import_button=self.button(actions,'Open image…',self.import_image)
        self.import_button.pack(side='left',fill='x',expand=True)
        samples=tk.Frame(left,bg=CARD)
        samples.pack(fill='x')
        self.label(samples,'MNIST',10,MUTED).pack(side='left',padx=(0,9))
        self.sample_box=ttk.Combobox(samples,textvariable=self.digit,state='readonly',values=list(range(10)),width=3)
        self.sample_box.pack(side='left')
        self.sample_button=self.button(samples,'Sample / Next sample',self.next_sample)
        self.sample_button.pack(side='right')
        preview_row=tk.Frame(left,bg=CARD)
        preview_row.pack(fill='x',pady=(16,0))
        self.preview=tk.Canvas(preview_row,width=84,height=84,bg='#030712',highlightthickness=0)
        self.preview.pack(side='left')
        info=tk.Frame(preview_row,bg=CARD)
        info.pack(side='left',padx=13)
        self.label(info,'Tensor 28 × 28',11,bold=True).pack(anchor='w')
        self.input_info=self.label(info,'INT8 · 0…127',9,MUTED,justify='left')
        self.input_info.pack(anchor='w',pady=(5,0))
        right=tk.Frame(body,bg=BG)
        right.grid(row=0,column=1,sticky='nsew')
        prediction=tk.Frame(right,bg=CARD,padx=22,pady=12)
        prediction.pack(fill='x')
        prediction_header=tk.Frame(prediction,bg=CARD)
        prediction_header.pack(fill='x')
        self.label(prediction_header,'02 / RECOGNITION',10,BLUE,True).pack(side='left')
        self.prediction_source=self.label(prediction_header,'',9,MUTED)
        self.prediction_source.pack(side='right')
        predicted=tk.Frame(prediction,bg=CARD)
        predicted.pack(fill='x',pady=(0,5))
        self.prediction_label=self.label(predicted,'—',48,ACCENT,True)
        self.prediction_label.pack(side='left',padx=(0,22))
        self.scores=tk.Frame(predicted,bg=CARD)
        self.scores.pack(side='left',fill='x',expand=True)
        self.label(self.scores,'TOP 3 · LOGIT INT32',9,MUTED,True).pack(anchor='w')
        self.score_rows=[]
        for _ in range(3):
            row=self.label(self.scores,'—',11)
            row.pack(anchor='w',pady=2)
            self.score_rows.append(row)
        self.host_info=self.label(prediction,'Press Recognize to run the model on the current image.',9,MUTED,anchor='w',justify='left')
        self.host_info.pack(fill='x')
        benchmark=tk.Frame(right,bg=CARD,padx=22,pady=16)
        benchmark.pack(fill='both',expand=True,pady=(14,0))
        benchmark_header=tk.Frame(benchmark,bg=CARD)
        benchmark_header.pack(fill='x')
        self.label(benchmark_header,'03 / CPU VERSUS CPU + NPU',10,BLUE,True).pack(side='left')
        self.export_button=self.button(benchmark_header,'Save JSON…',self.export)
        self.export_button.configure(pady=5,padx=10,state='disabled')
        self.export_button.pack(side='right')
        self.measurement_info=self.label(benchmark,'Image not measured yet · CVA6 RTL @ 100 MHz',9,MUTED,anchor='w',justify='left')
        self.measurement_info.pack(fill='x',pady=(6,12))
        cards=tk.Frame(benchmark,bg=CARD)
        cards.pack(fill='x')
        self.metrics={}
        for i,(key,title,color) in enumerate([('cpu','CPU CVA6',BLUE),('npu','CPU + NPU',ACCENT),('speedup','CPU / NPU',ORANGE)]):
            card=tk.Frame(cards,bg=PANEL,padx=11,pady=7)
            card.pack(side='left',fill='both',expand=True,padx=(0,8 if i<2 else 0))
            self.label(card,title,9,MUTED,True).pack(anchor='w')
            metric=self.label(card,'—',17,color,True)
            metric.pack(anchor='w',pady=(5,0))
            detail=self.label(card,'not measured',8,MUTED)
            detail.pack(anchor='w',pady=(3,0))
            self.metrics[key]=(metric,detail)
        self.chart=tk.Canvas(benchmark,height=64,bg=CARD,highlightthickness=0)
        self.chart.pack(fill='x',pady=(12,4))
        self.chart.bind('<Configure>',lambda e:self.draw_chart())
        self.exact_info=self.label(benchmark,'Both modes use the same data and INT8 model.',10,MUTED,anchor='w',justify='left',wraplength=510)
        self.exact_info.pack(fill='x')
        self.phase_info=self.label(benchmark,'Whole-network measurement includes GEMM, pack/DMA/unpack and CPU postprocessing.',9,MUTED,anchor='w',justify='left',wraplength=510)
        self.phase_info.pack(fill='x',pady=(5,0))
        status_row=tk.Frame(benchmark,bg=CARD)
        status_row.pack(fill='x',pady=(10,0))
        self.progress=ttk.Progressbar(status_row,style='NPU.Horizontal.TProgressbar',mode='indeterminate',length=65)
        self.progress.pack(side='left',padx=(0,10))
        self.status_label=tk.Label(status_row,textvariable=self.status,bg=CARD,fg=MUTED,font=('Segoe UI',9),anchor='w',justify='left',wraplength=440)
        self.status_label.pack(side='left',fill='x',expand=True)
        footer=tk.Frame(self.root,bg=BG)
        footer.pack(fill='x',padx=26,pady=(10,12))
        self.label(footer,'RTL = hardware simulation; not a board measurement. PC simulation speed differs from inference time.',9,MUTED).pack(anchor='w')

    def selected_model(self):
        return 'cnn' if self.model.get().startswith('CNN') else 'mlp'

    def update_preview(self):
        photo=tk.PhotoImage(width=28,height=28)
        colors=['{'+' '.join('#{0:02x}{0:02x}{0:02x}'.format(v*2) for v in self.pixels[y*28:y*28+28])+'}' for y in range(28)]
        photo.put(' '.join(colors))
        self.preview_photo=photo.zoom(3)
        self.preview.delete('all')
        self.preview.create_image(0,0,image=self.preview_photo,anchor='nw')

    def reset_results(self):
        self.reference=None
        self.rtl_result=None
        self.prediction_label.configure(text='—')
        self.prediction_source.configure(text='not run')
        for row in self.score_rows:
            row.configure(text='—',fg=TEXT)
        for metric,detail in self.metrics.values():
            metric.configure(text='—')
            detail.configure(text='not measured')
        self.host_info.configure(text='Press Recognize to run the model on the current image.')
        self.measurement_info.configure(text='Image not measured yet · CVA6 RTL @ 100 MHz')
        self.exact_info.configure(text='Both modes use the same data and INT8 model.',fg=MUTED)
        self.phase_info.configure(text='Whole-network measurement includes GEMM, pack/DMA/unpack and CPU postprocessing.')
        self.export_button.configure(state='disabled')
        self.draw_chart()

    def clear(self):
        if self.busy:
            return
        self.ink.clear()
        self.pixels=[0]*784
        self.sample_index=None
        self.drawing.delete('all')
        self.reset_results()
        self.input_info.configure(text='INT8 · 0…127\nDraw a digit above')
        self.update_preview()
        self.status.set('Drawing cleared')

    def begin_stroke(self,event):
        if self.busy:
            return
        if self.sample_index is not None:
            self.clear()
        self.reset_results()
        self.last_point=(event.x,event.y)
        self.ink.line(event.x,event.y,event.x,event.y)
        self.drawing.create_oval(event.x-10,event.y-10,event.x+10,event.y+10,fill='white',outline='white')

    def stroke(self,event):
        if self.busy or self.last_point is None:
            return
        x,y=self.last_point
        nx,ny=max(0,min(279,event.x)),max(0,min(279,event.y))
        self.ink.line(x,y,nx,ny)
        self.drawing.create_line(x,y,nx,ny,fill='white',width=20,capstyle=tk.ROUND,smooth=True)
        self.last_point=(nx,ny)

    def end_stroke(self,event):
        if self.busy or self.last_point is None:
            return
        self.last_point=None
        self.pixels=self.ink.mnist()
        self.input_info.configure(text='INT8 · 0…127\nDrawing centered')
        self.update_preview()
        self.status.set('Drawing ready · press Recognize')

    def load_sample(self):
        self.ink.clear()
        self.pixels,self.sample_index=self.models.sample(int(self.digit.get()),self.sample_variant)
        self.update_preview()
        photo=tk.PhotoImage(width=28,height=28)
        photo.put(' '.join('{'+' '.join('#{0:02x}{0:02x}{0:02x}'.format(v*2) for v in self.pixels[y*28:y*28+28])+'}' for y in range(28)))
        self.sample_photo=photo.zoom(10)
        self.drawing.delete('all')
        self.drawing.create_image(0,0,image=self.sample_photo,anchor='nw')
        self.input_info.configure(text=f'INT8 · 0…127\nSample label: {self.digit.get()} / #{self.sample_index}')
        self.reset_results()
        self.status.set('MNIST image retains the original tensor without renormalization')

    def next_sample(self):
        if self.busy:
            return
        self.load_sample()
        self.sample_variant+=1
        self.recognize()

    def changed_model(self,event=None):
        if not self.busy:
            self.reset_results()
            self.recognize()

    def import_image(self):
        if self.busy:
            return
        path=filedialog.askopenfilename(title='Open digit image',filetypes=[('PNG / GIF / PGM images','*.png *.gif *.pgm *.ppm')])
        if not path:
            return
        try:
            image=tk.PhotoImage(file=path)
            w,h=image.width(),image.height()
            if w<1 or h<1:
                raise ValueError('Invalid image')
            # Auto polarity from image borders, then preserve aspect ratio.
            corners=[(0,0,0) if image.transparency_get(x,y) else image.get(x,y)
                     for x,y in [(0,0),(w-1,0),(0,h-1),(w-1,h-1)]]
            invert=sum(sum(rgb[:3])/3 for rgb in corners)/4>127
            self.clear()
            dw,dh=max(1,round(w*260/max(w,h))),max(1,round(h*260/max(w,h)))
            ox,oy=(280-dw)//2,(280-dh)//2
            for y in range(dh):
                for x in range(dw):
                    ix,iy=min(w-1,int(x*w/dw)),min(h-1,int(y*h/dh))
                    rgb=image.get(ix,iy)
                    value=round(.299*rgb[0]+.587*rgb[1]+.114*rgb[2])
                    self.ink.data[(oy+y)*280+ox+x]=0 if image.transparency_get(ix,iy) else (255-value if invert else value)
            self.pixels=self.ink.mnist()
            self.update_preview()
            photo=tk.PhotoImage(width=28,height=28)
            photo.put(' '.join('{'+' '.join('#{0:02x}{0:02x}{0:02x}'.format(v*2) for v in self.pixels[y*28:y*28+28])+'}' for y in range(28)))
            self.import_photo=photo.zoom(10)
            self.drawing.create_image(0,0,image=self.import_photo,anchor='nw')
            self.input_info.configure(text='INT8 · 0…127\nImage normalized')
            self.status.set('Opened '+Path(path).name)
            self.recognize()
        except Exception as error:
            messagebox.showerror('Cannot open image',str(error))

    def set_busy(self,value,rtl=False):
        self.busy=value
        for button in (self.recognize_button,self.compare_button,self.clear_button,self.import_button,self.sample_button):
            button.configure(state='disabled' if value else 'normal')
        self.model_box.configure(state='disabled' if value else 'readonly')
        self.sample_box.configure(state='disabled' if value else 'readonly')
        self.cancel_button.configure(state='normal' if value and rtl else 'disabled')
        self.export_button.configure(state='normal' if not value and self.reference else 'disabled')
        if value:
            self.progress.start(12)
            self.job_started=time.monotonic()
        else:
            self.progress.stop()

    @staticmethod
    def cached(reference):
        paths=[*(HERE/'runs').glob('*/result.json'),*(HERE/'benchmarks').glob('*/*/result.json')]
        for path in sorted(paths,key=lambda p:p.stat().st_mtime,reverse=True):
            try:
                data=json.loads(path.read_text(encoding='utf-8'))
                if data.get('status')=='PASS' and data.get('model')==reference['model'] and data.get('input_sha256')==reference['input_sha256']:
                    return validate_result(path)
            except (OSError,ValueError,KeyError):
                continue
        return None

    def recognize(self):
        if self.busy:
            return
        if not any(self.pixels):
            self.status.set('Draw a digit or select a sample image.')
            return
        pixels,model=list(self.pixels),self.selected_model()
        self.set_busy(True)
        self.status.set('Running the INT8 reference on the PC CPU…')
        models,events=self.models,self.events
        def work():
            try:
                result,_=models.infer(pixels,model)
                events.put(('reference',result))
                cached=App.cached(result)
                if cached:
                    events.put(('rtl',cached))
                events.put(('done','Recognition complete · you can remeasure CPU/NPU for this image.'))
            except Exception as error:
                events.put(('error',str(error)))
        threading.Thread(target=work,daemon=True).start()

    def show_reference(self,result):
        self.reference=result
        self.prediction_label.configure(text=str(result['prediction']))
        self.prediction_source.configure(text='Python reference on PC',fg=MUTED)
        ranked=sorted(enumerate(result['logits']),key=lambda t:t[1],reverse=True)
        for row,(digit,logit) in zip(self.score_rows,ranked[:3]):
            row.configure(text=f'{digit}     {number(logit)}',fg=ACCENT if digit==result['prediction'] else TEXT)
        correct=''
        if self.sample_index is not None:
            correct=' · matches sample label' if result['prediction']==self.models.labels[self.sample_index] else ' · DIFFERS from sample label'
        self.host_info.configure(text=f'INT8 reference on PC: {number(result["host_ms"],1)} ms{correct}\nLogits are raw scores, not probabilities.')

    def measure(self):
        if self.busy:
            return
        if not any(self.pixels):
            self.status.set('Draw a digit or select a sample image.')
            return
        folder=HERE/'runs'/(datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid.uuid4().hex[:6])
        folder.mkdir(parents=True)
        request=dict(model=self.selected_model(),pixels=list(self.pixels))
        (folder/'request.json').write_text(json.dumps(request),encoding='utf-8')
        self.run_folder=folder
        self.set_busy(True,True)
        self.status.set('Starting WSL · measurement may take a few minutes; the interface remains responsive.')
        self.measurement_info.configure(text='Taking a new whole-network measurement on CVA6 / NPU RTL…')
        models,events=self.models,self.events
        def work():
            try:
                reference,_=models.infer(request['pixels'],request['model'])
                events.put(('reference',reference))
                relative=folder.relative_to(HERE).as_posix()
                args=['wsl.exe','-d','Ubuntu','--cd',str(HERE),'--','python3','rtl_backend.py',
                      '--request',relative+'/request.json','--out',relative]
                flags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
                with (folder/'worker.log').open('w',encoding='utf-8') as log:
                    process=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                                             text=True,encoding='utf-8',errors='replace',creationflags=flags)
                    for line in process.stdout:
                        log.write(line)
                        log.flush()
                        if line.startswith('PROGRESS|'):
                            events.put(('progress',line.split('|',1)[1].strip()))
                    code=process.wait()
                if (folder/'cancel_requested').exists():
                    events.put(('done','Measurement cancelled.'))
                    return
                if code:
                    detail=(folder/'worker.log').read_text(encoding='utf-8',errors='replace')[-2500:]
                    raise RuntimeError('The RTL backend could not run.\nCheck Ubuntu WSL and the RISC-V compiler.\n\n'+detail)
                events.put(('rtl',validate_result(folder/'result.json')))
                events.put(('done','PASS · CPU and NPU match all 5 tensors from the independent golden reference.'))
            except Exception as error:
                logging.exception('RTL measurement')
                events.put(('error',str(error)))
        threading.Thread(target=work,daemon=True).start()

    def show_rtl(self,result):
        if self.reference and (result['model']!=self.reference['model'] or result['input_sha256']!=self.reference['input_sha256']):
            return
        self.rtl_result=result
        self.prediction_label.configure(text=str(result['executions']['npu']['prediction']))
        self.prediction_source.configure(text='Verified CPU+NPU RTL result',fg=ACCENT)
        for key in ('cpu','npu'):
            row=result['executions'][key]
            self.metrics[key][0].configure(text=number(row['inference_ms'],3)+' ms')
            self.metrics[key][1].configure(text=number(row['cycles'])+' cycle')
        speedup=result['speedup']
        self.metrics['speedup'][0].configure(text=number(speedup,2)+'×')
        self.metrics['speedup'][1].configure(text='NPU is faster' if speedup>=1 else 'NPU is slower than CPU')
        date=datetime.fromisoformat(result['finished_utc']).astimezone(timezone(timedelta(hours=7))).strftime('%d/%m %H:%M')
        self.measurement_info.configure(text=f'Saved RTL measurement: {date} (UTC+7) · {result["model"].upper()} · 100 MHz simulated')
        macs=result['executions']['npu']['execution']['audit_mac_events']
        self.exact_info.configure(text=f'✓ CPU = NPU = golden · 5 tensors · PEs performed {number(macs)} MAC.',fg=ACCENT)
        p=result['executions']['npu']['phases']
        self.phase_info.configure(text=f'CPU+NPU: GEMM1 {number(p["gemm1"]/100000,2)} ms · postprocessing {number(p["cpu_postprocess"]/100000,2)} ms · GEMM2 {number(p["gemm2"]/100000,2)} ms.\nGEMM includes pack A, DMA, polling and unpack; B is prepacked.')
        self.draw_chart()

    def draw_chart(self):
        self.chart.delete('all')
        width=max(250,self.chart.winfo_width())
        if not self.rtl_result:
            self.chart.create_text(0,30,anchor='w',text='Press “Measure CPU / NPU · RTL” to measure this image.',fill=MUTED,font=('Segoe UI',9))
            return
        maximum=max(self.rtl_result['executions'][key]['cycles'] for key in ('cpu','npu'))
        for i,(key,label,color) in enumerate([('cpu','CPU',BLUE),('npu','CPU+NPU',ACCENT)]):
            y=5+i*28
            self.chart.create_text(0,y+8,anchor='w',text=label,fill=MUTED,font=('Segoe UI',9))
            self.chart.create_rectangle(80,y,width-5,y+16,fill=PANEL,outline='')
            extent=(width-85)*self.rtl_result['executions'][key]['cycles']/maximum
            self.chart.create_rectangle(80,y,80+extent,y+16,fill=color,outline='')

    def cancel(self):
        if self.run_folder and self.busy:
            (self.run_folder/'cancel_requested').touch()
            self.status.set('Stopping the simulator, retaining logs…')
            self.cancel_button.configure(state='disabled')

    def poll(self):
        if self.closing:
            return
        try:
            while True:
                kind,payload=self.events.get_nowait()
                if kind=='reference':
                    self.show_reference(payload)
                elif kind=='rtl':
                    self.show_rtl(payload)
                elif kind=='progress':
                    self.status.set(payload+' · '+number(time.monotonic()-self.job_started)+' s waiting on PC')
                elif kind=='done':
                    self.set_busy(False)
                    if self.rtl_result:
                        self.show_rtl(self.rtl_result)
                    else:
                        self.measurement_info.configure(text='Image not measured yet · CVA6 RTL @ 100 MHz')
                    self.status.set(payload)
                elif kind=='error':
                    self.set_busy(False)
                    if self.rtl_result:
                        self.show_rtl(self.rtl_result)
                    else:
                        self.measurement_info.configure(text='No RTL measurement for this image yet.')
                    self.status.set('Error · see app.log / runs/*/worker.log')
                    messagebox.showerror('MNIST NPU Lab',payload,parent=self.root)
        except queue.Empty:
            pass
        self.poll_after=self.root.after(100,self.poll)

    def export(self):
        if not self.reference:
            return
        path=filedialog.asksaveasfilename(title='Save MNIST report',defaultextension='.json',
                                        initialfile='mnist_'+self.selected_model()+'.json',filetypes=[('JSON','*.json')])
        if path:
            data=dict(exported_utc=datetime.now(timezone.utc).isoformat(),pixels=self.pixels,
                      sample_index=self.sample_index,reference=self.reference,rtl=self.rtl_result)
            Path(path).write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
            self.status.set('Saved '+str(path))

    def help(self):
        messagebox.showinfo('How to run the demo',
            '1. Select a sample image or draw a large digit in the canvas.\n'
            '2. Press Recognize: run the INT8 reference model on the PC.\n'
            '3. Press Measure CPU / NPU: run both modes afresh on CVA6 RTL through WSL. This may take a few minutes.\n'
            '4. View latency, cycles and CPU/NPU; save a JSON report as needed.\n\n'
            'Saved RTL measurements appear only when the image, model and source hashes match. '
            'RTL simulation is not an FPGA board measurement. '
            'The model was trained on MNIST; freehand drawings may be misclassified.',parent=self.root)

    def callback_error(self,kind,value,tb):
        logging.error('Tk callback',exc_info=(kind,value,tb))
        messagebox.showerror('Interface error',str(value),parent=self.root)

    def close(self):
        self.cancel()
        self.closing=True
        self.progress.stop()
        for callback in (self.poll_after,self.start_after):
            try:
                self.root.after_cancel(callback)
            except tk.TclError:
                pass
        self.root.report_callback_exception=lambda *args:None
        for name in ('preview_photo','sample_photo','import_photo'):
            if hasattr(self,name):
                setattr(self,name,None)
        self.root.destroy()
        self.model=self.digit=self.status=None


def main():
    logging.basicConfig(filename=HERE/'app.log',level=logging.INFO,encoding='utf-8',
                        format='%(asctime)s %(levelname)s %(message)s')
    root=tk.Tk()
    try:
        App(root)
        root.mainloop()
    except Exception as error:
        logging.exception('Startup')
        messagebox.showerror('Cannot open MNIST NPU Lab',str(error),parent=root)
        root.destroy()
        raise


if __name__=='__main__':
    main()
