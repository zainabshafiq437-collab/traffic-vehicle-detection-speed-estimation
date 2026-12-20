# ============================================================
# attendance_sface.py  -  Behtar face pehchan + attendance + awaz + darwaza
# ============================================================
# Ye file kya karti hai?
# 1) known_faces ki photos se har person ka "face code" (128 numbers) banati hai (SFace model)
# 2) Webcam se live face dhoondti hai (YuNet) aur code match karti hai
# 3) Known banda: naam SIRF EK BAAR bolti hai, Excel me attendance (din me 1 baar), darwaza khulta hai
# 4) Unknown banda: 3 baar "Unknown person" bolti hai aur Y/N se permission maangti hai
# 5) USE_ARDUINO = True karo to darwaza (servo) bhi Arduino se khulega
# ============================================================

import cv2                                       # OpenCV: camera, detection, recognition
import os                                        # Files/folders
import re                                        # Text saaf karne ke liye
import sys                                       # Windows hai ya nahi, pata karne ke liye
import time                                      # Timers
import subprocess                                # Awaz bolne wala Windows tool chalane ke liye
import numpy as np                               # Numbers ka hisaab (face codes)
from datetime import datetime                    # Aaj ki date aur time
from openpyxl import Workbook, load_workbook     # Excel file banana/padhna

try:
    import winsound                              # Windows ki beep
except ImportError:
    winsound = None

try:
    import serial                                # pyserial: Arduino se USB baat
except ImportError:
    serial = None

# ---------- Rastay ----------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))              # Is file ka folder
KNOWN_DIR = os.path.join(BASE_DIR, "known_faces")                  # Known faces
ATT_DIR = os.path.join(BASE_DIR, "attendance")                     # Attendance folder
EXCEL_FILE = os.path.join(ATT_DIR, "attendance.xlsx")              # Excel file
DET_MODEL = os.path.join(BASE_DIR, "models", "face_detection_yunet_2023mar.onnx")      # Face dhoondne wala
REC_MODEL = os.path.join(BASE_DIR, "models", "face_recognition_sface_2021dec.onnx")    # Face pehchanne wala

# ---------- Pehchan ki settings (yahan se tune karo) ----------
MATCH_THRESHOLD = 0.45  # Match score is se UPAR ho tab pehchana (zyada = behtar match). Anjaan Zainab ban jaye to 0.55 karo
MARGIN = 0.05           # Pehle aur doosre banda ke score me kam az kam itna farq ho (do milte chehron me galti se bachao)
MIN_FACE_WIDTH = 90     # Is se chhota face ignore (bohat door ya dhundhla)
HITS_NEEDED = 5         # Lagataar itne frames wahi banda pehchane tab attendance/darwaza

# ---------- Awaz + darwaza ki settings ----------
VOICE_ON = True           # False karo to awaz band
VOICE_VOLUME = 100        # 0-100 (100 = full). Windows ki volume bhi upar rakho
VISIT_GAP = 10            # Known banda itne second nazar na aye to agli baar naya visit (dobara naam bolega)
UNKNOWN_FRAMES = 10       # Lagataar itne frames Unknown rahe tab alarm
UNKNOWN_TIMES = 3         # "Unknown person" kitni baar bolna hai
UNKNOWN_ASK_GAP = 30      # Permission dobara maangne se pehle kam az kam itne second
PERMISSION_TIMEOUT = 20   # Y/N ka intezar itne second (jawab na aye to darwaza band)
OPEN_TEXT_SEC = 5         # Screen par "DOOR OPEN" itni der dikhao

# ---------- Arduino ----------
USE_ARDUINO = False       # Jab Arduino + servo lag jaye to True karo
ARDUINO_PORT = "COM3"     # Apna COM port (Arduino IDE ya Device Manager me dikhta hai)
BAUD_RATE = 9600          # Arduino code wali speed


# ------------------------------------------------------------
# Awaz: laptop ke speaker se bolna (Windows ki apni awaz)
# ------------------------------------------------------------
speech_process = None                                              # Abhi chal rahi awaz

def speak(text, interrupt=False):
    global speech_process
    if not VOICE_ON:
        return
    if speech_process is not None and speech_process.poll() is None:   # Koi awaz chal rahi hai
        if not interrupt:                                          # Aam baat: beech me mat bolo
            return
        try:
            speech_process.terminate()                             # Zaroori baat: purani awaz rok do
        except Exception:
            pass
    clean = re.sub(r"[^A-Za-z0-9 .,]", "", text)                   # Sirf safe letters
    print("[AWAZ]", clean)                                         # Cmd me bhi dikhao (check karne ke liye)
    if sys.platform != "win32":
        return
    command = ("Add-Type -AssemblyName System.Speech; "
               "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
               "$s.Volume = " + str(VOICE_VOLUME) + "; "
               "$s.Speak('" + clean + "')")
    try:
        speech_process = subprocess.Popen(
            ["powershell", "-NoProfile", "-Command", command],
            creationflags=0x08000000)                              # Alag window na khule
    except Exception as error:
        print("Awaz nahi chali:", error)


