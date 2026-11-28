"""Reproducible supervised MNIST training/export for the exact approved V0 graphs.

Training/calibration may use float. Inference artifacts contain integer weights,
biases and M0/S; validation inference never recalculates them from float.
"""
import os
os.environ['OPENBLAS_NUM_THREADS']='2'
os.environ['OMP_NUM_THREADS']='2'
import argparse
from datetime import datetime,timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import time
import urllib.request
import numpy as np

HERE=Path(__file__).resolve().parent
URL='https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz'
DATA_SHA='731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,d):p.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8')
def tensor(a,dtype):return {'shape':list(a.shape),'dtype':dtype,'data':a.reshape(-1).astype('int64').tolist()}
def away(x):return np.copysign(np.floor(np.abs(x)+0.5),x)
def coeff(value):
 f=Fraction(float(value));s=31
 while f*(1<<s)<1<<30:s+=1
 if s>62:raise ValueError('requant coefficient too small')
 v=f*(1<<s);q,r=divmod(v.numerator,v.denominator);m=q+(2*r>=v.denominator)
 if m>=1<<31:m=(m+1)//2;s-=1
 if not (31<=s<=62 and 1<<30<=m<1<<31):raise ValueError('requant factor outside approved <1 profile')
 return {'M0':int(m),'S':s}
def qweight(w):
 scale=max(float(np.abs(w).max())/127,1e-12)
 return np.clip(away(w.astype('float64')/scale),-127,127).astype('int8'),scale
def qbias(b,s):
 values=away(b.astype('float64')/s)
 if np.abs(values).max()>1<<30:raise ValueError('bias exceeds V0 bound')
 return values.astype('int32')
def cols(x):return np.lib.stride_tricks.sliding_window_view(x,(3,3),axis=(1,2)).reshape(-1,9)
def forward(model,p,x,back=False):
 if model=='mlp':
  a=x.reshape(len(x),784);z=a@p['w1']+p['b1'];h=np.maximum(z,0);out=h@p['w2']+p['b2']
  return out,(a,z,h)
 a=cols(x);z=(a@p['wc']+p['bc']).reshape(len(x),26,26,8);h=np.maximum(z,0)
 patches=h.reshape(len(x),13,2,13,2,8).transpose(0,1,3,5,2,4).reshape(len(x),13,13,8,4)
 pool=patches.max(axis=-1);out=pool.reshape(len(x),1352)@p['wf']+p['bf']
 return out,(a,z,pool,patches.argmax(axis=-1))
def gradients(model,p,x,y):
 logits,cache=forward(model,p,x);scores=logits-logits.max(axis=1,keepdims=True)
 probabilities=np.exp(scores);probabilities/=probabilities.sum(axis=1,keepdims=True)
 loss=float(-np.log(np.maximum(probabilities[np.arange(len(y)),y],1e-20)).mean())
 probabilities[np.arange(len(y)),y]-=1;d=probabilities/len(y)
 if model=='mlp':
  a,z,h=cache;dh=(d@p['w2'].T)*(z>0)
  return loss,{'w1':a.T@dh,'b1':dh.sum(axis=0),'w2':h.T@d,'b2':d.sum(axis=0)}
 a,z,pool,where=cache;flat=pool.reshape(len(x),1352)
 dh=(d@p['wf'].T).reshape(len(x),13,13,8)
 expanded=np.zeros((len(x),13,13,8,4),dtype='float32')
 np.put_along_axis(expanded,where[...,None],dh[...,None],axis=-1)
 dz=expanded.reshape(len(x),13,13,8,2,2).transpose(0,1,4,2,5,3).reshape(len(x),26,26,8)*(z>0)
 return loss,{'wc':a.T@dz.reshape(-1,8),'bc':dz.sum(axis=(0,1,2)),'wf':flat.T@d,'bf':d.sum(axis=0)}
def fit(model,x,y,epochs,seed):
 rng=np.random.default_rng(seed)
 if model=='mlp':shapes={'w1':(784,100),'b1':(100,),'w2':(100,10),'b2':(10,)}
 else:shapes={'wc':(9,8),'bc':(8,),'wf':(1352,10),'bf':(10,)}
 p={key:(rng.normal(0,np.sqrt(2/shape[0]),shape).astype('float32') if key.startswith('w') else np.zeros(shape,'float32')) for key,shape in shapes.items()}
 m={key:np.zeros_like(v) for key,v in p.items()};v={key:np.zeros_like(value) for key,value in p.items()};history=[];step=0
 for epoch in range(epochs):
  order=rng.permutation(len(x));loss=0.;seen=0;begin=time.monotonic()
  for start in range(0,len(x),128):
   idx=order[start:start+128];value,g=gradients(model,p,x[idx],y[idx]);step+=1;loss+=value*len(idx);seen+=len(idx)
   for key in p:
    gradient=g[key]+(1e-4*p[key] if key.startswith('w') else 0)
    m[key]=0.9*m[key]+0.1*gradient;v[key]=0.999*v[key]+0.001*gradient*gradient
    p[key]-=0.001*(m[key]/(1-0.9**step))/(np.sqrt(v[key]/(1-0.999**step))+1e-8)
  row={'epoch':epoch+1,'loss':loss/seen,'elapsed_s':time.monotonic()-begin};history.append(row)
  print(model,row,flush=True)
 return p,history
