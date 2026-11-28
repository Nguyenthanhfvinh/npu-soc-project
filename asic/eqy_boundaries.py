"""Match only top ports and common named sequential outputs, before async2sync.

An internal combinational alias is not a valid independent state boundary.
Excluding it does not remove any top output from the equivalence obligation.
"""
import re


def frontend_tail(snapshot,ilang):
    # Snapshot physical sequential outputs before async2sync adds reset muxes.
    return [f'write_json {snapshot}','async2sync','opt_clean',f'write_rtlil {ilang}']


def active_bits(module):
    bits=set()
    for port in module['ports'].values():
        bits.update(bit for bit in port['bits'] if isinstance(bit,int))
    for cell in module['cells'].values():
        for conn in cell.get('connections',{}).values():
            bits.update(bit for bit in conn if isinstance(bit,int))
    return bits


def sequential_bits(module):
    state_bits=set()
    for cell in module['cells'].values():
        kind=cell['type'].lower()
        if 'dff' in kind or 'latch' in kind:
            state_bits.update(bit for bit in cell['connections'].get('Q', []) if isinstance(bit,int))
    return state_bits


def sequential_wires(module):
    state_bits=sequential_bits(module);connected=active_bits(module)
    return {name for name,wire in module['netnames'].items()
            if any(isinstance(bit,int) and bit in state_bits for bit in wire['bits'])
            and all((bit in state_bits or bit not in connected) if isinstance(bit,int)
                    else bit in ('0','1','x') for bit in wire['bits'])}


def select_boundaries(gold,gate,top):
    g=gold['modules'][top];h=gate['modules'][top]
    ports=lambda m:{n:(p['direction'],len(p['bits'])) for n,p in m['ports'].items()}
    if ports(g)!=ports(h) or not any(p['direction']=='output' for p in g['ports'].values()):
        raise ValueError('Top port interface differs or has no outputs')
    g_seq=sequential_bits(g);h_seq=sequential_bits(h)
    gold_states=sequential_wires(g);gate_states=sequential_wires(h)
    states=gold_states&gate_states
    states={n for n in states if not n.startswith('$')
            and len(g['netnames'][n]['bits'])==len(h['netnames'][n]['bits'])
            and [isinstance(b,int) and b in g_seq for b in g['netnames'][n]['bits']]
            ==[isinstance(b,int) and b in h_seq for b in h['netnames'][n]['bits']]}
    # Multiple public aliases of the same register must never become freely
    # independent proof inputs. Prefer whole vectors up to 64 bits before
    # wide bus aliases (e.g. 64 accumulators), reserve registered/input ports,
    # and select disjoint state bits in BOTH designs.
    integer_bits=lambda bits:{b for b in bits if isinstance(b,int)}
    reserved_ports={n for n,p in g['ports'].items() if p['direction']!='output'
                    or (integer_bits(p['bits'])<=g_seq and integer_bits(h['ports'][n]['bits'])<=h_seq)}
    used_g=set().union(*(integer_bits(g['ports'][n]['bits']) for n in reserved_ports))
    used_h=set().union(*(integer_bits(h['ports'][n]['bits']) for n in reserved_ports))
    chosen=[]
    for name in sorted(states-set(g['ports']),key=lambda n:(len(g['netnames'][n]['bits'])>64,-len(g['netnames'][n]['bits']),n.count('.'),n)):
        gb=integer_bits(g['netnames'][name]['bits'])&g_seq;hb=integer_bits(h['netnames'][name]['bits'])&h_seq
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
    # A combinational output is not an independent input in its consumers.
    # Retain definitions including PI-dependent recovery/reset controls;
    # registered outputs remain separate FF obligations. No output is skipped.
    output_amendments=sorted(n for n,p in g['ports'].items() if p['direction']=='output'
                             and (n not in gold_states or n not in gate_states))
    names=sorted(set(chosen)|set(g['ports']))
    return dict(names=names,state_wires=sorted(chosen),ports=ports(g),output_bindings=sorted(output_bindings),
                output_amendments=output_amendments,
                omitted_overlapping_state_aliases=len(states)-len(chosen),
                scope='All top ports plus disjoint common sequential-output vectors before async2sync; '
                      'overlapping output aliases are bound; combinational output definitions are amended into consumers')


def match_rules(boundaries,top):
    for name in boundaries['names']:
        if any(char.isspace() for char in name) or '/' in name:
            raise ValueError('Unsupported boundary identifier: '+name)
    escape_glob=lambda s:s.replace('[','[[]').replace('*','[*]').replace('?','[?]')
    pad_outs=[f'o:{escape_glob(n)}' for n in boundaries['output_amendments'] if n not in boundaries['output_bindings']]
    keep_wires=[f'w:{escape_glob(n)}' for n in boundaries['state_wires']]
    lines=['[script]']
    if pad_outs:
        lines.append('iopadmap -bits -outpad $_BUF_ A:Y '+' '.join(pad_outs))
    if keep_wires:
        lines.append('select -set keep_bounds '+' '.join(keep_wires)+'; select w:* @keep_bounds %d; rename -hide; select -clear; opt_clean')
    else:
        lines.append('rename -hide w:*; opt_clean')
    lines.append('[match '+top+']')
    for name in boundaries['names']:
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
