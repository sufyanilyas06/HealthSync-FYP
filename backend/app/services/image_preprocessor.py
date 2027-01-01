"""
HealthSync Image Pre-processing & Quality Assurance Module
Implements computer-vision filters to prepare diagnostic lab reports for OCR:
- Blur detection via Laplacian variance (Quality Gate / Retake Prompt)
- Grayscale conversion & Gaussian noise suppression
- Contrast Limited Adaptive Histogram Equalization (CLAHE)
- Automatic orientation deskewing
"""

import math
from typing import Tuple, Union
import numpy as np

try:
    import cv2
    OPENCV_AVAILABLE = True
except ImportError:
    OPENCV_AVAILABLE = False


def check_image_legibility(
    image: np.ndarray,
    blur_threshold: float = 85.0,
    min_width: int = 320,
    min_height: int = 320
) -> Tuple[bool, float, str]:
    """
    Evaluates image quality against diagnostic legibility criteria.
    Uses Laplacian variance to quantify sharpness and blur.
    
    Returns:
        (is_valid, blur_score, message)
    """
    if not OPENCV_AVAILABLE:
        # Fallback if cv2 not loaded yet
        return True, 150.0, "Clarity gate bypassed (OpenCV not loaded)"

    if image is None or image.size == 0:
        return False, 0.0, "Empty or corrupted image payload."

    h, w = image.shape[:2]
    if w < min_width or h < min_height:
        return (
            False,
            0.0,
            f"Image resolution too low ({w}x{h}). Minimum required for diagnostic accuracy is {min_width}x{min_height}."
        )

    # Convert to grayscale for variance calculation
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image

    # Focus metric: variance of the Laplacian
    laplacian = cv2.Laplacian(gray, cv2.CV_64F)
    variance = float(laplacian.var())

    if variance < blur_threshold:
        return (
            False,
            round(variance, 2),
            f"Image is too blurry (sharpness score {variance:.1f} < threshold {blur_threshold:.1f}). "
            "Please align the report inside the frame in good light on a flat surface and retake."
        )

    return True, round(variance, 2), "Image quality and sharpness are acceptable for OCR processing."


def deskew_image(image: np.ndarray) -> Tuple[np.ndarray, float]:
    """
    Detects text orientation skew angle and applies affine rotation correction.
    """
    if not OPENCV_AVAILABLE or image is None:
        return image, 0.0

    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image

    # Invert binary image so text pixels are white
    thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]

    # Find non-zero coordinates to determine bounding box angle
    coords = np.column_stack(np.where(thresh > 0))
    if len(coords) < 50:
        return image, 0.0

    rect = cv2.minAreaRect(coords)
    angle = rect[-1]

    # Normalize angle to [-45, 45] range
    if angle < -45:
        angle = -(90 + angle)
    elif angle > 45:
        angle = 90 - angle

    # Only rotate if skew is notable (> 0.5 degrees) and physically realistic (< 30 degrees)
    if abs(angle) > 0.5 and abs(angle) < 30.0:
        (h, w) = image.shape[:2]
        center = (w // 2, h // 2)
        M = cv2.getRotationMatrix2D(center, angle, 1.0)
        deskewed = cv2.warpAffine(
            image,
            M,
            (w, h),
            flags=cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE
        )
        return deskewed, round(angle, 2)

    return image, 0.0


def preprocess_for_ocr(image: np.ndarray) -> np.ndarray:
    """
    Applies image enhancement pipeline to maximize OCR character recognition:
    1. Grayscale conversion
    2. Light Gaussian noise filtering
    3. CLAHE contrast enhancement for text distinction
    4. Deskew orientation correction
    """
    if not OPENCV_AVAILABLE or image is None:
        return image

    # 1. Grayscale
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image.copy()

    # 2. Gaussian Blur (subtle noise reduction)
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)

    # 3. CLAHE (Contrast Limited Adaptive Histogram Equalization)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(blurred)

    # 4. Deskew
    deskewed, _ = deskew_image(enhanced)

    return deskewed


def prepare_upscaled_ocr_image(image: np.ndarray, target_max_dim: int = 2200) -> np.ndarray:
    """
    Produces a crisp, upscaled grayscale image WITHOUT Gaussian smoothing or aggressive CLAHE.
    Ideal for digital lab screenshots, WhatsApp-compressed reports, and small-font tables
    (e.g. Chughtai Lab 739x501 scans where text height is only ~9px before upscaling).
    """
    if not OPENCV_AVAILABLE or image is None:
        return image

    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image.copy()

    h, w = gray.shape[:2]
    longest = max(h, w)
    if longest > 0 and longest < target_max_dim:
        scale = min(3.0, float(target_max_dim) / float(longest))
        gray = cv2.resize(
            gray,
            (int(round(w * scale)), int(round(h * scale))),
            interpolation=cv2.INTER_CUBIC,
        )

    # Light unsharp mask to sharpen thin table digits without amplifying background noise
    soft = cv2.GaussianBlur(gray, (0, 0), 1.0)
    sharpened = cv2.addWeighted(gray, 1.45, soft, -0.45, 0)
    return sharpened


def load_image_from_bytes(image_bytes: bytes) -> np.ndarray:
    """Decodes raw byte array into an OpenCV BGR numpy image."""
    if not OPENCV_AVAILABLE:
        return None
    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    return img
