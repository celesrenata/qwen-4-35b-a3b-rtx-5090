import bench,tempfile,sys
from common import *
def check(py,flag,file,*args,**kw):
 src=file.read_text().split('def finish(code, status')[0]
 assert src.rstrip().endswith('res["preflight"] = pre')
 sys.argv=[str(file),*map(str,args)]
 ns={'__file__':str(file)}
 exec(src,ns)
 v=ns['pre']
 print(v['sessions'],v['feasible'],v['host_pool_fits'],v.get('gpu_fits'),v['host_pinned_kv_gib'],v['host']['need_max_gib'])
bench.run=check
for l in ['capacity','mega-capacity']:
 with tempfile.TemporaryDirectory() as o:bench.main(l,Path(o),B,40960)
