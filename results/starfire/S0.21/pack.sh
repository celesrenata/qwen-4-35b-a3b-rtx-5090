ssh -T root@localhost "cd $B && $py -B -" <<'END'
from serve.engine.modelfile import ModelFile,tokenizer_files
import base64,json
m=ModelFile('/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt')
print(json.dumps({k:base64.b64encode(v).decode() for k,v in tokenizer_files(m).items()}))
END
