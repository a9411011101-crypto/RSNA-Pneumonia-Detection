"""Developer-only generator. The generated notebook has no repository imports."""
import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
cells = []


def md(text):
    cells.append(dict(cell_type="markdown", metadata={}, source=text.strip().splitlines(True)))


def code(text):
    text = text.strip() + "\n"
    ast.parse(text)
    cells.append(dict(cell_type="code", metadata={}, source=text.splitlines(True),
                      execution_count=None, outputs=[]))


def take(file, *names):
    text = (ROOT / file).read_text(encoding="utf-8-sig")
    defs = {node.name: node for node in ast.parse(text).body if isinstance(node, ast.FunctionDef)}
    return "\n\n".join(ast.get_source_segment(text, defs[name]) for name in names)


md("""# RSNA 肺炎偵測｜最終模型重現
以官方 YOLOv8n 初始化訓練 E1，接續雙視角 T2 和固定中心修正 D3。歷史 Kaggle Private 0.14161 僅是研究背景。本次結果由下方各階段產生。

先選 Colab GPU Runtime，依序執行。第一次使用 smoke；成功後保持同一 Drive 根目錄，改用新的正式 Run ID，再從上至下執行。Notebook 中沒有 Kaggle 提交操作。""")
code('''
from pathlib import Path
import hashlib, json, csv, io, math, os, shutil, sys, time, threading, zipfile
from collections import Counter
from statistics import fmean
from google.colab import drive
from google.colab import files as colab_files

MODE = "smoke"
RUN_ID = "smoke-final-v1"
PROJECT = Path("/content/drive/MyDrive/RSNA_Project")
DATA = PROJECT / "stage_2"
WEIGHT_URL = "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt"
EXPECTED_INIT_SHA256 = ""  # 填入已確認的官方發布檔 SHA；Smoke 會記錄實測值
ENABLE_FORMAL = False
if MODE not in {"smoke", "formal"} or not (RUN_ID.isascii() and RUN_ID.replace("-", "").isalnum()):
    raise ValueError("請使用 smoke／formal 及獨立的英數 Run ID")
if not RUN_ID.startswith(MODE + "-"):
    raise ValueError("Run ID 必須以模式開頭")
print("啟動：掛載 Drive", flush=True)
drive.mount("/content/drive")
RUN = PROJECT / "final-colab" / RUN_ID
SSD = Path("/content/rsna-final") / RUN_ID
RUN.mkdir(parents=True, exist_ok=True)
SSD.mkdir(parents=True, exist_ok=True)
''')
md("""## 1｜環境與官方初始化
固定依賴，記錄 Python、GPU 與 Torch 實況。首次安裝後如套件已載入，重新啟動 Runtime 再從第一格執行。正式模式須填入已核准的初始化摘要。""")
code('''
import subprocess, importlib.metadata as metadata
PINS = {"ultralytics":"8.3.40", "numpy":"2.4.6", "pandas":"2.2.3",
        "scikit-learn":"1.6.1", "pydicom":"3.0.1", "Pillow":"11.3.0", "albumentations":"2.0.8"}
def installed(package):
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return None
missing = [f"{package}=={v}" for package,v in PINS.items() if installed(package) != v]
if missing:
    print("安裝固定套件，以下為即時日誌", flush=True)
    subprocess.run([sys.executable, "-m", "pip", "install", *missing], check=True)
print("導入套件並檢查 GPU", flush=True)
import numpy as np
import pandas as pd
import torch, torchvision, pydicom, psutil
from ultralytics import YOLO
from ultralytics.utils.metrics import compute_ap
from PIL import Image
from tqdm.auto import tqdm
from urllib.request import urlopen
if any(installed(p) != v for p,v in PINS.items()) or np.__version__ != PINS["numpy"]:
    raise RuntimeError("套件版本不同，重新啟動並再驗證")
if not torch.cuda.is_available():
    raise RuntimeError("需要 Colab GPU")
if not hasattr(np, "trapz"):
    np.trapz = np.trapezoid
ap = compute_ap(np.array([.5, 1.]), np.array([1., .6]))[0]
if not math.isfinite(ap):
    raise RuntimeError("Ultralytics AP 相容性檢查失敗")

def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def atomic(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".pending")
    temp.write_bytes(payload)
    temp.replace(path)

def dump(path, value):
    atomic(path, (json.dumps(value, ensure_ascii=False, indent=2) + "\\n").encode())

def load(path):
    return json.loads(path.read_bytes())

def monitor(label):
    from contextlib import contextmanager
    @contextmanager
    def stage():
        start = time.monotonic()
        done = threading.Event()
        print(label, "Running", flush=True)
        with (RUN / "stage-log.jsonl").open("a",encoding="utf-8") as log:
            log.write(json.dumps({"stage":label,"status":"Running","unix":time.time()})+"\\n")
        def heartbeat():
            while not done.wait(15):
                print(f"{label} Heartbeat | {time.monotonic()-start:.0f}s | "
                      f"CPU {psutil.cpu_percent()}% RAM 可用 {psutil.virtual_memory().available/2**30:.1f} GiB "
                      f"SSD 可用 {shutil.disk_usage(SSD).free/2**30:.1f} GiB | GPU {torch.cuda.memory_allocated()/2**30:.2f} GiB allocated",
                      flush=True)
        threading.Thread(target=heartbeat, daemon=True).start()
        try:
            yield
        except BaseException:
            print(label, "Failed", flush=True)
            with (RUN / "stage-log.jsonl").open("a",encoding="utf-8") as log:
                log.write(json.dumps({"stage":label,"status":"Failed","elapsed":time.monotonic()-start})+"\\n")
            raise
        else:
            print(label, f"Completed {time.monotonic()-start:.1f}s", flush=True)
            with (RUN / "stage-log.jsonl").open("a",encoding="utf-8") as log:
                log.write(json.dumps({"stage":label,"status":"Completed","elapsed":time.monotonic()-start})+"\\n")
        finally:
            done.set()
    return stage()

INIT = SSD / "yolov8n.pt"
if not INIT.is_file():
    with monitor("官方初始化下載"), urlopen(WEIGHT_URL, timeout=40) as response:
        tmp = INIT.with_suffix(".pending")
        with tmp.open("wb") as f, tqdm(total=int(response.headers.get("Content-Length") or 0) or None,
                                      unit="B", unit_scale=True) as bar:
            while chunk := response.read(1 << 20):
                f.write(chunk)
                bar.update(len(chunk))
        tmp.replace(INIT)
init_sha = sha(INIT)
if EXPECTED_INIT_SHA256 and EXPECTED_INIT_SHA256.lower() != init_sha:
    raise ValueError("官方初始化 SHA 不一致")
ENV = {"python": sys.version, "torch": torch.__version__, "torchvision": torchvision.__version__,
       "cuda": torch.version.cuda, "gpu": torch.cuda.get_device_name(), "packages": PINS, "init": init_sha}
identity = {"mode": MODE, "run": RUN_ID, "data": str(DATA), "env": ENV, "contract": "e1-t2-d3-v1"}
identity_path = RUN / "identity.json"
if identity_path.exists() and load(identity_path) != identity:
    raise ValueError("既有 Run 環境或來源不同；使用新 Run ID")
dump(identity_path, identity)
print("初始化 SHA-256", init_sha)
''' + "\n\n" + take("src/e1.py", "verify_augmentations") + '''

import warnings
from ultralytics.data.augment import Albumentations
event = print
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    augmentation = Albumentations()
print("有效 Albumentations", verify_augmentations(augmentation,caught))
''')
md("""## 2｜重建已驗證的共同切分
原始 E0 Cell 5 的排序、分層與 seed 固定。兩份來源與兩份輸出的 SHA-256 都是強制條件。此格失敗不可啟動正式訓練。""")
code((ROOT / "notebooks/final_e1_split_cell.py").read_text(encoding="utf-8") + '''
SPLIT_OK = False
with monitor("共同切分與 SHA"):
    split_payloads = reconstruct_e1_split(DATA)
    for name, payload in split_payloads.items():
        atomic(RUN / name, payload)
    split_sha = {name: hashlib.sha256(payload).hexdigest() for name,payload in split_payloads.items()}
    dump(RUN / "split-receipt.json", split_sha)
SPLIT_OK = True
train_ids = sorted(pd.read_csv(io.BytesIO(split_payloads["train_split.csv"])).patientId)
val_ids = sorted(pd.read_csv(io.BytesIO(split_payloads["val_split.csv"])).patientId)
labels = pd.read_csv(DATA / "stage_2_train_labels.csv")
GT = {p: list(map(tuple, g[["x","y","width","height"]].to_numpy()))
      for p,g in labels[labels.Target.eq(1)].groupby("patientId")}
if MODE == "smoke":
    train_ids = sorted([p for p in train_ids if p in GT][:16] + [p for p in train_ids if p not in GT][:16])
    val_ids = sorted([p for p in val_ids if p in GT][:8] + [p for p in val_ids if p not in GT][:8])
print("Train / Validation", len(train_ids), len(val_ids))
display(pd.DataFrame({name:pd.read_csv(io.BytesIO(raw))["class"].value_counts()
                      for name,raw in split_payloads.items()}))
''')
md("""## 3｜前處理與持久快取
讀取原生 DICOM、bilinear 512、建立 YOLO 標籤。每 128 張提交一個完整 ZIP 與 SHA 回執，跨 Runtime 驗回缺失分片。""")
code('''
from contextlib import contextmanager

@contextmanager
def dicom_source(role):
    stem = "stage_2_test_images" if role == "test" else "stage_2_train_images"
    folder, archive = DATA / stem, DATA / (stem + ".zip")
    if folder.is_dir():
        yield lambda pid: (folder / (pid+".dcm")).read_bytes()
    elif archive.is_file():
        with zipfile.ZipFile(archive) as bundle:
            members = set(bundle.namelist())
            def get(pid):
                matches = [n for n in (pid+".dcm", stem+"/"+pid+".dcm") if n in members]
                if len(matches) != 1:
                    raise ValueError("DICOM ZIP 成員缺失或重複")
                return bundle.read(matches[0])
            yield get
    else:
        raise FileNotFoundError(folder)

def native_image(raw, allow_native_size=False):
    ds = pydicom.dcmread(io.BytesIO(raw))
    pixels = ds.pixel_array
    if (pixels.ndim != 2 or pixels.shape != (int(ds.Rows),int(ds.Columns))
            or (not allow_native_size and pixels.shape != (1024,1024)) or pixels.dtype != np.uint8):
        raise ValueError("DICOM 尺寸或像素契約不符")
    source=Image.fromarray(pixels)
    return source.resize((512,512), Image.Resampling.BILINEAR),list(source.size)

def valid_file(path, key):
    side = path.with_suffix(path.suffix+".json")
    return path.is_file() and side.is_file() and load(side) == {"key":key,"sha256":sha(path)}

def publish(path, payload, key):
    atomic(path,payload)
    dump(path.with_suffix(path.suffix+".json"), {"key":key,"sha256":sha(path)})

dataset = SSD / "dataset"
with monitor("Train / Validation 前處理"), dicom_source("train") as get:
    for role, ids in (("train", train_ids),("val",val_ids)):
        for start in tqdm(range(0,len(ids),128), desc=role, unit="shard"):
            batch = ids[start:start+128]
            path = RUN / "pixels" / f"{role}-{start:05d}.zip"
            raw = [get(pid) for pid in batch]
            key = {"ids":batch,"native":[hashlib.sha256(b).hexdigest() for b in raw],
                   "split":split_sha,"recipe":"bilinear512-yolo6-v1"}
            if not valid_file(path,key):
                buffer=io.BytesIO()
                with zipfile.ZipFile(buffer,"w") as z:
                    for pid,b in zip(batch,raw,strict=True):
                        png=io.BytesIO()
                        native_image(b)[0].save(png,format="PNG")
                        z.writestr(f"images/{role}/{pid}.png",png.getvalue())
                        yolo=[((x+w/2)/1024,(y+h/2)/1024,w/1024,h/1024) for x,y,w,h in GT.get(pid,())]
                        z.writestr(f"labels/{role}/{pid}.txt","\\n".join("0 "+" ".join(f"{v:.6f}" for v in box) for box in yolo))
                publish(path,buffer.getvalue(),key)
            with zipfile.ZipFile(path) as z:
                expected = {f"{group}/{role}/{pid}.{ext}" for pid in batch
                            for group,ext in (("images","png"),("labels","txt"))}
                if set(z.namelist()) != expected or z.testzip() is not None:
                    raise ValueError("快取成員不符")
                z.extractall(dataset)
yaml_path=dataset/"data.yaml"
atomic(yaml_path, f"path: {dataset}\\ntrain: images/train\\nval: images/val\\nnames: {{0: pneumonia}}\\n".encode())
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
fig,ax=plt.subplots(figsize=(4,4))
example=next(p for p in val_ids if p in GT)
ax.imshow(Image.open(dataset/"images/val"/f"{example}.png"),cmap="gray")
for x,y,w,h in GT[example]:
    ax.add_patch(Rectangle((x/2,y/2),w/2,h/2,fill=False,color="#84968a",linewidth=2))
ax.set_title("Validation GT")
ax.axis("off")
plt.show()
''')

