import csv,hashlib,json,math
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
from src.e3 import operation
from src.e7_round1 import apply_rule, maximum_matching
from src.rsna_reference import overlap
from src.rsna_ap import IOU_THRESHOLDS
from src.s1_localization import describe
from src.s2_scaling import evaluate,size_index
def digest(b): return hashlib.sha256(b).hexdigest()
def read(p): return json.loads(Path(p).read_bytes())
archive=Path('_inbox/E3/E3_E1_NMS_Calibration.zip')
official=read('results/E3/phase2/manifest.json')
split=Path('_inbox/E3/e3_confidence_phase1_v1/private_split.json')
cuts=read('results/E7/round1/calibration.json')['protocol']['gt_size_cutoffs']
ids=read(split)['calibration']
assert len(set(ids))==2668 and digest(split.read_bytes())==official['settings']['phase1_split_sha256']
official_csv=Path('results/E3/phase2/calibration_nms.csv')
assert digest(official_csv.read_bytes())==official['files'][official_csv.name]['sha256']
history=list(csv.DictReader(official_csv.open()))
stats={}
data={}
with ZipFile(archive) as z:
    assert len(z.namelist())==len(set(z.namelist())) and z.testzip() is None
    for nms in (0.7,0.8):
        prefix=f'E3/runs/e3_nms_phase2_v1/calibration/E1/nms_{nms:.2f}/'
        cfg=json.loads(z.read(prefix+'config.json'))
        receipt=json.loads(z.read(prefix+'predictions_manifest.json'))
        raw=z.read(prefix+'predictions.jsonl')
        entry=receipt['files']['predictions.jsonl']
        assert cfg==receipt['settings'] and cfg['run']==official['settings']
        assert cfg['model']=='E1' and cfg['phase']=='calibration' and cfg['nms_iou']==nms
        assert digest('\n'.join(ids).encode())==cfg['ordered_ids_sha256']
        assert len(raw)==entry['bytes'] and digest(raw)==entry['sha256']
        rows=[json.loads(line) for line in raw.splitlines()]
        assert [r['patientId'] for r in rows]==ids
        boxes=[b for r in rows for b in r['predictions']]
        assert all(len(r['predictions'])<=300 for r in rows)
        assert all(len(b)==6 and all(math.isfinite(x) for x in b) and .001<=b[0]<=1 and b[4]>0 and b[5]>0 for b in boxes)
        metrics=operation(rows,.10,floor=.001,nms_iou=nms)
        ref=next(r for r in history if r['model']=='E1' and float(r['nms_iou'])==nms)
        assert all(math.isclose(metrics[k],float(ref[k]),rel_tol=0,abs_tol=1e-12) for k in ('tp','fp','fn','recall','precision','background_fp_per_image'))
        result,_=evaluate([{**r,'predictions':[b for b in r['predictions'] if b[0]>.10]} for r in rows],cuts)
        data[nms]=rows
        stats[str(nms)]={'source_sha256':entry['sha256'],'confidence':describe([b[0] for b in boxes]),'cap_images':sum(len(r['predictions'])==300 for r in rows),'primary':result}
counts=Counter()
coverage={str(t):Counter() for t in IOU_THRESHOLDS}
r1rows=[]
for a,b in zip(data[.7],data[.8],strict=True):
    assert a['gt']==b['gt'] and a['group']==b['group']
    ca,cb=map(lambda r:Counter(map(tuple,r['predictions'])),(a,b))
    new=list((cb-ca).elements())
    counts.update(common=sum((ca&cb).values()),added=len(new),removed=sum((ca-cb).values()))
    counts['new_background']+=len(new) if not a['gt'] else 0
    counts['new_background_above_point']+=sum(p[0]>.1 for p in new) if not a['gt'] else 0
    kept=[p for _,p in apply_rule(a['predictions'],None,{'suppression':.660,'rescue':None})]
    r1rows.append({**a,'predictions':kept})
    for t in IOU_THRESHOLDS:
        for name, predictions in [('070',a['predictions']),('080',b['predictions']),('new',new),('r1',kept)]:
            edges=[[i for i,p in enumerate(predictions) if overlap(p[2:],g)>t] for g in a['gt']]
            out=coverage[str(t)]
            out[name+'_coverage']+=sum(bool(e) for e in edges)
            out[name+'_matching']+=len(maximum_matching(edges))
            for g,e in zip(a['gt'],edges,strict=True):
                out[f'{name}_size_{size_index(g,cuts)}']+=bool(e)
        baseline_edges = [[i for i,p in enumerate(kept) if overlap(p[2:],g)>t] for g in a['gt']]
        admitted = kept + new
        union_edges = [[i for i,p in enumerate(admitted) if overlap(p[2:],g)>t] for g in a['gt']]
        coverage[str(t)]['incremental_matching_over_r1'] += (
            len(maximum_matching(union_edges)) - len(maximum_matching(baseline_edges))
        )
r1,_=evaluate(r1rows,cuts)
from src.e5_holdout import diagnose
from src.e7_round1 import go

protocol_path = Path(__file__).with_name('nms_archive_protocol.json')
protocol = read(protocol_path)

def soft_nms(boxes, method):
    remaining = [(i,p[0],p) for i,p in enumerate(boxes) if p[0] > protocol['post_decay_score_strict_gt']]
    output = []
    while remaining:
        index, score, box = min(remaining, key=lambda p: (-p[1], p[0]))
        output.append([score, *box[1:]])
        following = []
        for other, confidence, candidate in remaining:
            if other == index:
                continue
            iou = overlap(box[2:],candidate[2:])
            if method == 'gaussian':
                confidence *= math.exp(-iou**2 / protocol['gaussian']['sigma'])
            elif iou > protocol['linear']['iou_strict_gt']:
                confidence *= 1 - iou
            if confidence > protocol['post_decay_score_strict_gt']:
                following.append((other,confidence,candidate))
        remaining = following
    return output

def compare(rows):
    report, matched = evaluate(rows,cuts)
    report['duplicate_fp'] = sum(len(diagnose(list(enumerate(r['predictions'])),r['gt'])[2]) for r in rows)
    report['f1'] = 2*report['tp']/(2*report['tp']+report['fp']+report['fn'])
    return report, matched

from time import perf_counter
baseline, hits = compare(r1rows)
comparison = {'E7-R1':baseline}
for nms, rows in data.items():
    for method in ('original','linear','gaussian'):
        started = perf_counter()
        selected = [{**r,'predictions': ([p for p in r['predictions'] if p[0]>.10]
                     if method=='original' else soft_nms(r['predictions'],method))} for r in rows]
        result, matched = compare(selected)
        comparison[f'{nms:.2f}-{method}'] = {**result,'gt_gained':len(matched-hits),
            'gt_lost':len(hits-matched),'go_vs_r1':go(result,baseline),'seconds':perf_counter()-started}
print(json.dumps({'run_id':'e7-e3-nms-archive-probe-v1','protocol_sha256':digest(protocol_path.read_bytes()),
    'zip_sha256':digest(archive.read_bytes()),'sources':stats,'identity_exact':counts,
    'oracle_strict_iou':coverage,'comparison':comparison},indent=2))
