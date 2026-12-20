# ============================================================
# add_faces_sface.py  -  Nayi person ki 20 photos webcam se lo (naya, behtar tareeqa)
# ============================================================
# Ye file kya karti hai?
# 1) Naam poochti hai (e.g. Zainab)
# 2) known_faces\<naam>\ folder banati hai
# 3) YuNet model se face dhoondti hai
# 4) 20 photos AUTOMATIC save karti hai (poori tasveer, sirf chehra crop nahi)
# 5) Screen par batati hai: seedha dekho / left / right / upar / neeche
# ============================================================

import cv2          # OpenCV: camera aur face detection
import os           # Folder/file banane ke liye
import time         # Do photos ke beech gap ke liye

# ---------- Settings ----------
TOTAL_PHOTOS = 20       # Kitni photos leni hain
GAP_SECONDS = 0.6       # Do photos ke beech kitna wait
MIN_FACE_WIDTH = 120    # Face is se chhota ho to "qareeb aao" kahenge

BASE_DIR = os.path.dirname(os.path.abspath(__file__))              # Is file ka folder
KNOWN_DIR = os.path.join(BASE_DIR, "known_faces")                  # known_faces folder
DET_MODEL = os.path.join(BASE_DIR, "models", "face_detection_yunet_2023mar.onnx")   # Face dhoondne wala model

# Har 4 photos ke baad naya hukm (taake alag alag angle ki photos aayein)
POSES = ["Seedha dekho", "Thora LEFT dekho", "Thora RIGHT dekho", "Thora UPAR dekho", "Thora NEECHE dekho"]


def make_detector(size):                                           # Face detector banao
    if hasattr(cv2.FaceDetectorYN, "create"):                      # Naya OpenCV
        return cv2.FaceDetectorYN.create(DET_MODEL, "", size, 0.85, 0.3, 5000)
    return cv2.FaceDetectorYN_create(DET_MODEL, "", size, 0.85, 0.3, 5000)   # Purana OpenCV


def get_faces(detector, img):                                      # Tasveer me saare faces dhoondo
    h, w = img.shape[:2]                                           # Tasveer ki lambai/chaurai
    detector.setInputSize((w, h))                                  # Detector ko size batao
    _, faces = detector.detect(img)                                # Faces dhoondo
    if faces is None:                                              # Koi face nahi
        return []
    return list(faces)


def main():
    if not os.path.exists(DET_MODEL):                              # Model file maujood hai?
        print("Model file nahi mili! Pehle ye chalao:  python get_models.py")
        return

    name = input("Person ka naam likho (e.g. Zainab): ").strip()   # Naam poocho
    if name == "":
        print("Naam khali hai! Dobara program chalao.")
        return
    if not name.isascii():                                         # Urdu letters folder me masla karte hain
        print("Naam sirf English letters me likho (e.g. Zainab).")
        return
    for ch in '\\/:*?"<>|':                                        # Windows folder name me ye symbol nahi chalte
        if ch in name:
            print("Naam me ye symbol nahi chalta:", ch)
            return

    person_folder = os.path.join(KNOWN_DIR, name)                  # known_faces\Zainab
    os.makedirs(person_folder, exist_ok=True)                      # Folder banao
    old = [f for f in os.listdir(person_folder) if f.lower().endswith((".jpg", ".jpeg", ".png"))]
    photo_number = len(old) + 1                                    # Purani photos overwrite na hon

    cam = None
    for index in (0, 1):                                           # Camera 0, phir 1
        test_cam = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if test_cam.isOpened():
            cam = test_cam
            break
        test_cam.release()
    if cam is None:
        print("Camera nahi mila! Zoom/Teams/Chrome ka camera band karo.")
        return

    detector = make_detector((640, 480))                           # Detector tayyar
    print("\nCamera chal gaya! Photos khud save hongi. Screen par likha hukm maano.")
    print("Sirf 1 banda camera ke samne ho. Q dabao = band.\n")

    saved = 0                                                      # Ab tak kitni photos save huin
    last_save = 0                                                  # Aakhri photo kab li
    message = "Camera ke samne aao"

    while saved < TOTAL_PHOTOS:
        ok, frame = cam.read()                                     # Camera se frame lo
        if not ok:
            print("Camera se image nahi aa rahi.")
            break

        faces = get_faces(detector, frame)                         # Faces dhoondo
        show = frame.copy()                                        # Dikhane ke liye copy (asal frame saaf rahe)

        if len(faces) == 0:
            message = "Face nahi mila! Roshni theek karo"
        elif len(faces) > 1:
            message = "Sirf 1 banda camera me ho!"
        else:
            x, y, w, h = [int(v) for v in faces[0][:4]]            # Face ki jagah
            cv2.rectangle(show, (x, y), (x + w, y + h), (0, 255, 0), 2)
            if w < MIN_FACE_WIDTH:                                 # Bohat door hai
                message = "Camera ke qareeb aao"
            else:
                message = POSES[(saved // 4) % len(POSES)]         # Ab kya karna hai
                if time.time() - last_save >= GAP_SECONDS:         # Gap guzar gaya
                    file_path = os.path.join(person_folder, f"{name}_{photo_number}.jpg")
                    if cv2.imwrite(file_path, frame):              # Poori tasveer save karo
                        saved += 1
                        photo_number += 1
                        last_save = time.time()
                        print("Saved:", os.path.basename(file_path))
                    else:
                        print("Photo save nahi hui! Folder check karo:", person_folder)
                        break

        cv2.putText(show, f"Photos Saved: {saved}/{TOTAL_PHOTOS}", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        cv2.putText(show, message, (10, show.shape[0] - 15),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)
        cv2.imshow("Add Faces - Q = quit", show)

        if cv2.waitKey(1) & 0xFF == ord("q"):
            print("Aapne Q dabaya, band kar rahe hain.")
            break

    cam.release()
    cv2.destroyAllWindows()
    print(f"\nKaam khatam! {saved} photos '{person_folder}' me save huin.")


main()
