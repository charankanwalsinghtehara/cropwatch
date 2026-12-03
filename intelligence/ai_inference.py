import json
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageStat


class ModelUnavailableError(RuntimeError):
    pass


class UnsupportedImageError(ValueError):
    pass


def validate_and_preprocess(image_file):
    try:
        image_file.seek(0)
        image = Image.open(image_file).convert("RGB")
        image.verify()
        image_file.seek(0)
        image = Image.open(image_file).convert("RGB")
    except Exception as exc:
        raise UnsupportedImageError("The uploaded image is corrupted or is not a readable photograph.") from exc

    width, height = image.size
    if width < 128 or height < 128:
        raise UnsupportedImageError("The photograph is too small. Please take a clear close-up photograph.")

    grayscale = image.convert("L").resize((64, 64))
    extrema = grayscale.getextrema()
    if extrema and extrema[1] - extrema[0] < 25:
        raise UnsupportedImageError("Unable to identify an agricultural subject. The photograph appears too uniform or blurred.")

    variance = ImageStat.Stat(grayscale).stddev[0]
    if variance < 8:
        raise UnsupportedImageError("Unable to identify a supported pest or crop disease. Please take another clear photograph.")

    return image


class ONNXCropAdapter:
    def __init__(self):
        self.model_path = os.getenv("CROPWATCH_AI_MODEL_PATH", "").strip()
        self.labels_path = os.getenv("CROPWATCH_AI_LABELS_PATH", "").strip()
        self.model_version = os.getenv("CROPWATCH_AI_MODEL_VERSION", "configured-model")

    def available(self):
        return bool(self.model_path and self.labels_path and Path(self.model_path).is_file() and Path(self.labels_path).is_file())

    def predict(self, image):
        if not self.available():
            raise ModelUnavailableError(
                "No configured local crop identification model is installed. "
                "Set CROPWATCH_AI_MODEL_PATH and CROPWATCH_AI_LABELS_PATH."
            )

        try:
            import onnxruntime as ort
        except Exception as exc:
            raise ModelUnavailableError("ONNX Runtime is unavailable in this Django environment.") from exc

        with open(self.labels_path, "r", encoding="utf-8") as labels_file:
            labels = json.load(labels_file)
        if isinstance(labels, dict):
            labels = [labels[str(index)] if str(index) in labels else labels.get(str(index), "") for index in range(len(labels))]
        if not isinstance(labels, list) or not labels:
            raise ModelUnavailableError("The configured AI labels file must contain a JSON list or index mapping of supported labels.")

        session = ort.InferenceSession(self.model_path, providers=["CPUExecutionProvider"])
        input_meta = session.get_inputs()[0]
        input_name = input_meta.name
        input_shape = input_meta.shape
        target_size = (224, 224)
        if isinstance(input_shape, list) and len(input_shape) == 4:
            if isinstance(input_shape[2], int) and isinstance(input_shape[3], int):
                target_size = (input_shape[3], input_shape[2])

        resized = image.resize(target_size, Image.Resampling.BILINEAR)
        array = np.asarray(resized).astype(np.float32) / 255.0
        array = (array - np.array([0.485, 0.456, 0.406], dtype=np.float32)) / np.array([0.229, 0.224, 0.225], dtype=np.float32)
        array = np.transpose(array, (2, 0, 1))[None, ...]

        outputs = session.run(None, {input_name: array})
        logits = np.asarray(outputs[0]).reshape(-1)
        if logits.size != len(labels):
            raise ModelUnavailableError(
                f"Configured model outputs {logits.size} classes but the labels file contains {len(labels)} labels."
            )
        logits = logits - np.max(logits)
        probabilities = np.exp(logits) / np.sum(np.exp(logits))
        ranked = np.argsort(probabilities)[::-1][:min(5, len(labels))]

        prediction = {
            "label": labels[int(ranked[0])],
            "confidence": float(probabilities[int(ranked[0])]),
            "alternatives": [
                {"label": labels[int(index)], "confidence": float(probabilities[int(index)])}
                for index in ranked[1:]
            ],
        }
        return prediction
