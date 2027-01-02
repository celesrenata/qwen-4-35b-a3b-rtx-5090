from build import *
def change(s,name):
    src=long/'store120'/'limit160Peelcs'
    write(root/name,expert,(src/expert).read_text())
    s=(src/cu).read_text()
    if name=='tile4Limit':return s
    if name.startswith("sector"):
        from sector import sector
        return sector(s,name)
    if name.startswith("raw"):
        from raw import raw
        return raw(s,name)
    if name.startswith("scale"):
        from scale import scale
        return scale(s,name)
    raise ValueError(name)
