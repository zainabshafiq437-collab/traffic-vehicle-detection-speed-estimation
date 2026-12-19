"""Detect, classify, track and estimate the speed of toy vehicles in a video.

Usage:
    python track_speed.py --video my_video.mp4 --weights toy_best.pt \
        --scale-cm-per-px 0.056 --out output.mp4

Speed is approximate: it is the displacement of a box centre over WIN frames,
converted to cm/s with a single scale factor (cm per pixel) measured from a known
real-world length (e.g. the road width). It does not correct for camera motion
or perspective.
"""
import argparse
import collections
import os
import shutil
import subprocess

import cv2
import numpy as np
from ultralytics import YOLO


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--video", required=True)
    p.add_argument("--weights", default="toy_best.pt")
    p.add_argument("--out", default="output.mp4")
    p.add_argument("--scale-cm-per-px", type=float, default=0.056,
                   help="real centimetres per image pixel (road ~25 cm wide ~ 450 px)")
    p.add_argument("--win", type=int, default=10, help="frames used for each speed estimate")
    p.add_argument("--conf", type=float, default=0.25)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--min-frames", type=int, default=15,
                   help="a track must live at least this long to count as 'stable'")
    p.add_argument("--max-frames", type=int, default=0, help="debug: stop after N frames")
    p.add_argument("--tracker", default="bytetrack.yaml")
    return p.parse_args()


def main():
    a = parse_args()
    model = YOLO(a.weights)
    names = model.names

    cap = cv2.VideoCapture(a.video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    cap.release()

    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    raw = a.out + ".raw.mp4"
    writer = None
    hist = collections.defaultdict(list)          # id -> [(frame, cx, cy)]
    votes = collections.defaultdict(collections.Counter)
    speeds = collections.defaultdict(list)

    stream = model.track(source=a.video, tracker=a.tracker, conf=a.conf, iou=0.5,
                         agnostic_nms=True, imgsz=a.imgsz, stream=True, verbose=False)
    for i, r in enumerate(stream):
        if a.max_frames and i >= a.max_frames:
            break
        frame = r.orig_img.copy()
        if writer is None:
            h, w = frame.shape[:2]
            writer = cv2.VideoWriter(raw, cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
        if r.boxes is not None and r.boxes.id is not None:
            ids = r.boxes.id.int().tolist()
            cls = r.boxes.cls.int().tolist()
            for tid, c, (x1, y1, x2, y2) in zip(ids, cls, r.boxes.xyxy.tolist()):
                cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
                hist[tid].append((i, cx, cy))
                votes[tid][names[c]] += 1                       # per-track class voting
                label = votes[tid].most_common(1)[0][0]
                v = None
                if len(hist[tid]) > a.win:
                    fi, px, py = hist[tid][-a.win - 1]
                    dt = (i - fi) / fps
                    if dt > 0:
                        v = np.hypot(cx - px, cy - py) / dt * a.scale_cm_per_px
                        speeds[tid].append(v)
                txt = f"id{tid} {label}" + (f" {v:.0f}cm/s" if v is not None else "")
                cv2.rectangle(frame, (int(x1), int(y1)), (int(x2), int(y2)), (0, 255, 255), 2)
                cv2.putText(frame, txt, (int(x1), max(15, int(y1) - 5)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1, cv2.LINE_AA)
        writer.write(frame)
    if writer is not None:
        writer.release()

    # re-encode to H.264 so the video plays everywhere (needs ffmpeg)
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-i", raw, "-vcodec", "libx264", "-crf", "26",
                        "-preset", "veryfast", "-pix_fmt", "yuv420p", a.out,
                        "-loglevel", "error"])
        os.remove(raw)
    else:
        os.replace(raw, a.out)

    stable = {t: h for t, h in hist.items() if len(h) >= a.min_frames}
    counts = collections.Counter(votes[t].most_common(1)[0][0] for t in stable)
    print(f"Unique track IDs: {len(hist)}")
    print(f"Stable tracks (>= {a.min_frames} frames): {len(stable)}")
    print("Per class:", dict(counts))
    print("\nID  class     frames  median speed (cm/s)")
    for t in sorted(stable):
        cname = votes[t].most_common(1)[0][0]
        sp = f"{np.median(speeds[t]):.1f}" if speeds[t] else "-"
        print(f"{t:<3} {cname:<9} {len(hist[t]):<7} {sp}")
    print("\nSaved:", a.out)


if __name__ == "__main__":
    main()
