module lemma(input [63:0] a,b,last,input [27:0] alen,blen,
                        output overflow_eq,fit_eq,overlap_eq,bad_overlap_eq);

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
