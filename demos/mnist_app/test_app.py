"""Useful local checks: model binding, drawing preprocessing, cache and GUI state."""
import json
import gc
from pathlib import Path
import shutil
import tempfile
import time
import tkinter as tk
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from model import HERE, Models
from preprocess import Ink
from rtl_backend import validate_result
from app import App


class DrawingTests(unittest.TestCase):
    def test_blank_is_not_a_digit(self):
        self.assertEqual(Ink().mnist(),[0]*784)
        with self.assertRaises(ValueError):
            Models().infer([0]*784)

    def test_translation_normalizes_to_same_tensor(self):
        first,second=Ink(),Ink()
        first.line(40,30,80,140)
        second.line(140,100,180,210)
        self.assertEqual(first.mnist(),second.mnist())
        tensor=first.mnist()
        self.assertEqual(len(tensor),784)
        self.assertTrue(all(0<=x<=127 for x in tensor))
        mass=sum(tensor)
        cx=sum((i%28)*x for i,x in enumerate(tensor))/mass
        cy=sum((i//28)*x for i,x in enumerate(tensor))/mass
        self.assertLess(abs(cx-13.5),.6)
        self.assertLess(abs(cy-13.5),.6)

    def test_sample_binding_and_drawn_seven(self):
        models=Models()
        for digit in range(10):
            pixels,index=models.sample(digit)
            self.assertEqual(models.labels[index],digit)
            self.assertEqual(len(pixels),784)
        ink=Ink()
        ink.line(80,65,205,65)
        ink.line(205,65,110,225)
        for model in ('mlp','cnn'):
            result,_=models.infer(ink.mnist(),model)
            self.assertEqual(result['prediction'],7)

    def test_ground_truth_label_is_not_used_for_prediction(self):
        models=Models()
        pixels,index=models.sample(7)
        models.labels[index]=0
        for model in ('mlp','cnn'):
            result,_=models.infer(pixels,model)
            self.assertEqual(result['prediction'],7)


class EvidenceTests(unittest.TestCase):
    def test_both_networks_have_actual_cpu_and_npu_evidence(self):
        for model in ('mlp','cnn'):
            record=validate_result(HERE/'runs'/('validation_'+model)/'result.json')
            self.assertEqual(record['model'],model)
            self.assertEqual(record['reference']['prediction'],7)
            self.assertEqual(len(record['executions']['cpu']['tensor_sha256']),5)
            self.assertEqual(record['executions']['cpu']['execution']['npu_write_beats'],0)
            self.assertGreater(record['executions']['npu']['execution']['npu_write_beats'],0)
            self.assertEqual(record['executions']['npu']['execution']['audit_mac_events'],79400 if model=='mlp' else 62192)
            self.assertEqual(record['executions']['cpu']['execution']['audit_mac_events'],0)

    def test_modified_cycle_summary_is_rejected(self):
        source=HERE/'runs/validation_mlp'
        with tempfile.TemporaryDirectory(prefix='mnist_evidence_') as folder:
            target=Path(folder)
            for path in source.iterdir():
                if path.is_file():
                    shutil.copyfile(path,target/path.name)
            path=target/'result.json'
            record=json.loads(path.read_text(encoding='utf-8'))
            record['executions']['npu']['cycles']+=1
            path.write_text(json.dumps(record),encoding='utf-8')
            with self.assertRaises(ValueError):
                validate_result(path)

    def test_semantic_tampering_and_omitted_evidence_are_rejected(self):
        source=HERE/'runs/validation_mlp'
        with tempfile.TemporaryDirectory(prefix='mnist_semantics_') as folder:
            target=Path(folder)
            for path in source.iterdir():
                if path.is_file():
                    shutil.copyfile(path,target/path.name)
            path=target/'result.json'
            original=path.read_text(encoding='utf-8')
            for mutation in ('prediction','phase','tensor_hash','clock','inventory','pe_counter','rtl_source','pixels'):
                with self.subTest(mutation=mutation):
                    record=json.loads(original)
                    row=record['executions']['npu']
                    if mutation=='prediction':row['prediction']=(row['prediction']+1)%10
                    elif mutation=='phase':row['phases']['preprocess']+=1;row['phases']['gemm1']-=1
                    elif mutation=='tensor_hash':row['tensor_sha256']['fc1.raw']='0'*64
                    elif mutation=='clock':record['clock_hz']=1_000_000
                    elif mutation=='inventory':record['artifacts_sha256']={}
                    elif mutation=='pe_counter':row['execution']['audit_mac_events']=0
                    elif mutation=='rtl_source':record['sources_sha256']['p4/rtl/npu_pe.sv']='0'*64
                    elif mutation=='pixels':record['pixels'][0]^=1
                    path.write_text(json.dumps(record),encoding='utf-8')
                    with self.assertRaises(ValueError):
                        validate_result(path)


class GuiTests(unittest.TestCase):
    def setUp(self):
        self.root=tk.Tk()
        self.root.withdraw()
        self.app=App(self.root)
        self.wait_ready()

    def wait_ready(self):
        until=time.monotonic()+15
        # Let the initial after(200) recognition run before checking busy.
        time.sleep(.25)
        self.root.update()
        while self.app.busy and time.monotonic()<until:
            self.root.update()
            time.sleep(.03)
        self.root.update()
        self.assertFalse(self.app.busy)

    def tearDown(self):
        self.app.close()
        self.app=None
        self.root=None
        gc.collect()

    def test_startup_shows_real_cached_mlp_and_drawing_invalidates_it(self):
        self.assertEqual(self.app.reference['prediction'],7)
        self.assertIsNotNone(self.app.rtl_result)
        self.assertEqual(self.app.rtl_result['model'],'mlp')
        self.assertIn('NPU RTL',self.app.prediction_source.cget('text'))
        self.app.begin_stroke(SimpleNamespace(x=90,y=65))
        self.app.stroke(SimpleNamespace(x=200,y=65))
        self.app.stroke(SimpleNamespace(x=110,y=220))
        self.app.end_stroke(SimpleNamespace(x=110,y=220))
        self.assertIsNone(self.app.rtl_result)
        self.assertIsNone(self.app.reference)
        self.assertIsNone(self.app.sample_index)
        self.assertTrue(any(self.app.pixels))
        self.app.recognize()
        self.wait_ready()
        self.assertEqual(self.app.reference['prediction'],7)

    def test_model_change_and_clear_do_not_keep_old_timings(self):
        self.app.model.set('CNN · Conv 3×3 → Pool → FC10')
        self.app.changed_model()
        self.wait_ready()
        self.assertEqual(self.app.reference['model'],'cnn')
        self.assertEqual(self.app.rtl_result['model'],'cnn')
        self.app.clear()
        self.assertIsNone(self.app.rtl_result)
        self.assertIsNone(self.app.reference)
        self.assertFalse(any(self.app.pixels))
        self.app.recognize()
        self.assertFalse(self.app.busy)

    def test_import_white_background_png_and_export(self):
        with tempfile.TemporaryDirectory(prefix='mnist_ui_') as folder:
            image=tk.PhotoImage(master=self.root,width=280,height=280)
            image.put('white',to=(0,0,280,280))
            image.put('black',to=(70,55,210,75))
            for y in range(65,225):
                x=round(200-(y-65)*.6)
                image.put('black',to=(x-10,y,x+10,y+1))
            path=Path(folder)/'seven.png'
            image.write(str(path),format='png')
            with patch('app.filedialog.askopenfilename',return_value=str(path)):
                self.app.import_image()
            self.wait_ready()
            self.assertEqual(self.app.reference['prediction'],7)
            self.assertIsNone(self.app.rtl_result)
            report=Path(folder)/'report.json'
            with patch('app.filedialog.asksaveasfilename',return_value=str(report)):
                self.app.export()
            data=json.loads(report.read_text(encoding='utf-8'))
            self.assertEqual(data['reference']['prediction'],7)
            self.assertEqual(data['pixels'],self.app.pixels)
            self.assertIsNone(data['rtl'])
            del image


if __name__=='__main__':
    unittest.main(verbosity=2)
