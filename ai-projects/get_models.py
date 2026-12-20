# ============================================================
# get_models.py  -  2 chhoti AI model files download karo (sirf EK BAAR chalani hai)
# ============================================================
# Ye file kya karti hai?
# 1) "models" naam ka folder banati hai
# 2) Face dhoondne wala model (YuNet, ~0.2 MB) download karti hai
# 3) Face pehchanne wala model (SFace, ~37 MB) download karti hai
# ============================================================

import os                      # Folder banane ke liye
import urllib.request          # Internet se file download karne ke liye

BASE_DIR = os.path.dirname(os.path.abspath(__file__))     # Is file ka folder
MODEL_DIR = os.path.join(BASE_DIR, "models")              # models folder ka rasta

# (file ka naam, download ke links, kam az kam size bytes me)
MODELS = [
    ("face_detection_yunet_2023mar.onnx",
     ["https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
      "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"],
     100_000),
    ("face_recognition_sface_2021dec.onnx",
     ["https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx",
      "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_recognition_sface/face_recognition_sface_2021dec.onnx"],
     20_000_000),
]


def show_progress(blocks, block_size, total):                 # Download ka percent dikhane ke liye
    if total > 0:
        percent = min(100, blocks * block_size * 100 // total)
        print(f"\r   {percent}%", end="", flush=True)


def main():
    os.makedirs(MODEL_DIR, exist_ok=True)                     # models folder banao
    all_ok = True

    for file_name, links, min_size in MODELS:
        path = os.path.join(MODEL_DIR, file_name)

        if os.path.exists(path) and os.path.getsize(path) >= min_size:   # Pehle se download hai
            print("Pehle se maujood hai:", file_name)
            continue

        done = False
        for link in links:                                    # Ek link na chale to doosra try karo
            try:
                print("Download ho rahi hai:", file_name)
                urllib.request.urlretrieve(link, path, show_progress)
                print()
                if os.path.getsize(path) >= min_size:         # Size theek hai?
                    print("   OK!")
                    done = True
                    break
                print("   File adhoori/ghalat aayi, doosra link try karte hain...")
                os.remove(path)
            except Exception as error:                        # Internet ka masla
                print("\n   Link nahi chala:", error)
                if os.path.exists(path):
                    os.remove(path)

        if not done:
            all_ok = False
            print("\n>>> Ye file khud download karo (browser me ye link kholo, Download dabao):")
            print("   ", links[0])
            print("    aur is folder me rakho:", MODEL_DIR)

    if all_ok:
        print("\nSab models tayyar hain! Ab add_faces_sface.py chalao.")
    else:
        print("\nKuch files download nahi hui. Upar wale links se khud download kar lo.")


main()
