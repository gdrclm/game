"""Small independent restart anchors for completed integrations."""
from pathlib import Path
import sys,hashlib,json
D=Path(sys.argv[1])
K=Path(__file__).resolve().parent
result={}
for row in json.loads((K/'keys.json').read_text()):
    seed=str(row['seed'])
    for variant in ['historical-pairs','historical-null','causal-J','causal-pairs']:
        base=D/variant/'i'
        if not (base/(seed+'-evidence.json')).exists():continue
        targets=[base/(seed+suffix) for suffix in ('-result.json','-evidence.json','-maps.json','.f32','.bin')]
        result[variant+'/'+seed]={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in targets}
print(json.dumps(result,indent=1))
