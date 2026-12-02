"""On-device People Memory inference. Captures are processed in memory."""
from functools import lru_cache
from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path
from threading import Lock
import os


MODEL_SETTINGS = {
    "face": ("SPARK_PEOPLE_YUNET_MODEL", "SPARK_PEOPLE_SFACE_MODEL"),
    "voice": ("SPARK_PEOPLE_SPEAKER_MODEL",),
}
MODEL_FILES = {
    "face": ("face_detection_yunet_2023mar.onnx", "face_recognition_sface_2021dec.onnx"),
    "voice": ("3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx",),
}
LOCAL_MODELS = Path(__file__).resolve().parents[1] / ".venv" / "people-models"
MODEL_LOCK = Lock()


def model_paths(modality):
    return tuple(os.environ.get(key) or str(LOCAL_MODELS / filename)
                 for key, filename in zip(MODEL_SETTINGS[modality], MODEL_FILES[modality]))


def availability():
    result = {}
    for modality, module in (("face", "cv2"), ("voice", "sherpa_onnx")):
        missing = [key for key, path in zip(MODEL_SETTINGS[modality], model_paths(modality))
                   if not path or not Path(path).is_file()]
        if find_spec(module) is None:
            missing.append(module)
        result[modality] = {"configured": not missing, "missing": missing}
    return result


@lru_cache(maxsize=4)
def load_model(modality, files):
    paths = [path for path, _, _ in files]
    digest = sha256()
    for path in paths:
        with open(path, "rb") as model_file:
            for block in iter(lambda: model_file.read(1024 * 1024), b""):
                digest.update(block)
    if modality == "face":
        import cv2
        model = (cv2.FaceDetectorYN.create(paths[0], "", (640, 480), 0.9),
                 cv2.FaceRecognizerSF.create(paths[1], ""))
    else:
        import sherpa_onnx
        config = sherpa_onnx.SpeakerEmbeddingExtractorConfig(
            model=paths[0], num_threads=1, debug=False, provider="cpu",
        )
        if not config.validate():
            raise ValueError("The local speaker model configuration is invalid.")
        model = sherpa_onnx.SpeakerEmbeddingExtractor(config)
    return digest.hexdigest(), model


def embedding(modality, capture):
    import numpy as np

    status = availability()[modality]
    if not status["configured"]:
        raise ValueError("Configure local recognition first. Missing " + ", ".join(status["missing"]))
    if not isinstance(capture, bytes) or not capture or len(capture) > 350_000:
        raise ValueError("Capture is empty or exceeds the local sample limit.")
    paths = [Path(value).resolve() for value in model_paths(modality)]
    try:
        files = tuple((str(path), path.stat().st_size, path.stat().st_mtime_ns) for path in paths)
        with MODEL_LOCK:
            version, model = load_model(modality, files)
            if modality == "face":
                import cv2
                if not capture.startswith(b"\xff\xd8"):
                    raise ValueError("Capture a JPEG using the People Memory camera.")
                image = cv2.imdecode(np.frombuffer(capture, dtype=np.uint8), cv2.IMREAD_COLOR)
                if image is None or max(image.shape[:2]) > 720 or image.mean() < 40:
                    raise ValueError("Use a well-lit face in the camera preview.")
                detector, recognizer = model
                detector.setInputSize((image.shape[1], image.shape[0]))
                _, faces = detector.detect(image)
                if faces is None or len(faces) != 1 or min(faces[0][2:4]) < 85:
                    raise ValueError("Center one face in the camera and move closer.")
                vector = recognizer.feature(recognizer.alignCrop(image, faces[0]))
            else:
                if len(capture) % 2 or not 48_000 <= len(capture) <= 160_000:
                    raise ValueError("Record 1.5–5 seconds of speech.")
                samples = np.frombuffer(capture, dtype="<i2").astype(np.float32) / 32768
                if np.sqrt(np.mean(samples ** 2)) < 0.012 or np.mean(abs(samples) > 0.98) > 0.03:
                    raise ValueError("Repeat the phrase at a clear, comfortable volume.")
                stream = model.create_stream()
                stream.accept_waveform(16000, samples)
                if not model.is_ready(stream):
                    raise ValueError("Record a longer sample.")
                stream.input_finished()
                vector = model.compute(stream)
    except (ImportError, OSError, RuntimeError) as error:
        raise ValueError("The local recognition model could not run.") from error
    vector = np.asarray(vector, dtype=float).ravel()
    magnitude = np.linalg.norm(vector)
    if not 1 <= len(vector) <= 4096 or not np.isfinite(magnitude) or magnitude == 0:
        raise ValueError("The local model returned an invalid template.")
    return version, (vector / magnitude).tolist()
