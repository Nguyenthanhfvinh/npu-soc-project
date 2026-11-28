"""Check the actual Nangate Liberty declarations before reusing routed cells."""
import re
from common import require

EXPECTED_PVT={'typ':(1.10,25.0,'typical'),'slow':(0.95,125.0,'slow'),
              'fast':(1.25,0.0,'fast')}


def clean(text):
    return re.sub(r'("(?:\\.|[^"\\])*")|(/\*[\s\S]*?\*/|//[^\n]*)',
                  lambda match: match[1] or '', text)


def groups(text,kind):
    pattern=re.compile(r'(?<!\w)'+re.escape(kind)+r'\s*\(([^()]*)\)\s*\{')
    cursor=0
    while match:=pattern.search(text,cursor):
        depth=1; end=match.end(); quoted=False; escaped=False
        while end<len(text) and depth:
            char=text[end]
            if escaped: escaped=False
            elif char=='\\' and quoted: escaped=True
            elif char=='"': quoted=not quoted
            elif not quoted:
                if char=='{': depth+=1
                elif char=='}': depth-=1
            end+=1
        require(depth==0,'Unbalanced Liberty '+kind)
        yield re.sub(r'\s+','',match[1]).strip('"'),text[match.end():end-1]
        cursor=end


def attribute(body,key):
    match=re.search(r'\b'+re.escape(key)+r'\s*:\s*("(?:\\.|[^"\\])*"|[^;]+);',body)
    return re.sub(r'\s+','',match[1]).strip('"') if match else None


def declarations(text):
    text=clean(text); result={}
    for name,body in groups(text,'cell'):
        require(name not in result,'Duplicate Liberty cell '+name)
        pins={pin:{key:attribute(data,key) for key in
              ('direction','function','three_state','state_function','clock')}
              for pin,data in groups(body,'pin')}
        state={}
        for kind in ('ff','ff_bank','latch','latch_bank','statetable'):
            state[kind]=[(args,re.sub(r'\s+','',data)) for args,data in groups(body,kind)]
        result[name]=dict(pins=pins,state=state)
    require(result,'No Liberty cell declarations')
    return result


def validate_corners(canonical_text,texts,used_cells):
    canonical=declarations(canonical_text)
    result={}
    for corner,(voltage,temperature,condition) in EXPECTED_PVT.items():
        text=clean(texts[corner]); cells=declarations(text)
        actual=dict(voltage=float(attribute(text,'nom_voltage')),
                    temperature_c=float(attribute(text,'nom_temperature')),
                    process=float(attribute(text,'nom_process')),
                    operating_condition=attribute(text,'default_operating_conditions'))
        require(actual['voltage']==voltage and actual['temperature_c']==temperature and
                actual['process']==1.0 and actual['operating_condition']==condition,
                'Unexpected or relabeled PVT '+corner)
        require(not (set(used_cells)-cells.keys()),'Corner lacks routed cell types: '+corner)
        require(not (cells.keys()-canonical.keys()),'Unknown corner cell types: '+corner)
        for name in cells:
            require(cells[name]==canonical[name],f'Logical pin/state declaration differs: {corner}/{name}')
        # ORFS adds TAPCELL_X1 to its copy. It has no logical signal pins and
        # may be absent upstream only when not used by this routed design.
        missing=canonical.keys()-cells.keys()
        require(all(not canonical[name]['pins'] and not any(canonical[name]['state'].values())
                    for name in missing), 'Corner lacks logical cells: '+corner)
        result[corner]=dict(**actual,cell_declarations=len(cells),
                            unused_physical_only_missing=sorted(missing))
    return result


def validate_upstream_typical(canonical_text,upstream_text):
    """ORFS's extra physical-only TAPCELL must be the sole TT difference."""
    canonical=clean(canonical_text)
    cells=declarations(canonical)
    if 'TAPCELL_X1' in cells:
        tap=cells['TAPCELL_X1']
        require(not tap['pins'] and not any(tap['state'].values()), 'TAPCELL has logical behavior')
        # This pinned TAPCELL has only one-level pg_pin subgroups, no timing.
        canonical,count=re.subn(r'\bcell\s*\(TAPCELL_X1\)\s*\{(?:[^{}]|\{[^{}]*\})*\}',
                                '',canonical)
        require(count==1,'Unexpected TAPCELL declaration structure')
    tokens=lambda text:re.findall(r'"(?:\\.|[^"\\])*"|[^\s"]+',text)
    require(tokens(canonical)==tokens(clean(upstream_text)),
            'Upstream typical characterization differs beyond unused physical TAPCELL')
