"""Typed trained parameters/artifact validation; no DUT or arithmetic implementation."""
import hashlib
import json
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(HERE.parent/'02_quantized_mlp_cnn'))
from model_schema import SHAPES
from tensor_io import tensor

def require(ok,message):
 if not ok:raise ValueError(message)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def validate(model,p):
 require(model in SHAPES and isinstance(p,dict) and p.get('provenance')=='trained_mnist','Trained MNIST model required')
 coefficient='requant1' if model=='mlp' else 'requant_conv'
 require(set(p)==set(SHAPES[model])|{coefficient,'provenance','scale_rationals'},'Unexpected trained parameters')
 for key,shape in SHAPES[model].items():
  item=p[key];tensor(item['shape'],item['data'],item['dtype'])
  bias='bias' in key
  require(item['shape']==shape and item['dtype']==('i32' if bias else 'i8'),'Parameter shape/dtype')
  require(all(abs(x)<=(1<<30 if bias else 127) for x in item['data']),'Weight/bias bound')
 c=p[coefficient]
 require(set(c)=={'M0','S'} and type(c['M0']) is int and type(c['S']) is int and
         1<<30<=c['M0']<1<<31 and 31<=c['S']<=62,'Invalid authoritative M0/S')
 for ratio in p['scale_rationals'].values():
  require(len(ratio)==2 and all(type(x) is int and x>0 for x in ratio),'Invalid diagnostic rational scale')
def validate_input(model,inp):
 require(inp['dtype']=='i8','Signed INT8 input required');tensor(inp['shape'],inp['data'],'i8')
 if model=='mlp':require(len(inp['shape'])==2 and 1<=inp['shape'][0]<=1024 and inp['shape'][1]==784,'MLP shape')
 else:require(inp['shape']==[1,28,28,1],'CNN shape')
def load():
 folder=HERE/'artifacts';covered={}
 for line in (folder/'SHA256SUMS.txt').read_text().splitlines():
  expected,name=line.split('  ',1);path=(folder/name).resolve()
  require(path.is_relative_to(folder.resolve()) and sha(path)==expected,'Artifact integrity mismatch '+name);covered[name]=expected
 require(set(covered)=={p.name for p in folder.iterdir() if p.is_file() and p.name!='SHA256SUMS.txt'},'Artifact inventory mismatch')
 models={name:json.loads((folder/(name+'.json')).read_text()) for name in SHAPES}
 for name,p in models.items():validate(name,p)
 x=(folder/'validation_i8.bin').read_bytes();labels=list((folder/'labels_u8.bin').read_bytes())
 require(len(labels)==100 and len(x)==784*100 and all(v<=127 for v in x),'Validation subset format')
 provenance=json.loads((folder/'training.json').read_text())
 require(provenance['status']=='TRAINED' and provenance['training_examples']==60000 and len(set(provenance['validation_indices']))==100,'Training provenance incomplete')
 return models,list(x),labels,provenance
