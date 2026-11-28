"""Match only top ports and common named sequential outputs, before async2sync.

An internal combinational alias is not a valid independent state boundary.
Excluding it does not remove any top output from the equivalence obligation.
"""
import re


def frontend_tail(snapshot,ilang):
    # Snapshot physical sequential outputs before async2sync adds reset muxes.
    return [f'write_json {snapshot}','async2sync','opt_clean',f'write_rtlil {ilang}']


def sequential_bits(module):
    state_bits=set()
    for cell in module['cells'].values():
        kind=cell['type'].lower()
        if 'dff' in kind or 'latch' in kind:
            state_bits.update(bit for bit in cell['connections'].get('Q', []) if isinstance(bit,int))
    return state_bits


def sequential_wires(module):
    state_bits=sequential_bits(module)
    return {name for name,wire in module['netnames'].items()
            if any(isinstance(bit,int) and bit in state_bits for bit in wire['bits'])
            and all(bit in state_bits if isinstance(bit,int) else bit in ('0','1') for bit in wire['bits'])}


def state_decoded_outputs(module,cut_bits):
    """Small reference control decodes, not external transactions or data muxes.

    Amendment copies definitions, not assumptions. Bounding the cone avoids
    recursively duplicating DDR/recovery logic into every datapath partition.
    A skipped candidate still has its mandatory top-output proof obligation.
    """
    drivers={}
    for name,cell in module['cells'].items():
        if 'dff' in cell['type'].lower() or 'latch' in cell['type'].lower():continue
        directions=cell.get('port_directions',{})
        inputs=[b for p,bits in cell['connections'].items() if directions.get(p)=='input' for b in bits]
        unknown=any(not isinstance(b,int) and b not in ('0','1') for b in inputs)
        dependencies={b for b in inputs if isinstance(b,int)}
        for p,bits in cell['connections'].items():
            if directions.get(p)!='output':continue
            for bit in bits:
                if isinstance(bit,int):
                    drivers[bit]=None if unknown or bit in drivers else (name,dependencies)
    result=set()
    for name,port in module['ports'].items():
        dynamic={b for b in port['bits'] if isinstance(b,int)}
        if port['direction']!='output' or not dynamic or len(dynamic)>8 or len(port['bits'])>32:continue
        seen=set();active=set();cells=set()
        def visit(bit):
            if bit in cut_bits or bit in seen:return True
            if bit in active or not drivers.get(bit):return False
            cell,dependencies=drivers[bit];cells.add(cell)
            if len(cells)>64:return False
            active.add(bit)
            if not all(visit(b) for b in dependencies):return False
            active.remove(bit);seen.add(bit);return True
        if all(visit(bit) for bit in dynamic):result.add(name)
    return result


def select_boundaries(gold,gate,top):
    g=gold['modules'][top];h=gate['modules'][top]
    ports=lambda m:{n:(p['direction'],len(p['bits'])) for n,p in m['ports'].items()}
    if ports(g)!=ports(h) or not any(p['direction']=='output' for p in g['ports'].values()):
        raise ValueError('Top port interface differs or has no outputs')
    gold_states=sequential_wires(g);gate_states=sequential_wires(h)
    states=gold_states&gate_states
    states={n for n in states if not n.startswith('$')
            and len(g['netnames'][n]['bits'])==len(h['netnames'][n]['bits'])}
    # Multiple public aliases of the same register must never become freely
    # independent proof inputs. Prefer whole vectors, reserve every top bit,
    # and select disjoint state bits in BOTH designs.
    integer_bits=lambda bits:{b for b in bits if isinstance(b,int)}
    used_g=set().union(*(integer_bits(p['bits']) for p in g['ports'].values()))
    used_h=set().union(*(integer_bits(p['bits']) for p in h['ports'].values()))
    chosen=[]
    for name in sorted(states-set(g['ports']),key=lambda n:(-len(g['netnames'][n]['bits']),n.count('.'),n)):
        gb=integer_bits(g['netnames'][name]['bits']);hb=integer_bits(h['netnames'][name]['bits'])
        if gb&used_g or hb&used_h:continue
        chosen.append(name);used_g.update(gb);used_h.update(hb)
    output_bindings=set()
    for module in (g,h):
        aliases={}
        for name,port in module['ports'].items():
            for bit in integer_bits(port['bits']):aliases.setdefault(bit,set()).add(name)
        for group in aliases.values():
            if len(group)>1:
                output_bindings.update(n for n in group if module['ports'][n]['direction']=='output')
    # Retain small state-decoded control definitions (e.g. status=phase decode)
    # in consumers. External transaction/data cones remain separate obligations.
    # A decoded output may simplify to a gate FF bit, reserving that bit and
    # excluding its common vector from the disjoint cuts. Its reference
    # definition must still be available to consumers of that output.
    decoded_controls=state_decoded_outputs(g,sequential_bits(g))
    output_amendments=sorted(n for n,p in g['ports'].items() if p['direction']=='output'
                             and n in decoded_controls and (n not in gold_states or n not in gate_states))
    names=sorted(set(chosen)|set(g['ports']))
    return dict(names=names,state_wires=sorted(chosen),ports=ports(g),output_bindings=sorted(output_bindings),
                output_amendments=output_amendments,
                omitted_overlapping_state_aliases=len(states)-len(chosen),
                scope='All top ports plus disjoint common sequential-output vectors before async2sync; '
                      'overlapping output aliases are bound; small state-decoded output definitions are amended into consumers')


def match_rules(boundaries,top):
    lines=['[match '+top+']']
    for name in boundaries['names']:
        if any(char.isspace() for char in name) or '/' in name:
            raise ValueError('Unsupported boundary identifier: '+name)
        lines.append('final-gold-match /^'+re.escape(name)+'$/')
    lines.append('gold-nomatch *')
    lines.append('[collect '+top+']')
    for name in boundaries['output_bindings']:
        lines.append('bind /^'+re.escape(name)+'$/')
    if boundaries['output_amendments']:
        lines.append('[partition '+top+']')
        for name in boundaries['output_amendments']:
            lines.append('amend /^'+re.escape(name)+'$/')
    return '\n'.join(lines)+'\n'
