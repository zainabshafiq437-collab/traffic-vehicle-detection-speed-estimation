# Face Recognition Attendance System

A webcam-based attendance system. It detects and recognises faces, writes attendance to an Excel file (once per person per day), greets the person by voice, and asks the owner for permission when an unknown person appears.

> **About this project.** I built it as a learning project with the help of an AI assistant (ChatGPT). I tested it on my own laptop with a small set of people, as described below. It is a prototype, not a security product. Please read the Limitations section.

## What it does

| Step | Method |
|------|--------|
| Face detection | YuNet (OpenCV `FaceDetectorYN`) |
| Face recognition | SFace (OpenCV `FaceRecognizerSF`), 128-number face code compared by cosine similarity |
| Attendance | `openpyxl`, one row per person per day in `attendance/attendance.xlsx` |
| Voice | Windows built-in speech (PowerShell `System.Speech`) |
| Unknown person | Says "Unknown person" 3 times, shows a red banner and asks **Y** (open door) / **N** (keep closed) |
| Door | Screen shows `DOOR OPEN`. An optional Arduino command (`USE_ARDUINO`) exists in the code but **was not tested with real hardware** |

A person is only accepted after 5 consecutive matching frames, and the best match must beat the second-best by a margin, to reduce wrong matches.

## Files

```
FaceAttendance/
├── README.md
├── requirements.txt
├── get_models.py          # downloads the 2 small ONNX models (run once)
├── add_faces_sface.py     # registers a person: saves 20 photos from the webcam
└── attendance_sface.py    # live recognition + attendance + voice + permission
```

The folders `known_faces/` (photos of registered people), `attendance/` (Excel output) and `models/` are created on your own computer and are **not** included in this repository, because they contain personal data or are downloaded automatically.

## How to run (Windows)

```
pip install -r requirements.txt
python get_models.py              # once
python add_faces_sface.py         # type a name, look at the camera, 20 photos are saved
python attendance_sface.py        # live attendance, press Q to quit
```

Register at least 2 people for the recognition margin to work well. If you register only one person, anyone similar may be accepted.

## What I tested

A small manual test on my own laptop webcam, with 2 registered people (38 usable photos):

- **Registered person (me):** recognised as "Zainab", attendance written to Excel, voice said "Welcome", match score about 0.52 to 0.62.
- **Unknown people:** shown as "Unknown - Not Registered" with scores about 0.20 to 0.45. The voice alarm and the Y/N permission screen worked. With no answer, the door stayed closed.
- **3 faces in one frame:** all three were detected at once. My face was recognised; the two unknown faces stayed Unknown.
- Faces that were too small or far away were skipped ("Qareeb aao").

This was a short demo, not a proper evaluation. I did **not** measure accuracy, false accept rate or false reject rate.

## Limitations

- **No liveness detection.** A photo of a registered person shown on a phone was accepted as that person. Do not use this for real security.
- Tested with very few people, one camera and normal room light. Accuracy with many people, bad light or masks is unknown.
- `MATCH_THRESHOLD = 0.45` was chosen by hand from my own tests.
- Windows only (uses DirectShow camera and Windows speech).
- The Arduino door part is only a code hook (`USE_ARDUINO = False`) and was never tested on hardware.
- Excel must be closed while the program is running, otherwise it retries every 5 seconds.

## Privacy

Face photos are personal data. Only register people who agree, and do not upload `known_faces/` to a public place.

## Future work

- Add liveness / anti-spoofing check.
- Measure accuracy on a proper labelled test set with more people.
- Test the Arduino servo door on real hardware.
- Cross-platform voice and camera support.

## Author

Zainab Shafeeq: BS Information Technology, The Islamia University of Bahawalpur. Interests: AI, Computer Vision, Data Science.

## Acknowledgements

OpenCV and the OpenCV Zoo models (YuNet, SFace). Built with the help of ChatGPT.
