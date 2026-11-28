"""Reject changed cell functions, missing routed cells and relabeled PVT data."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from corner_models import validate_corners, declarations, validate_upstream_typical


def library(voltage=1.1,temperature=25,condition='typical'):
    return f'''library(x) {{ nom_voltage:{voltage}; nom_temperature:{temperature};
nom_process:1; default_operating_conditions:{condition};
cell(BUF_X1) {{ pin(A) {{direction:input;}} pin(Z) {{direction:output;function:"A";}} }}
cell(DFF_X1) {{ ff(IQ,IQN) {{clocked_on:"CK";next_state:"D";}}
pin(CK) {{direction:input;clock:true;}} pin(D) {{direction:input;}}
pin(Q) {{direction:output;function:"IQ";}} }} }}'''


class CornerControls(unittest.TestCase):
    def setUp(self):
        self.base=library()
        self.corners=dict(typ=self.base,slow=library(.95,125,'slow'),fast=library(1.25,0,'fast'))

    def test_accepts_distinct_pvt_with_same_logic(self):
        result=validate_corners(self.base,self.corners,{'BUF_X1','DFF_X1'})
        self.assertEqual(result['slow']['temperature_c'],125)

    def test_rejects_relabeled_typical_as_fast(self):
        self.corners['fast']=self.base
        with self.assertRaisesRegex(ValueError,'PVT'): validate_corners(self.base,self.corners,{'BUF_X1'})

    def test_rejects_missing_routed_cell(self):
        self.corners['slow']=self.corners['slow'].replace('BUF_X1','OTHER_X1')
        with self.assertRaisesRegex(ValueError,'lacks routed'): validate_corners(self.base,self.corners,{'BUF_X1'})

    def test_rejects_changed_combinational_function(self):
        self.corners['fast']=self.corners['fast'].replace('function:"A"','function:"!A"')
        with self.assertRaisesRegex(ValueError,'declaration differs'): validate_corners(self.base,self.corners,{'BUF_X1'})

    def test_rejects_changed_sequential_function(self):
        self.corners['slow']=self.corners['slow'].replace('next_state:"D"','next_state:"!D"')
        with self.assertRaisesRegex(ValueError,'declaration differs'): validate_corners(self.base,self.corners,{'DFF_X1'})

    def test_ignores_comment_braces_and_decoy_cells(self):
        self.assertEqual(declarations('/* } cell(fake) { */'+self.base),declarations(self.base))

    def test_accepts_only_unused_physical_tap_difference(self):
        canonical=self.base.rstrip()[:-1]+'cell(TAPCELL_X1) {area:0.2; pg_pin(VDD) {pg_type:primary_power;} } }'
        validate_upstream_typical(canonical,self.base)

    def test_rejects_typical_characterization_change(self):
        changed=self.base.replace('direction:input;','direction:input; capacitance:0.99;',1)
        with self.assertRaisesRegex(ValueError,'characterization differs'):
            validate_upstream_typical(self.base,changed)


if __name__=='__main__': unittest.main()
