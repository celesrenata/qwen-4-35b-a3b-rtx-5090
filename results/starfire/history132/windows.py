from read import *
def windows(root,arm):
 r=np.memmap(root/arm/'3.bin',mode='r',dtype='<i4').reshape(-1,2572)
 a=r[r[:,1]==23]
 return [(int(a[j,0])-258047,list(map(int,a[j:j+a[j,3],2]))) for j in np.where(a[:,4]==0)[0]]
if __name__=='__main__':
 root=Path(sys.argv[1])/'bench'
 for arm in ['refine','protected','p28','uniform','exact','packed']:
    if not (root/(arm+'_short')/'3.keys').exists():continue
    a,b=[windows(root,arm+'_'+h) for h in ('long','short')]
    print(arm,len(a),len(b))
    diff=[(j,l,s) for j,(l,s) in enumerate(zip(a,b)) if l!=s]
    print(diff[:2])