def export(model,p,calibration):
 sx=1/127
 if model=='mlp':
  w1,sw1=qweight(p['w1']);w2,sw2=qweight(p['w2'])
  _,(_,_,h)=forward(model,p,calibration);sy=max(float(h.max())/127,1e-8)
  result={'weights1':tensor(w1,'i8'),'bias1':tensor(qbias(p['b1'],sx*sw1),'i32'),
          'weights2':tensor(w2,'i8'),'bias2':tensor(qbias(p['b2'],sy*sw2),'i32'),'requant1':coeff(sx*sw1/sy)}
  scales={'input':sx,'weight1':sw1,'hidden':sy,'weight2':sw2,'logits':sy*sw2}
 else:
  wc,swc=qweight(p['wc']);wf,swf=qweight(p['wf'])
  _,(_,z,_,_)=forward(model,p,calibration);sy=max(float(np.maximum(z,0).max())/127,1e-8)
  result={'conv_weights':tensor(wc.T.reshape(8,3,3,1),'i8'),'conv_bias':tensor(qbias(p['bc'],sx*swc),'i32'),
          'fc_weights':tensor(wf,'i8'),'fc_bias':tensor(qbias(p['bf'],sy*swf),'i32'),'requant_conv':coeff(sx*swc/sy)}
  scales={'input':sx,'conv_weight':swc,'hidden':sy,'fc_weight':swf,'logits':sy*swf}
 result['provenance']='trained_mnist';result['scale_rationals']={key:[Fraction(value).numerator,Fraction(value).denominator] for key,value in scales.items()}
 return result
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--cache',type=Path,default=Path.home()/'npu-tests/datasets')
 parser.add_argument('--epochs-mlp',type=int,default=8);parser.add_argument('--epochs-cnn',type=int,default=6)
 parser.add_argument('--out',type=Path,default=HERE/'artifacts');args=parser.parse_args()
 args.cache.mkdir(parents=True,exist_ok=True);dataset=args.cache/'mnist.npz'
 if not dataset.exists():
  print('Downloading pinned MNIST',flush=True);urllib.request.urlretrieve(URL,dataset)
 if sha(dataset)!=DATA_SHA:raise ValueError('MNIST published SHA256 mismatch')
 data=np.load(dataset,allow_pickle=False)
 x=(data['x_train']>>1).astype('float32')/127;y=data['y_train']
 # Fixed stratified held-out subset, never used for training/calibration/tuning.
 indices=np.concatenate([np.flatnonzero(data['y_test']==label)[:10] for label in range(10)])
 test=(data['x_test'][indices]>>1).astype('int8');labels=data['y_test'][indices]
 args.out.mkdir(parents=True,exist_ok=True)
 (args.out/'validation_i8.bin').write_bytes(test.tobytes());(args.out/'labels_u8.bin').write_bytes(labels.tobytes())
 record={'status':'TRAINING','started_utc':datetime.now(timezone.utc).isoformat(),'dataset_url':URL,'dataset_sha256':DATA_SHA,
   'dataset_license':'CC-BY-SA-3.0; MNIST Yann LeCun/Corinna Cortes; see Keras MNIST source',
   'training_examples':60000,'validation_indices':indices.tolist(),'validation_examples':len(indices),'calibration':'first 512 training examples only',
   'optimizer':'Adam lr=0.001, batch=128, weight decay=1e-4, numpy float32','numpy':np.__version__,'models':{}}
 for model,epochs,seed in [('mlp',args.epochs_mlp,3030401),('cnn',args.epochs_cnn,3030402)]:
  p,history=fit(model,x,y,epochs,seed)
  params=export(model,p,x[:512]);save(args.out/(model+'.json'),params)
  np.savez(args.out/(model+'_trained_float.npz'),**p)
  logits,_=forward(model,p,test.astype('float32')/127)
  record['models'][model]={'seed':seed,'epochs':epochs,'history':history,
     'float_subset_correct':int((logits.argmax(axis=1)==labels).sum()),'validation_examples':len(labels),
     'parameters_sha256':sha(args.out/(model+'.json')),'checkpoint_sha256':sha(args.out/(model+'_trained_float.npz'))}
 record['status']='TRAINED';record['finished_utc']=datetime.now(timezone.utc).isoformat();save(args.out/'training.json',record)
 files=sorted(p for p in args.out.iterdir() if p.is_file() and p.name!='SHA256SUMS.txt')
 (args.out/'SHA256SUMS.txt').write_text(''.join(f'{sha(p)}  {p.name}\n' for p in files))
 print('TRAINED: real MNIST weights and held-out subset exported',flush=True)
if __name__=='__main__':main()
