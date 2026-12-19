"""Fine-tune YOLOv8s on the toy road dataset exported from Roboflow (YOLOv8 format).

Usage:
    python train.py --zip toy-traffic.v1i.yolov8.zip --out runs

The Roboflow export had everything in one split, so this script re-splits the
images randomly 70 / 20 / 10 (train / valid / test) with a fixed seed.
NOTE: frames come from a small set of similar scenes, so random splitting is
optimistic. Judge the model on a new, unseen video as well.
"""
import argparse
import glob
import os
import random
import shutil
import zipfile

import yaml
from ultralytics import YOLO


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--zip", required=True, help="Roboflow YOLOv8 export (.zip)")
    p.add_argument("--out", default="runs")
    p.add_argument("--epochs", type=int, default=60)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args()

    raw_dir, split_dir = "dataset_raw", "dataset_split"
    shutil.rmtree(raw_dir, ignore_errors=True)
    zipfile.ZipFile(a.zip).extractall(raw_dir)

    pairs = []
    for img in glob.glob(f"{raw_dir}/**/images/*", recursive=True):
        if img.lower().endswith((".jpg", ".jpeg", ".png")):
            lbl = os.path.splitext(img.replace("/images/", "/labels/"))[0] + ".txt"
            pairs.append((img, lbl))
    random.seed(a.seed)
    random.shuffle(pairs)
    n = len(pairs)
    n_tr, n_va = int(0.7 * n), int(0.2 * n)
    splits = {"train": pairs[:n_tr], "valid": pairs[n_tr:n_tr + n_va], "test": pairs[n_tr + n_va:]}

    shutil.rmtree(split_dir, ignore_errors=True)
    for name, items in splits.items():
        os.makedirs(f"{split_dir}/{name}/images", exist_ok=True)
        os.makedirs(f"{split_dir}/{name}/labels", exist_ok=True)
        for img, lbl in items:
            shutil.copy(img, f"{split_dir}/{name}/images/")
            out = f"{split_dir}/{name}/labels/" + os.path.splitext(os.path.basename(img))[0] + ".txt"
            if os.path.exists(lbl):
                shutil.copy(lbl, out)
            else:
                open(out, "w").close()
        print(name, len(items))

    names = yaml.safe_load(open(f"{raw_dir}/data.yaml"))["names"]
    if isinstance(names, dict):
        names = [names[k] for k in sorted(names)]
    cfg = {"path": os.path.abspath(split_dir), "train": "train/images",
           "val": "valid/images", "test": "test/images", "names": names}
    with open("data_fixed.yaml", "w") as f:
        yaml.safe_dump(cfg, f)
    print("Classes:", names)

    model = YOLO("yolov8s.pt")                      # COCO-pretrained starting point
    model.train(data="data_fixed.yaml", epochs=a.epochs, imgsz=a.imgsz, batch=a.batch,
                patience=20, workers=2, project=a.out, name="toy_v1", exist_ok=True)
    best = str(model.trainer.best)
    print("Best weights:", best)

    m = YOLO(best)
    for sp in ("val", "test"):
        r = m.val(data="data_fixed.yaml", split=sp, imgsz=a.imgsz)
        print(f"\n=== {sp} === mAP50: {r.box.map50:.3f} | mAP50-95: {r.box.map:.3f}")
        for i, ap in zip(r.box.ap_class_index, r.box.ap50):
            print(f"  {names[int(i)]}: AP50 = {ap:.3f}")


if __name__ == "__main__":
    main()
