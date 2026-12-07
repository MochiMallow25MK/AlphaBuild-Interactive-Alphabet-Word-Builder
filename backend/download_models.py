# Downloads the two small face models (about 30 MB in total) into the models folder.
# Run it once:   python download_models.py
#   1. Face recognition model (MobileFaceNet, from the InsightFace "buffalo_sc" pack)
#   2. Facial expression model (EfficientNet-B0, from the HSEmotion / EmotiEffLib project)
# Both are meant for research and teaching use.

import os
import urllib.request
import zipfile

import config

FACE_ZIP = "https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_sc.zip"
EMOTION_URL = ("https://raw.githubusercontent.com/sb-ai-lab/EmotiEffLib/main/models/"
               "affectnet_emotions/onnx/enet_b0_8_best_afew.onnx")


def download(url, target):
    print("Downloading", os.path.basename(target), "...")
    urllib.request.urlretrieve(url, target)
    print("  saved,", round(os.path.getsize(target) / 1024 / 1024, 1), "MB")


def main():
    os.makedirs(config.MODEL_DIR, exist_ok=True)

    face_model = os.path.join(config.MODEL_DIR, "w600k_mbf.onnx")
    if os.path.exists(face_model):
        print("Face recognition model already there.")
    else:
        zip_path = os.path.join(config.MODEL_DIR, "buffalo_sc.zip")
        download(FACE_ZIP, zip_path)
        with zipfile.ZipFile(zip_path) as z:
            with z.open("w600k_mbf.onnx") as source, open(face_model, "wb") as target:
                target.write(source.read())
        os.remove(zip_path)
        print("  face recognition model ready")

    emotion_model = os.path.join(config.MODEL_DIR, "enet_b0_8_best_afew.onnx")
    if os.path.exists(emotion_model):
        print("Expression model already there.")
    else:
        download(EMOTION_URL, emotion_model)

    print("Done.")


main()
