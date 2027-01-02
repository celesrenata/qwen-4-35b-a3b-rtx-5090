from merged import *
def select(root,number):
    arms=(root/'eligible').read_text().split()
    data={a:summary(root/('profile-'+a)) for a in arms}
    assert len(data)>=2
    def rank(k):
        d=data[k]
        return d['Input']+d['Gate']+d['Mid']+d['Down'],d['prompt']
    prior='tile4Limit'
    tuned=min((k for k in data if k!=prior),key=rank)
    assert prior in data or (root/('profile-'+prior)).is_dir()
    return prior,tuned
if __name__=='__main__':print(*select(Path(sys.argv[1]),int(sys.argv[2])))
