from pathlib import Path
s=Path('../S0.28/bench.py').read_text()
s=s.replace("pack=W/'target.basalt'", """name,mode=sys.argv[1:3]
dm=mode.startswith('dm')
width=int(os.getenv('WIDTH','8'))
scale=float(os.getenv('SCALE','1'))
pack=W/('dm.basalt' if dm else 'target.basalt')""").replace("pack.symlink_to('/proc/self/fd/8')","pack.symlink_to('/proc/self/fd/9' if dm else '/proc/self/fd/8')").replace('==34384262390','==(35116180375 if dm else 34384262390)')
s=s.replace("'bf16','fp8'","'dm','dmb','base','off','fuse','graph'").replace("spine=mode in ('dm','dmb','base','off','fuse','graph')","spine=False")
s=s.replace("if spine:os.environ['SF26']=mode","").replace("else str(W/'engine/bin/basalt')","else str(W/('base' if mode=='base' else 'engine/bin/basalt'))")
s=s.replace("'dspine2' if spine else 'dflash2']","""'dmtp' if dm else 'dflash2']
if dm:args+=['--dmtp-weights','bf16' if mode=='dmb' else 'nvfp4']
elif mode not in ('greedy','stockdf','base'):
 args+=['--exp',f'sf29_fuse={int(mode not in ("off","graph"))},sf29_graph={int(mode not in ("off","fuse"))},sf29_width={width},sf29_scale={scale}']""")
s=s.replace('pass_fds=(8,)','pass_fds=(8,9)').replace('elif r%2 or name=="reverse":','elif (r+int(os.getenv("REV","0")))%2:')
Path('bench.py').write_text(s)