def send_open(arduino):
    # Arduino ko 'O' (Open) bhejo. Arduino na ho to False.
    if arduino is None:
        return False
    try:
        arduino.write(b"O")
        return True
    except Exception as error:
        print("Arduino ko command nahi gayi:", error)
        return False


# ------------------------------------------------------------
# Face dhoondna aur face ka code banana
# ------------------------------------------------------------
def make_detector(size):                                           # YuNet: face kahan hai
    if hasattr(cv2.FaceDetectorYN, "create"):
        return cv2.FaceDetectorYN.create(DET_MODEL, "", size, 0.85, 0.3, 5000)
    return cv2.FaceDetectorYN_create(DET_MODEL, "", size, 0.85, 0.3, 5000)


def make_recognizer():                                             # SFace: face kis ka hai
    if hasattr(cv2.FaceRecognizerSF, "create"):
        return cv2.FaceRecognizerSF.create(REC_MODEL, "")
    return cv2.FaceRecognizerSF_create(REC_MODEL, "")


def get_faces(detector, img):                                      # Tasveer ke saare faces
    h, w = img.shape[:2]
    detector.setInputSize((w, h))                                  # Detector ko size batao
    _, faces = detector.detect(img)
    if faces is None:
        return []
    return list(faces)


def face_feature(recognizer, img, face):                           # Face ka 128-number code
    aligned = recognizer.alignCrop(img, face)                      # Face seedha karke kaato
    feat = recognizer.feature(aligned).flatten().astype(np.float32)
    norm = np.linalg.norm(feat)                                    # Lambai nikalo
    if norm == 0:
        return feat
    return feat / norm                                             # Barabar lambai (cosine ke liye)


# ------------------------------------------------------------
# Function 1: Known faces ki photos load karo
# ------------------------------------------------------------
def load_known(detector, recognizer):
    feats = []                                                     # Har photo ka code
    names = []                                                     # Us code ka naam

    if not os.path.isdir(KNOWN_DIR):
        print("known_faces folder nahi mila! Pehle add_faces_sface.py chalao.")
        return np.zeros((0, 128), dtype=np.float32), names

    for person in sorted(os.listdir(KNOWN_DIR)):                   # Har person ka folder
        folder = os.path.join(KNOWN_DIR, person)
        if not os.path.isdir(folder):
            continue
        used = 0
        skipped = 0
        for file_name in os.listdir(folder):                       # Har photo
            if not file_name.lower().endswith((".jpg", ".jpeg", ".png")):
                continue
            img = cv2.imread(os.path.join(folder, file_name))      # Colour photo padho
            if img is None:
                skipped += 1
                continue
            if img.shape[1] > 800:                                 # Bohat bari ho to chhoti karo
                scale = 800.0 / img.shape[1]
                img = cv2.resize(img, (800, int(img.shape[0] * scale)))
            faces = get_faces(detector, img)
            if len(faces) == 0:                                    # Face nahi mila
                skipped += 1
                continue
            face = max(faces, key=lambda f: f[2] * f[3])           # Sab se bara face
            feats.append(face_feature(recognizer, img, face))
            names.append(person)
            used += 1
        print(f"  {person}: {used} photos use hui, {skipped} skip")
        if used == 0 and skipped > 0:
            print(f"  ({person} ki photos naye add_faces_sface.py se dobara lo)")

    if len(feats) == 0:
        return np.zeros((0, 128), dtype=np.float32), names
    return np.array(feats, dtype=np.float32), names


# ------------------------------------------------------------
# Function 2: Pehchano - kon hai?
# ------------------------------------------------------------
def identify(feat, db_feats, db_names):
    sims = db_feats @ feat                                         # Har photo se match score (cosine)
    scores = {}
    for person in set(db_names):                                   # Har person ka score
        idx = [i for i, n in enumerate(db_names) if n == person]
        top = np.sort(sims[idx])[::-1][:3]                         # Uski 3 behtareen photos
        scores[person] = float(np.mean(top))                       # Un ka average
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    best_name, best = ranked[0]                                    # Sab se zyada match
    second = ranked[1][1] if len(ranked) > 1 else -1.0             # Doosra number
    if best >= MATCH_THRESHOLD and (best - second) >= MARGIN:      # Dono shart poori?
        return best_name, best
    return None, best                                              # Unknown


