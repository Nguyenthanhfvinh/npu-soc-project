"""Check boundary selection never cuts unmatched or combinational state aliases."""
import copy
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from eqy_boundaries import select_boundaries,match_rules


class BoundaryTests(unittest.TestCase):
    def model(self):
        return dict(modules=dict(tiny=dict(ports={'d':dict(direction='input',bits=[1]),
            'o':dict(direction='output',bits=[4])},
            cells={'ff':dict(type='$_DFF_P_',connections={'Q':[2,3]},port_directions={'Q':'output'}),
                   'comb':dict(type='$_NOT_',connections={'A':[2],'Y':[4]},
                               port_directions={'A':'input','Y':'output'})},
            netnames={'q':dict(bits=[2,3]),'alias':dict(bits=[4]),'d':dict(bits=[1]),
                      'o':dict(bits=[4]),'mixed':dict(bits=[2,4]),'word[0]':dict(bits=[2,'0'])})))

    def test_selects_only_common_state_and_all_ports(self):
        model=self.model();value=select_boundaries(model,model,'tiny')
        self.assertEqual(value['names'],['d','o','q'])
        self.assertEqual(value['omitted_overlapping_state_aliases'],1)

    def test_excludes_reencoded_combinational_alias(self):
        gold=self.model();gate=copy.deepcopy(gold)
        gate['modules']['tiny']['netnames']['q']['bits']=[4,4]
        self.assertNotIn('q',select_boundaries(gold,gate,'tiny')['names'])

    def test_rejects_missing_top_output(self):
        gold=self.model();gate=copy.deepcopy(gold);del gate['modules']['tiny']['ports']['o']
        with self.assertRaises(ValueError):select_boundaries(gold,gate,'tiny')

    def test_regex_escapes_array_identifiers_and_disables_other_matches(self):
        model=self.model();del model['modules']['tiny']['netnames']['q']
        text=match_rules(select_boundaries(model,model,'tiny'),'tiny')
        self.assertIn(r'final-gold-match /^word\[0\]$/',text)
        self.assertIn('gold-nomatch *\n',text)
        self.assertNotIn('bind ',text)

    def test_never_cuts_a_top_output_state_alias_again(self):
        model=self.model();model['modules']['tiny']['ports']['o']['bits']=[2,3]
        self.assertEqual(select_boundaries(model,model,'tiny')['state_wires'],[])

    def test_binds_only_overlapping_top_outputs(self):
        model=self.model();model['modules']['tiny']['ports']['also_o']=dict(direction='output',bits=[4])
        value=select_boundaries(model,model,'tiny')
        self.assertEqual(value['output_bindings'],['also_o','o'])
        self.assertIn('bind /^also_o$/',match_rules(value,'tiny'))

    def test_amends_combinational_outputs_but_preserves_registered_outputs(self):
        model=self.model();value=select_boundaries(model,model,'tiny')
        self.assertEqual(value['output_amendments'],['o'])
        self.assertIn('amend /^o$/',match_rules(value,'tiny'))
        model['modules']['tiny']['ports']['o']['bits']=[2,3]
        model['modules']['tiny']['netnames']['o']['bits']=[2,3]
        self.assertEqual(select_boundaries(model,model,'tiny')['output_amendments'],[])

    def test_retains_primary_input_control_definitions_in_consumers(self):
        model=self.model();model['modules']['tiny']['cells']['comb']['connections']['A']=[1]
        self.assertEqual(select_boundaries(model,model,'tiny')['output_amendments'],['o'])
        self.assertIn('o',select_boundaries(model,model,'tiny')['names'])

    def test_retains_unknown_output_definition_and_its_proof_obligation(self):
        model=self.model();model['modules']['tiny']['cells']['comb']['connections']['A']=['x']
        self.assertEqual(select_boundaries(model,model,'tiny')['output_amendments'],['o'])
        self.assertIn('o',select_boundaries(model,model,'tiny')['names'])


    def test_prefers_lane_registers_to_a_wide_bus_alias(self):
        model=self.model();module=model['modules']['tiny'];bits=list(range(100,228))
        module['cells']['ff']['connections']['Q']=bits
        module['cells']['comb']['connections']['A']=[100]
        module['netnames']={'d':dict(bits=[1]),'o':dict(bits=[4]),
                            'packed_q':dict(bits=bits),'lane0':dict(bits=bits[:64]),
                            'lane1':dict(bits=bits[64:])}
        selected=select_boundaries(model,model,'tiny')
        self.assertEqual(selected['state_wires'],['lane0','lane1'])
        self.assertEqual(set(selected['ports']),{'d','o'})

    def test_keeps_wide_state_if_no_smaller_alias_exists(self):
        model=self.model();module=model['modules']['tiny'];bits=list(range(100,228))
        module['cells']['ff']['connections']['Q']=bits
        module['cells']['comb']['connections']['A']=[100]
        module['netnames']={'d':dict(bits=[1]),'o':dict(bits=[4]),'packed_q':dict(bits=bits)}
        self.assertEqual(select_boundaries(model,model,'tiny')['state_wires'],['packed_q'])

    def test_preserves_state_with_unconnected_upper_bits_and_gate_output_alias(self):
        gold=self.model();gate=copy.deepcopy(gold)
        gold['modules']['tiny']['netnames']['q']['bits']=[2,3,99]
        gate['modules']['tiny']['netnames']['q']['bits']=[2,3,99]
        gate['modules']['tiny']['ports']['o']['bits']=[3]
        gate['modules']['tiny']['netnames']['o']['bits']=[3]
        selected=select_boundaries(gold,gate,'tiny')
        self.assertEqual(selected['state_wires'],['q'])
        self.assertEqual(selected['output_amendments'],['o'])
        rules=match_rules(selected,'tiny')
        self.assertIn('iopadmap -bits -outpad $_BUF_ A:Y o:o\n',rules)
        self.assertIn('select -set keep_bounds w:q;',rules)


if __name__=='__main__':unittest.main()
