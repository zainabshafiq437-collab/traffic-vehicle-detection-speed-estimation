# TrafficSense AI: Vehicle Detection, Classification & Speed Estimation from Overhead Video

A computer-vision pipeline that **detects, classifies, tracks and estimates the speed** of vehicles from an overhead camera, built in two stages:

1. **Real traffic footage:** a pretrained YOLOv8 + ByteTrack pipeline on drone/overhead stock videos.
2. **Physical prototype:** a scaled road model built by me (wooden board, toy vehicles, phone camera). I collected and labelled my own dataset and **fine-tuned YOLOv8s** on it.

![demo](demo.gif)

*Unseen arrangement of the toy road. Each box shows track ID, class and estimated speed (cm/s).*

> **Honest scope note.** This is a student prototype. The numbers below come from a small, self-made dataset and a hand-held phone camera. Please read the [Limitations](#limitations) section before drawing conclusions.

---

## What it does

| Step | Method |
|---|---|
| Detection + classification | YOLOv8 (Ultralytics) |
| Tracking | ByteTrack (via `model.track`) |
| Class stability | Per-track **majority vote** over all frames of a track |
| Speed | Box-centre displacement over 10 frames × scale (cm per pixel) ÷ time |

Classes (7): `car`, `truck`, `Bus`, `Bike`, `Train`, `Person`, `Animal`.

## Stage 1: Real overhead traffic video (pretrained models)

I used **pretrained** YOLOv8 weights (COCO and a VisDrone checkpoint). I did **not** train these. Findings from one motorway clip:

- Stable tracks were counted against a manual count (line-crossing / slit-scan, about 61 vehicles). The tracker produced more IDs than vehicles because tracks fragment, so **unique track IDs are not a vehicle count**.
- A typical speed of about 87 km/h was obtained using an *assumed* car length of 4.5 m to set the scale, so the speed is only approximate and was not checked against ground truth.
- Domain gap: COCO weights are trained on ground-level photos, not drone views.

Stock footage was used for these experiments and is not redistributed in this repo.

## Stage 2: Physical prototype (my own dataset and model)

**Setup:** 25 cm × 48 cm road board, phone camera looking down, toy cars/truck/bus/bike/train and figures pulled by thread.

**Dataset:** 436 labelled images (photos plus frames from videos), 7 classes, labelled by hand in Roboflow. Approximate box counts: car ~238, Animal ~228, truck ~161, Bike ~109, Person ~89, Bus ~75, Train ~64.
Split randomly 70 / 20 / 10 → **305 train / 87 valid / 44 test**. Images resized to 640×640 (fit, black edges). No augmentation was added at export time (Ultralytics' default training augmentations were active).

**Model:** YOLOv8s, COCO-pretrained, fine-tuned for 60 epochs (early stopping at epoch 49, best at epoch 29), image size 640, one T4 GPU, about 6 minutes.

### Results (held-out split from the same collection)

| Split | Images | mAP50 | mAP50-95 |
|---|---|---|---|
| Valid | 87 | **0.941** | 0.457 |
| Test | 44 | **0.945** | 0.470 |

Per-class AP50:

| Class | Valid | Test (instances in test) |
|---|---|---|
| car | 0.965 | 0.966 (27) |
| Animal | 0.919 | 0.920 (24) |
| truck | 0.901 | 0.919 (19) |
| Bike | 0.948 | 1.000 (11) |
| Person | 0.923 | 0.810 (5) |
| Bus | 0.938 | 1.000 (3) |
| Train | 0.990 | 1.000 (6) |

Treat these as an optimistic estimate: the images come from a few similar scenes, so train and test frames look alike, and several test classes have only a handful of examples (Bus 3, Person 5; Person recall on test was 0.33).

### Test on a new video (qualitative)

I recorded a new 36 s video with a different arrangement of the same road and toys (`demo_unseen_video.mp4`, 478×850). By visual inspection of sampled frames:

- Most vehicles and animals were boxed with the right class and stable ID, and speeds were drawn on the video.
- One false positive: a foreground red cloth at the bottom edge was tracked as a car.
- Tracks fragmented: **39 stable track IDs for roughly 15–18 physical objects**.
- Stationary objects show about 0.2–0.9 cm/s, which gives the noise floor (hand-held camera + box jitter). Moving toys were about 3–12 cm/s.

No ground-truth labels exist for this video, so I report no accuracy number for it.

## Run it

```bash
pip install -r requirements.txt

# detect + track + speed on a video (scale: real cm per image pixel)
python track_speed.py --video your_video.mp4 --weights toy_best.pt \
       --scale-cm-per-px 0.056 --out output.mp4

# re-train from the Roboflow YOLOv8 export (included in this folder)
python train.py --zip toy-traffic-dataset.zip
```

Setting the scale: measure one real length in the scene (e.g. road width 25 cm), measure how many pixels it spans in the video, and divide. For my video, about 25 cm ≈ 450 px, so about 0.056 cm/px.

## Repository layout

```
TrafficSenseAI/
├── README.md
├── requirements.txt
├── track_speed.py                 # detection + tracking + class voting + speed
├── train.py                       # fine-tuning (re-split 70/20/10 + YOLOv8s)
├── toy_best.pt                    # fine-tuned weights
├── demo_unseen_video.mp4          # result on a new, unseen arrangement
├── demo.gif                       # preview
├── toy-traffic-dataset.zip        # my labelled dataset (Roboflow YOLOv8 export)
└── TrafficSenseAI_Colab.ipynb     # the Colab notebook I worked in (raw, includes early experiments)
```

## Limitations

- **Speed is approximate.** One global scale (cm/px) from the road width; the camera was hand-held and not perpendicular, so perspective and camera shake add error. It was **not validated against measured ground truth**.
- **Small, self-made dataset** (436 images); random split from similar scenes, so mAP is optimistic. Same board and toys in the unseen video, so it is not a fully independent test.
- **Track fragmentation:** unique track IDs ≠ number of objects.
- **Low-resolution test video** (478×850, compressed by messaging app).
- **Stage 1 used pretrained models** without training; its speed scale is an assumption.
- A scaled toy road is not real traffic. Real-world use needs real, labelled traffic data.

## Future work

- Fixed camera on a stand + a measured speed test (known distance, timed) to report speed error.
- Camera calibration / homography for perspective-correct speed.
- Collect real traffic data and re-train; improve tracker settings to reduce ID switches.
- Congestion detection on top of the tracks (the topic of my final year project: AI-based traffic congestion detection).

## Author

**Zainab Shafeeq**: BS Information Technology, The Islamia University of Bahawalpur.
Interests: AI, Computer Vision, Data Science.

## Acknowledgements

[Ultralytics YOLOv8](https://github.com/ultralytics/ultralytics) · [ByteTrack](https://github.com/ifzhang/ByteTrack) · [Roboflow](https://roboflow.com) for annotation.
