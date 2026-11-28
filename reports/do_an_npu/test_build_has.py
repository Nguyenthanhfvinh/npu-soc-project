"""Negative controls for stale sources, mismatched PDF and corrupted CSR rows."""
import importlib.util
import json
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED
import xml.etree.ElementTree as ET

LOCATION=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('has_builder',LOCATION/'build_has.py')
b=importlib.util.module_from_spec(spec); spec.loader.exec_module(b)


class RenderBindingControls(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup)
        self.root=Path(folder.name); self.here=self.root/'reports/has'
        self.here.mkdir(parents=True); (self.root/'rtl').mkdir()
        (self.root/'rtl/top.sv').write_text('module top; endmodule')
        for name in ('build_has.py','render_has_figures.ps1','export_has_pdf.ps1'):
            (self.here/name).write_text('fixture generator')
        (self.here/'has_assets').mkdir()
        (self.here/'has_assets/diagram.svg').write_text('<svg/>')
        (self.here/f'{b.STEM}.md').write_text('source text')
        (self.here/f'{b.STEM}.html').write_text('<p>body text</p>')
        (self.here/f'{b.STEM}.pdf').write_bytes(b'%PDF-fixture')
        self.write_doc('body text','1')
        patches=patch.multiple(b,ROOT=self.root,HERE=self.here,ASSETS=self.here/'has_assets',
                              SOURCES={'S1':('fixture',['rtl/top.sv'])})
        patches.start(); self.addCleanup(patches.stop)
        b.save_source_snapshot()
        self.render=dict(source_snapshot_sha256=b.digest(self.here/'HAS_SOURCE_SNAPSHOT.json'),
            docx_sha256=b.digest(self.here/f'{b.STEM}.docx'),
            pdf_sha256=b.digest(self.here/f'{b.STEM}.pdf'),renderer='Microsoft Word',pages=1)
        self.save_render()

    def write_doc(self,body,page):
        document=f'''<w:document xmlns:w="{b.NS['w']}"><w:body>
<w:p><w:pPr><w:pStyle w:val="TOC1"/></w:pPr><w:r><w:t>Heading {page}</w:t></w:r></w:p>
<w:p><w:r><w:t>{body}</w:t></w:r></w:p></w:body></w:document>'''
        with ZipFile(self.here/f'{b.STEM}.docx','w',ZIP_DEFLATED) as archive:
            archive.writestr('word/document.xml',document)

    def save_render(self):
        (self.here/'HAS_RENDER_RESULT.json').write_text(json.dumps(self.render))

    def test_accepts_unchanged_binding(self):
        b.verify_render_binding()

    def test_rejects_changed_source(self):
        (self.root/'rtl/top.sv').write_text('changed RTL')
        with self.assertRaisesRegex(ValueError,'source changed'): b.verify_render_binding()

    def test_rejects_changed_manuscript(self):
        (self.here/f'{b.STEM}.md').write_text('changed manuscript')
        with self.assertRaisesRegex(ValueError,'source changed'): b.verify_render_binding()

    def test_rejects_changed_word_body_even_with_new_export_hash(self):
        self.write_doc('corrupted body','1')
        self.render['docx_sha256']=b.digest(self.here/f'{b.STEM}.docx'); self.save_render()
        with self.assertRaisesRegex(ValueError,'body/table content'): b.verify_render_binding()

    def test_accepts_word_page_field_updates(self):
        self.write_doc('body text','2')
        self.render['docx_sha256']=b.digest(self.here/f'{b.STEM}.docx'); self.save_render()
        b.verify_render_binding()

    def test_rejects_changed_pdf(self):
        (self.here/f'{b.STEM}.pdf').write_bytes(b'%PDF-another-export')
        with self.assertRaisesRegex(ValueError,'changed after export'): b.verify_render_binding()

    def test_rejects_pdf_from_other_build(self):
        self.render['source_snapshot_sha256']='0'*64; self.save_render()
        with self.assertRaisesRegex(ValueError,'does not belong'): b.verify_render_binding()

    def test_check_rejects_changed_render_metadata(self):
        b.manifest((0,0))
        self.render['pages']=2; self.save_render()
        with patch.object(sys,'argv',['build_has.py','--check']), \
             self.assertRaisesRegex(ValueError,'render metadata changed'):
            b.main()


class DocumentControls(unittest.TestCase):
    def test_rejects_corrupted_csr_offset(self):
        root=LOCATION.parents[1]
        abi=json.loads((root/'p2/01_register_abi_interfaces/spec/npu_csr_abi.json').read_text())
        with ZipFile(LOCATION/f'{b.STEM}.docx') as original:
            files={name:original.read(name) for name in original.namelist()}
        document=ET.fromstring(files['word/document.xml']); changed=False
        for table in document.findall('.//w:tbl',b.NS):
            rows=table.findall('w:tr',b.NS)
            headings=[''.join(t.text or '' for t in cell.findall('.//w:t',b.NS))
                      for cell in rows[0].findall('w:tc',b.NS)]
            if headings and headings[0]=='Offset':
                offset=rows[1].find('w:tc',b.NS).find('.//w:t',b.NS)
                offset.text='0xDEAD'; changed=True; break
        self.assertTrue(changed,'Fixture CSR table missing')
        files['word/document.xml']=ET.tostring(document)
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder)
            with ZipFile(folder/f'{b.STEM}.docx','w',ZIP_DEFLATED) as archive:
                for name,value in files.items(): archive.writestr(name,value)
            with patch.object(b,'HERE',folder), self.assertRaises(ValueError): b.validate(abi)


if __name__=='__main__': unittest.main()
