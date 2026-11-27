import base64

import cv2
import numpy as np


def decode_image_bytes(data: bytes) -> np.ndarray:
    """Decode raw image bytes into a BGR OpenCV image array."""
    if not data:
        raise ValueError("El archivo de imagen está vacío.")
    np_arr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if img is None or img.size == 0:
        raise ValueError("No se pudo decodificar la imagen proporcionada.")
    return img


def apply_normalized_crop(
    img: np.ndarray,
    crop_x: float | None = None,
    crop_y: float | None = None,
    crop_w: float | None = None,
    crop_h: float | None = None,
) -> np.ndarray:
    """Crop a BGR or grayscale image using normalized [0..1] coordinates."""
    if None in (crop_x, crop_y, crop_w, crop_h):
        return img

    assert crop_x is not None and crop_y is not None
    assert crop_w is not None and crop_h is not None

    h, w = img.shape[:2]
    x1 = max(0, min(w - 1, int(round(crop_x * w))))
    y1 = max(0, min(h - 1, int(round(crop_y * h))))
    x2 = max(x1 + 1, min(w, int(round((crop_x + crop_w) * w))))
    y2 = max(y1 + 1, min(h, int(round((crop_y + crop_h) * h))))
    return img[y1:y2, x1:x2]


def to_grayscale(img: np.ndarray) -> np.ndarray:
    """Convert BGR image to grayscale if needed."""
    if img.ndim == 2:
        return img
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def to_binary_mask(gray: np.ndarray) -> np.ndarray:
    """Produce a denoised binary foreground mask for both silhouettes and camera photos."""
    extreme_pixels = np.count_nonzero((gray < 30) | (gray > 225))
    near_binary_ratio = extreme_pixels / float(gray.size)

    if near_binary_ratio > 0.85:
        _, binary = cv2.threshold(gray, 128, 255, cv2.THRESH_BINARY)
    else:
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        _, binary = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        border_pixels = np.concatenate([binary[0, :], binary[-1, :], binary[:, 0], binary[:, -1]])
        white_border_ratio = (
            np.count_nonzero(border_pixels > 127) / border_pixels.size
            if border_pixels.size > 0
            else 0.0
        )
        if white_border_ratio > 0.75:
            binary = cv2.bitwise_not(binary)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    cleaned = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel)
    return cleaned


def encode_png_base64(img: np.ndarray) -> str:
    """Encode an OpenCV image array to a PNG base64 string."""
    success, buf = cv2.imencode(".png", img)
    if not success:
        raise ValueError("No se pudo codificar la vista previa umbralizada.")
    return base64.b64encode(buf.tobytes()).decode("ascii")
