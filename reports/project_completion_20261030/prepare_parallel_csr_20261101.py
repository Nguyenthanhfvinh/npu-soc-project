"""Prepare an isolated, cycle-preserving CSR validation arithmetic prototype."""
from pathlib import Path
import hashlib
import json

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'asic/build/parallel_csr_20261101'

FUNCTIONS='''
 function automatic logic span_overflow(input logic [63:0] base,
                                         input logic [27:0] bytes);
  span_overflow=65'(bytes)>({1'b1,64'b0}-{1'b0,base});
 endfunction
 function automatic logic span_fits(input logic [63:0] base,last,
                                     input logic [27:0] bytes);
  span_fits=base<=last && 65'(bytes)<=({1'b0,last}-{1'b0,base}+65'd1);
 endfunction
 function automatic logic spans_overlap(input logic [63:0] x,y,
                                         input logic [27:0] xbytes,ybytes);
  spans_overlap=x<=y ? ({1'b0,y}-{1'b0,x}<65'(xbytes)) :
                      ({1'b0,x}-{1'b0,y}<65'(ybytes));
 endfunction
'''

def main():
    if OUT.exists():raise SystemExit('Preserve existing prototype')
    OUT.mkdir()
    source=ROOT/'p4/rtl/npu_csr.sv';text=source.read_text()
    replacements={
        ' logic allow_a,allow_b,allow_c;':
            ' logic allow_a,allow_b,allow_c;\n logic [63:0] dma_last;\n'+FUNCTIONS,
        '  validation_error=0;':
            "  dma_last=64'((65'd1<<dma_addr_bits_i)-65'd1);\n  validation_error=0;",
        'if(abase>=ram_first_i[64*i+:64] && a_last<=ram_last_i[64*i+:64])':
            'if(abase>=ram_first_i[64*i+:64] && span_fits(abase,ram_last_i[64*i+:64],ab_bytes))',
        'if(bbase>=ram_first_i[64*i+:64] && b_last<=ram_last_i[64*i+:64])':
            'if(bbase>=ram_first_i[64*i+:64] && span_fits(bbase,ram_last_i[64*i+:64],ab_bytes))',
        'if(cbase>=ram_first_i[64*i+:64] && c_last<=ram_last_i[64*i+:64])':
            "if(cbase>=ram_first_i[64*i+:64] && span_fits(cbase,ram_last_i[64*i+:64],28'(c_bytes)))",
        'else if(a_sum[64])': 'else if(span_overflow(abase,ab_bytes))',
        'else if(b_sum[64])': 'else if(span_overflow(bbase,ab_bytes))',
        'else if(c_sum[64])': "else if(span_overflow(cbase,28'(c_bytes)))",
        '(abase<=b_last && bbase<=a_last) ||\n          (abase<=c_last && cbase<=a_last) || (bbase<=c_last && cbase<=b_last)':
            "spans_overlap(abase,bbase,ab_bytes,ab_bytes) ||\n          spans_overlap(abase,cbase,ab_bytes,28'(c_bytes)) || spans_overlap(bbase,cbase,ab_bytes,28'(c_bytes))",
        '(dma_addr_bits_i<64 && (a_last>>dma_addr_bits_i)!=0)':
            '(dma_addr_bits_i<64 && !span_fits(abase,dma_last,ab_bytes))',
        '(dma_addr_bits_i<64 && (b_last>>dma_addr_bits_i)!=0)':
            '(dma_addr_bits_i<64 && !span_fits(bbase,dma_last,ab_bytes))',
        '(dma_addr_bits_i<64 && (c_last>>dma_addr_bits_i)!=0)':
            "(dma_addr_bits_i<64 && !span_fits(cbase,dma_last,28'(c_bytes)))",
    }
    for old,new in replacements.items():
        if text.count(old)!=1:raise ValueError('CSR prototype anchor changed: '+old)
        text=text.replace(old,new,1)
    target=OUT/'npu_csr.sv';target.write_text(text)
    # The nonzero-span precondition follows from valid M/N/K. Invalid shapes
    # keep error code 1 before all address checks. Other error priorities and
    # every register/clock/handshake statement remain unchanged.
    lemmas='''module lemma(input [63:0] a,b,last,input [27:0] alen,blen,
                        output overflow_eq,fit_eq,overlap_eq,bad_overlap_eq);
'''+FUNCTIONS+'''
 wire [64:0] asum={1'b0,a}+65'(alen)-65'd1;
 wire [64:0] bsum={1'b0,b}+65'(blen)-65'd1;
 wire positive=(alen!=0 && blen!=0);
 wire clean=positive && !asum[64] && !bsum[64];
 assign overflow_eq=alen==0 || (asum[64]==span_overflow(a,alen));
 assign fit_eq=!positive || asum[64] ||
               ((a<=last && asum[63:0]<=last)==span_fits(a,last,alen));
 assign overlap_eq=!clean ||
    ((a<=bsum[63:0] && b<=asum[63:0])==spans_overlap(a,b,alen,blen));
 // Adjacent, non-overlapping spans must reject the <= mutation.
 wire wrong=a<=b ? ({1'b0,b}-{1'b0,a}<=65'(alen)) :
                   ({1'b0,a}-{1'b0,b}<=65'(blen));
 assign bad_overlap_eq=!clean ||
    ((a<=bsum[63:0] && b<=asum[63:0])==wrong);
endmodule
'''
    (OUT/'lemmas.sv').write_text(lemmas)
    files=[Path(__file__),source,target,OUT/'lemmas.sv']
    row=dict(status='PREPARED_NOT_PROMOTED',scope='Private parallel address-validation prototype; no canonical RTL changes',
             assumptions=['Address lemmas use positive spans; invalid shapes have priority error 1',
                          'Overlap/range lemmas apply after overflow checks, as in the CSR error priority'],
             files={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    (OUT/'PREPARATION.json').write_text(json.dumps(row,indent=2)+'\n')
    print('Private CSR prototype prepared; full equivalence and timing screening required')

if __name__=='__main__':main()