# ------------------------------------------------------------
# Excel ke functions
# ------------------------------------------------------------
def setup_excel():
    os.makedirs(ATT_DIR, exist_ok=True)
    if not os.path.exists(EXCEL_FILE):
        wb = Workbook()
        ws = wb.active
        ws.title = "Attendance"
        ws.append(["Name", "Date", "Time", "Status"])              # Headings
        wb.save(EXCEL_FILE)
        print("Nayi attendance.xlsx ban gayi.")


def load_today_marked(today):
    marked = {}
    ws = load_workbook(EXCEL_FILE).active
    for row in ws.iter_rows(min_row=2, values_only=True):
        if row[0] and row[1] == today:
            marked[row[0]] = row[2]
    return marked


def mark_attendance(name, today, time_text):
    try:
        wb = load_workbook(EXCEL_FILE)
        ws = wb.active
        ws.append([name, today, time_text, "Present"])
        wb.save(EXCEL_FILE)
        print(f"Attendance Done: {name} | {today} | {time_text}")
        if winsound is not None:
            try:
                winsound.Beep(1000, 300)
            except Exception:
                pass
        return True
    except PermissionError:                                        # Excel khuli hui hai
        print("attendance.xlsx band karo (Excel me khuli hai). 5 second baad dobara try hoga.")
        return False


def draw_label(frame, text, x, y, color):                          # Rang ki patti + text
    font = cv2.FONT_HERSHEY_SIMPLEX
    (tw, th), _ = cv2.getTextSize(text, font, 0.6, 2)
    top = y - th - 12
    if top < 0:
        top = y + 5
    cv2.rectangle(frame, (x, top), (x + tw + 10, top + th + 10), color, cv2.FILLED)
    cv2.putText(frame, text, (x + 5, top + th + 3), font, 0.6, (255, 255, 255), 2)


