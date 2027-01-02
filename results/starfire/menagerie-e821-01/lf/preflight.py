from runner import *
os.environ.update(GIT_AUTHOR_DATE='2027-01-02T06:00:00Z',GIT_COMMITTER_DATE='2027-01-02T06:00:00Z')
with tempfile.TemporaryDirectory() as tmp:
 for c in cases:
  sha=prepare(Path(tmp)/c[0],c)
  assert packet(c,sha)==Path('inputs',c[0]+'.packet').read_text()
assert cfg['contract']==json.loads(Path('inputs/config.json').read_text())['contract']
for p in Path().glob('*.py'):compile(p.read_text(),str(p),'exec')
print(len(cases),'matched packet bases, contract and syntax verified')