md("""## 4｜E1 訓練與斷點
Smoke 一輪、32 張訓練影像。正式為 30 epochs。保存未 strip 的每輪 last 及 best，驗證完整回執後再續接；不同 Run 不可共用快照。""")
params = json.loads((ROOT / "results/E1/report-manifest.json").read_bytes())["training"]
code("TRAIN = " + repr(params) + '''
if not SPLIT_OK:
    raise RuntimeError("切分尚未驗收")
if MODE == "formal":
    smoke = PROJECT / "final-colab" / "smoke-final-v1" / "smoke-pass.json"
    if not (ENABLE_FORMAL and EXPECTED_INIT_SHA256 and smoke.is_file()
            and load(smoke) == {"split":split_sha,"env":ENV,"contract":identity["contract"]}):
        raise RuntimeError("須通過隔離 Smoke、核准初始化 SHA 與正式執行開關")
total = 1 if MODE == "smoke" else 30
TRAIN["epochs"] = total
checkpoint_root = RUN / "epochs"
key_train = {"identity":identity,"split":split_sha,"training":TRAIN}
snapshots = [checkpoint_root/f"{n:03d}.zip" for n in range(1,total+1)]
valid = [p for p in snapshots if valid_file(p,key_train)]
localrun = SSD / "trainer"
if localrun.exists():
    shutil.move(localrun, SSD / f"trainer-prev-{time.time_ns()}")
if valid:
    with zipfile.ZipFile(valid[-1]) as z:
        if set(z.namelist()) != {"weights/last.pt","weights/best.pt","results.csv","args.yaml"} or z.testzip():
            raise ValueError("checkpoint ZIP 不完整")
        z.extractall(localrun)
if not valid or valid[-1] != snapshots[-1]:
    model = YOLO(str(localrun/"weights/last.pt" if valid else INIT))
    def save_epoch(trainer):
        i=trainer.epoch
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,"w") as z:
            for name,source in (("weights/last.pt",trainer.last),("weights/best.pt",trainer.best),
                                ("results.csv",trainer.csv),("args.yaml",Path(trainer.save_dir)/"args.yaml")):
                z.write(source,name)
        publish(snapshots[i],buffer.getvalue(),key_train)
        print(f"已保存 epoch {i+1}/{total} | {time.strftime('%H:%M:%S')} | fitness={trainer.fitness}",flush=True)
    model.add_callback("on_model_save",save_epoch)
    with monitor("E1 training"):
        if valid:
            model.train(resume=True)
        else:
            model.train(data=str(yaml_path),project=str(SSD),name="trainer",**TRAIN)
with zipfile.ZipFile(snapshots[-1]) as z:
    completed = pd.read_csv(io.BytesIO(z.read("results.csv")),skipinitialspace=True)
    if list(completed.epoch) != list(range(1,total+1)):
        raise RuntimeError("epoch 序列未完成")
    atomic(RUN/"best.pt",z.read("weights/best.pt"))
    atomic(RUN/"results.csv",z.read("results.csv"))
    atomic(RUN/"args.yaml",z.read("args.yaml"))
weight_sha = sha(RUN/"best.pt")
fitness=.1*completed["metrics/mAP50(B)"]+.9*completed["metrics/mAP50-95(B)"]
dump(RUN/"training-complete.json",{"epochs":total,"best_sha256":weight_sha,"snapshot_sha256":sha(snapshots[-1]),
     "best_epoch_from_rounded_metrics":int(completed.loc[fitness[fitness==fitness.max()].index[-1],"epoch"])})
display(completed)
''')

