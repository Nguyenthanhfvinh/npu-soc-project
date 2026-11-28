"""Active V0 reference: signed INT8 GEMM -> raw INT32, CPU postprocessing separate.

The historical fused P0-R1 API is intentionally not accepted by gemm_int8.
The pre-migration bytes are preserved by the technical-cleanup snapshot.
"""
import numpy as np

D=8
K_TILE=64
MAX_M,MAX_N,MAX_K,MAX_ACTIONS=1024,256,4096,65536


def validate_shape(m,n,k):
    if any(type(x) is not int for x in (m,n,k)) or not (1<=m<=MAX_M and 1<=n<=MAX_N and 1<=k<=MAX_K):
        raise ValueError('V0 requires 1<=M<=1024, 1<=N<=256, 1<=K<=4096')
    actions=((m+7)//8)*((n+7)//8)*(3*((k+63)//64)+2)
    if actions>MAX_ACTIONS:raise ValueError('V0 stage action cap exceeded')
    return actions


def _matrix(name,value):
    a=np.asarray(value)
    if a.ndim!=2 or a.dtype!=np.int8 or not all(a.shape):
        raise ValueError(name+' must be a nonempty rank-2 signed INT8 tensor')
    return a


def gemm_int8(a,b):
    """Return only raw np.int32[M,N]. No bias/requant/activation in the core."""
    a,b=_matrix('A',a),_matrix('B',b)
    m,k=a.shape; kb,n=b.shape
    if k!=kb:raise ValueError('GEMM K mismatch')
    validate_shape(m,n,k)
    acc=np.zeros((m,n),dtype=np.int64)
    for start in range(0,k,K_TILE):
        acc+=a[:,start:start+K_TILE].astype(np.int64)@b[start:start+K_TILE,:].astype(np.int64)
    if np.any(acc<-(1<<31)) or np.any(acc>(1<<31)-1):raise OverflowError('INT32 accumulator overflow')
    return acc.astype(np.int32)


def bias_add(acc,bias):
    """CPU-only INT32 bias, scaled by s_input*s_weight before requantization."""
    acc,bias=np.asarray(acc),np.asarray(bias)
    if acc.ndim!=2 or acc.dtype!=np.int32 or bias.shape!=(acc.shape[1],) or bias.dtype!=np.int32:
        raise ValueError('bias_add requires INT32[M,N] and INT32[N]')
    if np.any(np.abs(bias.astype(np.int64))>1<<30):raise ValueError('bias bound exceeded')
    out=acc.astype(np.int64)+bias.astype(np.int64)[None,:]
    if np.any(np.abs(out)>=1<<31):raise OverflowError('INT32 biased output overflow')
    return out.astype(np.int32)


def requantize_int8(biased,M0,S,*,relu=False):
    """CPU-only approved per-tensor half-away, M=M0*2**-S, then sat8/ReLU."""
    x=np.asarray(biased)
    if x.dtype!=np.int32 or type(M0) is not int or not (1<<30)<=M0<(1<<31) or type(S) is not int or not 31<=S<=62 or type(relu) is not bool:
        raise ValueError('invalid V0 CPU requantization arguments')
    product=x.astype(np.int64)*M0
    rounded=(np.abs(product)+(1<<(S-1)))>>S
    rounded=np.where(product<0,-rounded,rounded)
    out=np.clip(rounded,0 if relu else -128,127)
    return out.astype(np.int8)


def conv2d_valid_im2col(image,kernel):
    """CPU NHWC lowering + raw GEMM; kernel [KH,KW,Cin,Cout], no fusion."""
    x,w=np.asarray(image),np.asarray(kernel)
    if x.ndim!=3 or w.ndim!=4 or x.dtype!=np.int8 or w.dtype!=np.int8 or not all(x.shape) or not all(w.shape):
        raise ValueError('expected signed INT8 HWC and KH,KW,Cin,Cout')
    h,width,cin=x.shape;kh,kw,wcin,cout=w.shape
    if cin!=wcin or h<kh or width<kw:raise ValueError('convolution shape mismatch')
    oh,ow=h-kh+1,width-kw+1
    cols=np.stack([x[r:r+kh,c:c+kw].reshape(-1) for r in range(oh) for c in range(ow)])
    return gemm_int8(cols,w.reshape(-1,cout)).reshape(oh,ow,cout)


def maxpool2d_int8(image,pool_h=2,pool_w=2):
    x=np.asarray(image)
    if x.ndim!=3 or x.dtype!=np.int8 or not all(x.shape) or any(type(p) is not int or p<=0 for p in (pool_h,pool_w)):
        raise ValueError('invalid INT8 pooling input')
    h,w,c=x.shape
    if h<pool_h or w<pool_w:raise ValueError('empty pooled result')
    return np.stack([x[r:r+pool_h,col:col+pool_w].max(axis=(0,1))
        for r in range(0,h-pool_h+1,pool_h) for col in range(0,w-pool_w+1,pool_w)]).reshape(h//pool_h,w//pool_w,c)


def argmax_1d(value):
    a=np.asarray(value)
    if a.ndim!=1 or not a.size or a.dtype not in (np.dtype('int8'),np.dtype('int32')):raise ValueError('nonempty INT8/INT32 logits required')
    return int(np.argmax(a)) # lowest index on a tie


def argmax_1d_int8(value):
    if np.asarray(value).dtype!=np.int8:raise ValueError('INT8 vector required')
    return argmax_1d(value)


def vector_relu_int8(value):
    a=np.asarray(value)
    if a.dtype!=np.int8:raise ValueError('signed INT8 required')
    return np.maximum(a,0).astype(np.int8)


def mlp_network_summary():
    return {'model_type':'MLP_2layer','input_dim':784,'fc1_gemm_mnk':[1,100,784],
       'fc2_gemm_mnk':[1,10,100],'fc1_macs':78400,'fc2_macs':1000,'total_macs':79400,
       'hardware':'raw INT32 GEMM only','cpu':'bias/requant/ReLU, final INT32 argmax'}


def mnist_cnn_network_summary():
    return {'model_type':'MNIST_CNN','conv_gemm_mnk':[676,8,9],'fc_gemm_mnk':[1,10,1352],
       'conv_macs':48672,'fc_macs':13520,'total_macs':62192,'hardware':'raw INT32 GEMM only',
       'cpu':'NHWC im2col, bias/requant/ReLU/pool, final INT32 argmax'}