# ============================================================
# MAIN PROGRAM
# ============================================================
def main():
    if not (os.path.exists(DET_MODEL) and os.path.exists(REC_MODEL)):
        print("Model files nahi mili! Pehle ye chalao:  python get_models.py")
        return

    detector = make_detector((640, 480))
    recognizer = make_recognizer()

    print("Known faces load ho rahi hain... (thora intezar)")
    db_feats, db_names = load_known(detector, recognizer)
    if len(db_names) == 0:
        print("Koi photo use nahi hui! Pehle add_faces_sface.py chalao.")
        return
    print(f"Total {len(db_names)} photos. Log:", sorted(set(db_names)))

    setup_excel()
    current_date = datetime.now().strftime("%Y-%m-%d")
    marked_today = load_today_marked(current_date)
    hits = {}                                                      # Har banda lagataar kitne frames pehchana gaya
    retry_after = {}                                               # Excel error ke baad dobara try
    last_seen = {}                                                 # Known banda aakhri baar kab nazar aya
    unknown_hits = 0                                               # Lagataar Unknown frames
    waiting_permission = False                                     # Y/N ka intezar?
    ask_time = 0
    last_unknown_asked = 0
    last_open = 0                                                  # Darwaza aakhri baar kab khula

    # --- Arduino (agar USE_ARDUINO True ho) ---
    arduino = None
    if USE_ARDUINO:
        if serial is None:
            print("pyserial nahi mila (pip install pyserial). Sirf software mode chalega.")
        else:
            try:
                arduino = serial.Serial(ARDUINO_PORT, BAUD_RATE, timeout=1)
                time.sleep(2)                                      # Arduino restart hota hai
                print("Arduino connect ho gaya:", ARDUINO_PORT)
            except Exception as error:
                arduino = None
                print("Arduino nahi mila (" + ARDUINO_PORT + "). Sirf software mode chalega.")
                print("Wajah:", error)

    # --- Camera ---
    cam = None
    for index in (0, 1):
        test_cam = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if test_cam.isOpened():
            cam = test_cam
            break
        test_cam.release()
    if cam is None:
        print("Camera nahi mila! Zoom/Teams/Chrome ka camera band karo.")
        return
    print("Camera chal gaya! Band karne ke liye Q dabao.")

    while True:
        ok, frame = cam.read()
        if not ok:
            print("Camera se image nahi aa rahi.")
            break

        today = datetime.now().strftime("%Y-%m-%d")               # Raat 12 ke baad nayi date
        if today != current_date:
            current_date = today
            marked_today = {}
            hits = {}

        faces = get_faces(detector, frame)                         # Faces dhoondo
        seen_now = set()
        seen_unknown = False

        for face in faces:
            x, y, w, h = [int(v) for v in face[:4]]
            x, y = max(0, x), max(0, y)
            if w < MIN_FACE_WIDTH:                                 # Bohat chhota face
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 255), 2)
                draw_label(frame, "Qareeb aao", x, y, (0, 160, 200))
                continue

            feat = face_feature(recognizer, frame, face)           # Face ka code
            name, score = identify(feat, db_feats, db_names)       # Kon hai?

            if name is not None:                                   # ---- KNOWN ----
                seen_now.add(name)
                hits[name] = hits.get(name, 0) + 1

                # Pakka pehchana jaye: naam SIRF EK BAAR bolo + darwaza kholo
                if hits[name] >= HITS_NEEDED:
                    if time.time() - last_seen.get(name, 0) > VISIT_GAP:    # Naya visit
                        speak("Welcome " + name)
                        if send_open(arduino):
                            print("Door Open command bheji:", name)
                        last_open = time.time()
                    last_seen[name] = time.time()

                # Attendance (din me ek baar)
                if name not in marked_today and hits[name] >= HITS_NEEDED:
                    if time.time() >= retry_after.get(name, 0):
                        time_text = datetime.now().strftime("%I:%M %p")
                        if mark_attendance(name, current_date, time_text):
                            marked_today[name] = time_text
                        else:
                            retry_after[name] = time.time() + 5

                if name in marked_today:
                    text = f"{name} - Attendance Marked - {marked_today[name]}"
                    color = (0, 160, 0)                            # Hara
                else:
                    text = f"{name} - Checking..."
                    color = (0, 140, 255)                          # Orange
            else:                                                  # ---- UNKNOWN ----
                text = "Unknown - Not Registered"
                color = (0, 0, 255)                                # Laal
                seen_unknown = True
                unknown_hits += 1
                if (unknown_hits >= UNKNOWN_FRAMES and not waiting_permission
                        and time.time() - last_unknown_asked > UNKNOWN_ASK_GAP):
                    speak(" ".join(["Unknown person."] * UNKNOWN_TIMES)
                          + " Press Y to open the door, or N to keep it closed.", interrupt=True)
                    waiting_permission = True
                    ask_time = time.time()
                    last_unknown_asked = time.time()
                    print("Unknown banda hai! Darwaza kholna hai? Y = Haan, N = Nahi (camera window par click karke dabao)")

            cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
            draw_label(frame, text, x, y, color)
            cv2.putText(frame, f"match: {score:.2f}", (x, y + h + 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)   # Score (tune karne ke liye)

        if not seen_unknown:                                       # Lagataar Unknown ginte hain
            unknown_hits = 0
        for person in list(hits.keys()):                           # Jo is frame me nahi dikha
            if person not in seen_now:
                hits[person] = 0

        if len(faces) == 0:
            cv2.putText(frame, "Face nahi mila - camera ke samne aao", (10, frame.shape[0] - 15),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

        cv2.putText(frame, "Face Attendance | Q = Quit", (10, 25),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)

        if time.time() - last_open < OPEN_TEXT_SEC:                # Darwaza abhi khula hai
            cv2.putText(frame, "DOOR OPEN", (10, 55),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

        if waiting_permission:                                     # Permission maangi ja rahi hai
            cv2.rectangle(frame, (0, frame.shape[0] - 60), (frame.shape[1], frame.shape[0]), (0, 0, 255), cv2.FILLED)
            cv2.putText(frame, "UNKNOWN PERSON! Open door?   Y = Yes    N = No",
                        (10, frame.shape[0] - 22), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)

        cv2.imshow("Face Attendance", frame)

        key = cv2.waitKey(1) & 0xFF                                # Keyboard ka button
        if key == ord("q"):
            break

        if waiting_permission:                                     # Y/N sirf permission ke waqt chalta hai
            if key in (ord("y"), ord("Y")):                        # Owner ne Haan kaha
                waiting_permission = False
                speak("Door opened.", interrupt=True)
                if send_open(arduino):
                    print("Owner ne permission di. Door Open command bheji.")
                else:
                    print("Owner ne permission di. (Arduino nahi laga, sirf screen par DOOR OPEN)")
                last_open = time.time()
            elif key in (ord("n"), ord("N")):                      # Owner ne Nahi kaha
                waiting_permission = False
                speak("Door stays closed.", interrupt=True)
                print("Owner ne mana kiya. Darwaza band raha.")
            elif time.time() - ask_time > PERMISSION_TIMEOUT:      # Jawab nahi aya
                waiting_permission = False
                print("Jawab nahi aya. Darwaza band raha.")

    cam.release()
    cv2.destroyAllWindows()
    if arduino is not None:
        arduino.close()
    print("Program band. Excel file:", EXCEL_FILE)


if __name__ == "__main__":
    main()