md("""## 5｜固定雙視角演算法
原圖分數為 (s)，翻轉匹配分數為 (q)，一致性 (r = IoU \\sqrt{\\min(s,q)/\\max(s,q)})。T2 對原圖候選使用 (0.95s+0.05r)，再做 A Linear Soft-NMS。D3 只對保留、已匹配且修正後不越界的框，取兩中心的等權中點。""")
code("IMAGE_SIZE = 512\nIOU_THRESHOLDS = tuple(i / 100 for i in range(40, 76, 5))\n\n" + "\n\n".join([
    take("src/rsna_reference.py", "overlap"),
    take("src/e6_tta.py", "inverse", "match", "arms"),
    take("results/E6/export_p1.py", "boxes"),
    take("results/E6/archive_e1_flip.py", "flipped_xywh1024"),
    take("results/E7/round2/soft_nms_last.py", "linear_trace"),
    take("results/E6/tfm01.py", "midpoint"),
    take("src/run.py", "box_assignments"),
    take("src/rsna_ap.py", "image_precision", "score"),
    take("src/leaderboard.py", "prediction_string"),
]) + '''

def final_boxes(original, flip):
    orig=boxes(original)
    aligned=flipped_xywh1024(flip)
    pairs=match(orig,aligned,include_source_index=True)
    updated=[[arms(b[0],f["r"])["T2"],*b[1:]] for b,f in zip(orig,pairs,strict=True)]
    kept,_=linear_trace(updated,.10,.05,.50)
    result=[]
    for i,b in kept:
        coords=original["boxes"][i][1:]
        j=pairs[i].get("flip_index")
        if j is not None:
            moved=midpoint(b[2:],inverse(aligned[j])[2:])
            if moved!=b[2:]:
                x,y,w,h=moved
                coords=[x/2,y/2,(x+w)/2,(y+h)/2]
        result.append((b[0],coords))
    return kept,result

def encode_csv(rows):
    stream=io.StringIO(newline="")
    writer=csv.writer(stream)
    writer.writerow(["patientId","PredictionString"])
    writer.writerows(rows)
    return stream.getvalue().encode()
''')
md("""## 6｜固定 Validation 評估與 Test 推論
每批 16 張，保存雙視角浮點框與來源摘要。Validation 用於訓練選模，也在此報告固定最終方法的內部 AP。Smoke 只處理 16 張 Validation 與 16 張 Test。""")
code('''
SAMPLE_SHA="12317532c65ce2a92a31159fb84b3cc4deb7ab832f423a294d0ddbac5f309498"
sample_path=DATA/"stage_2_sample_submission.csv"
if sha(sample_path)!=SAMPLE_SHA:
    raise ValueError("Sample Submission SHA 不符")
sample=pd.read_csv(sample_path)
if len(sample)!=3000 or not sample.patientId.is_unique:
    raise ValueError("Test ID 契約失敗")
test_ids=list(sample.patientId) if MODE=="formal" else list(sample.patientId[:16])
detector=YOLO(str(RUN/"best.pt"))

def predict_batches(role, ids):
    with monitor(f"{role} 雙視角"), dicom_source("test" if role=="test" else "train") as get:
        for start in tqdm(range(0,len(ids),16),desc=role,unit="batch"):
            batch=ids[start:start+16]
            raw=[get(p) for p in batch]
            key={"ids":batch,"weight":weight_sha,"source":[hashlib.sha256(b).hexdigest() for b in raw],
                 "policy":"512-16-.001-.70-300-FP32"}
            path=RUN/"predictions"/f"{role}-{start:05d}.json"
            if not valid_file(path,key):
                decoded=[native_image(b,allow_native_size=role=="test") for b in raw]
                pixels=[np.repeat(np.asarray(image)[:,:,None],3,axis=2) for image,_ in decoded]
                views=[]
                for flip in (False,True):
                    frames=[np.ascontiguousarray(a[:,::-1]) for a in pixels] if flip else pixels
                    pred=detector.predict(frames,imgsz=512,conf=.001,iou=.70,max_det=300,batch=16,
                                          device=0,half=False,verbose=False)
                    rows=[]
                    for pid,item,(_,size) in zip(batch,pred,decoded,strict=True):
                        if item.orig_shape!=(512,512):
                            raise ValueError("推論座標框架錯誤")
                        arrays=zip(item.boxes.conf.tolist(),item.boxes.xyxy.tolist(),strict=True)
                        rows.append({"patientId":pid,"size":size,"boxes":[[s,*b] for s,b in arrays]})
                    views.append(rows)
                publish(path,json.dumps(views,allow_nan=False).encode(),key)
            for original,flip in zip(*load(path),strict=True):
                if original["patientId"]!=flip["patientId"]:
                    raise ValueError("跨視角 ID 不一致")
                yield original,flip

def evaluate_rows():
    candidates=[]
    examples=[]
    fp=Counter()
    counts=Counter()
    hits=Counter()
    for a,b in predict_batches("val",val_ids):
        pid=a["patientId"]
        t2,d3=final_boxes(a,b)
        truth=GT.get(pid,[])
        pred=[[s,0,2*x,2*y,2*(u-x),2*(v-y)] for s,(x,y,u,v) in d3]
        candidates.append({"patientId":pid,"gt":truth,"predictions":pred})
        matches=box_assignments([(p[0],p[2:]) for p in pred],truth,.50)
        def size(box):
            area=box[2]*box[3]
            return "Small" if area<=46255.333333333336 else "Medium" if area<=88339 else "Large"
        counts.update(size(box) for box in truth)
        hits.update(size(truth[j]) for _,j,_ in matches if j is not None)
        matched={j for _,j,_ in matches if j is not None}
        for i,j,_ in matches:
            if j is not None:
                continue
            ious=[overlap(pred[i][2:],g) for g in truth]
            fp["Background" if not truth else "Duplicate" if any(ious[k]>=.50 for k in matched)
               else "Localization" if 0<max(ious)<.50 else "Other"]+=1
        if len(examples)<3 and t2 and any(old[1][2:]!=new[2:] for old,new in zip(t2,pred,strict=True)):
            examples.append((pid,truth,a["boxes"],b["boxes"],t2,pred))
    return {**score(candidates,.05),"size_recall":{k:hits[k]/n for k,n in counts.items()},
            "size_gt":dict(counts),"false_positives":dict(fp)},examples

summary, examples=evaluate_rows()
dump(RUN/"evaluation.json",summary)
dump(RUN/"examples.json",examples)
display(pd.DataFrame([summary["mean_image_precision_by_iou"]]))
print("RSNA-style AP",summary["mean_image_ap"],"| Official Metric Parity: INCONCLUSIVE")

submission=[]
sizes={}
for original,flip in predict_batches("test",test_ids):
    _, retained=final_boxes(original,flip)
    sizes[original["patientId"]]=original["size"]
    submission.append((original["patientId"],prediction_string(retained,original["size"],.05)))
if [p for p,_ in submission]!=test_ids:
    raise ValueError("Test 輸出順序不符")
box_count=0
for pid, value in submission:
    parts=value.split()
    if len(parts)%5:
        raise ValueError("PredictionString 欄數錯誤")
    for start in range(0,len(parts),5):
        s=float(parts[start])
        x,y,w,h=map(int,parts[start+1:start+5])
        width,height=sizes[pid]
        if not (.05<s<=1 and min(x,y)>=0 and min(w,h)>0 and x+w<=width and y+h<=height):
            raise ValueError("CSV 框不合法")
        box_count+=1
csv_path=RUN / ("smoke-preview.csv" if MODE=="smoke" else "submission.csv")
atomic(csv_path,encode_csv(submission))
dump(RUN/"submission-receipt.json",{"rows":len(submission),"boxes":box_count,
     "empty":sum(not s for _,s in submission),"sha256":sha(csv_path),"weight_sha256":weight_sha})
display(load(RUN/"submission-receipt.json"))
''')
md("""## 7｜成果、輸出與繳交
圖表使用本次 Run。教學用 Notebook 請在 Colab 儲存並下載含輸出的版本；權重、CSV、原始病例與備份只留在私有位置。""")
code('''
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
palette=["#859ba5","#9c89a0","#84968a","#b69c85"]
plt.rcParams["axes.prop_cycle"]=plt.cycler(color=palette)
with dicom_source("train") as get:
    for pid,truth,original,flip,t2,d3 in examples[:2]:
        image=native_image(get(pid))[0]
        fig,axs=plt.subplots(1,4,figsize=(13,4))
        views=([b[2:] for _,b in t2],[b[2:] for b in d3],
               [b[2:] for b in boxes({"boxes":original})],
               [inverse(b)[2:] for b in flipped_xywh1024({"boxes":flip})])
        for ax,title,rects in zip(axs,("T2","D3","Original","Flip → Original"),views):
            ax.imshow(image,cmap="gray")
            for group,color in ((rects,palette[0]),(truth,palette[3])):
                for x,y,w,h in group:
                    ax.add_patch(Rectangle((x/2,y/2),w/2,h/2,fill=False,color=color))
            ax.set_title(title)
            ax.axis("off")
        plt.show()
fig,axes=plt.subplots(1,3,figsize=(14,4))
for ax, select, title in zip(axes[:2],("loss","metrics/"),("Loss","YOLO metrics")):
    for col in completed.columns:
        if select in col:
            ax.plot(completed.epoch,completed[col],label=col)
    ax.set_title(title)
    ax.legend(fontsize=7)
axes[2].bar(summary["mean_image_precision_by_iou"].keys(),summary["mean_image_precision_by_iou"].values())
axes[2].set_title("RSNA-style AP by IoU")
fig.tight_layout()
fig.savefig(RUN/"performance.png",dpi=150)
plt.show()
fig,ax=plt.subplots(figsize=(5,3))
for col in [col for col in completed.columns if col.startswith("lr/")]:
    ax.plot(completed.epoch,completed[col],label=col)
ax.set_title("Learning rate")
ax.legend()
fig.savefig(RUN/"learning-rate.png",dpi=150,bbox_inches="tight")
plt.show()
fig,ax=plt.subplots(figsize=(5,3))
ax.bar(summary["size_recall"].keys(),summary["size_recall"].values(),color=palette[:3])
ax.set_ylim(0,1)
ax.set_title("Validation recall by GT size")
fig.savefig(RUN/"size-recall.png",dpi=150,bbox_inches="tight")
plt.show()
members=[RUN/name for name in ("identity.json","split-receipt.json","training-complete.json",
    "results.csv","args.yaml","evaluation.json","submission-receipt.json","performance.png","size-recall.png","learning-rate.png","stage-log.jsonl","best.pt")]
members.append(csv_path)
manifest={path.name:sha(path) for path in members}
dump(RUN/"intake-manifest.json",manifest)
archive=RUN/"final-intake.zip"
temp=archive.with_suffix(".pending")
with monitor("Intake 封裝"), zipfile.ZipFile(temp,"w") as z:
    for path in tqdm(members+[RUN/"intake-manifest.json"],unit="file"):
        z.write(path,path.name)
with zipfile.ZipFile(temp) as z:
    if z.testzip() or any(hashlib.sha256(z.read(name)).hexdigest()!=digest for name,digest in manifest.items()):
        raise RuntimeError("Intake 驗收失敗")
temp.replace(archive)
atomic(archive.with_suffix(".zip.sha256"),(sha(archive)+"\\n").encode())
if MODE=="smoke":
    dump(RUN/"smoke-pass.json",{"split":split_sha,"env":ENV,"contract":identity["contract"]})
    print("Smoke PASS：驗收 1 epoch、兩個視角、Validation 與 Test 各 16 張")
print(archive, sha(archive))
# 需要瀏覽器下載時，使用 colab_files.download(str(archive))
''')

nb = dict(cells=cells, metadata={"kernelspec": {"display_name":"Python 3","language":"python","name":"python3"},
                                "accelerator":"GPU"}, nbformat=4, nbformat_minor=2)
(ROOT/"notebooks/RSNA_Final_YOLOv8n_TTA_D3.ipynb").write_bytes(
    (json.dumps(nb,ensure_ascii=False,indent=1)+"\n").encode())
