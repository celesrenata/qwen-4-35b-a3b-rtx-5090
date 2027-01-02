"""CPU-only checks on metadata. No model execution, no tensors deserialized."""
import math,json,collections
def check(c,p,h):
 t=p['target'];d=p['draft'];s=c['dspine2_config']
 assert c['architectures']==['Qwen4DSpine2DraftModel']
 assert c['hidden_size']==t['embedding_length']==2048
 assert c['vocab_size']==p['embed']['shape'][1]==248320
 assert c['num_hidden_layers']==d['layers']==len(s['target_layer_ids'])==5
 assert c['block_size']==d['block']==s['num_proposals']+1==8
 assert s['target_layer_ids']==d['target_layers']
 assert c['dflash_config']['mask_token_id']==d['mask_token_id']
 assert t['rope.freq_base']==c['rope_theta'] and t['rope.dimension_count']==s['qsa_rotary_dim']
 assert t['attention.key_length']==t['attention.value_length']==s['qsa_head_dim']==256
 assert t['attention.head_count_kv']==s['qsa_num_kv_heads']==2
 assert t['attention.head_count']==s['qsa_num_heads']==16
 layout=t['attention.recurrent_layers']
 assert len(layout)==t['block_count']==40
 for i,(l,g,m) in enumerate(zip(s['qsa_target_layers'],s['gdn_layer_map'],s['gdn_modes'],strict=True)):
  assert not layout[l] and (g is None if m=='none' else layout[g])
  pre=f'layers.{i}.'
  assert h[pre+'qsa_reader.k_proj.weight']['shape']==[512,2048]
  assert h[pre+'qsa_reader.q_proj.weight']['shape']==[8192,2048]
  if m=='inblock_wy':
   assert h[pre+'gdn_reader.conv_kv_weight']['shape']==[t['ssm.inner_size']+t['ssm.group_count']*t['ssm.state_size'],t['ssm.conv_kernel']]
 assert h['bridge.core_ids']['shape']==[s['qsp_core_k']]
 assert h['bridge.core_ids']['dtype']=='I64'
 vals=sorted((v['data_offsets'],k,v) for k,v in h.items() if k!='__metadata__')
 assert len(vals)==181
 pos=0;count=collections.Counter()
 for (a,b),k,v in vals:
  assert a==pos and b-a==math.prod(v['shape'])*dict(I64=8,BF16=2,F32=4)[v['dtype']]
  count[k.split('.')[2] if k.startswith('layers.') else k.split('.')[0]]+=b-a
  pos=b
 return pos,count
if __name__=='__main__':
 if not __debug__:raise RuntimeError('run without -O')
 c,p,h=[json.load(open(n+'.json')) for n in ['config','pack','header']]
 total,count=check(c,p,h)
 print('payload bytes',total,'current section',p['draft_bytes'],'raw delta MiB',(total-p['draft_bytes'])/2**20)
 print('component MiB',{k:round(v/2**20,2) for k,v in count.most_common()})
 print('DFlash2 head width',p['draft']['head_dim'],'target and DSpine2 QSA',c['head_dim'])
 import copy
 for key,value in [('qsa_target_layers',[22,27,31,35,39]),('gdn_layer_map',[None,None,35,34,38]),('qsa_head_dim',128),('qsp_core_k',4096)]:
  bad=copy.deepcopy(c);bad['dspine2_config'][key]=value
  try:check(bad,p,h)
  except AssertionError:continue
  raise RuntimeError(key)
 print('4 negative checks passed')
