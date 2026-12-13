from __future__ import annotations

from pathlib import Path

import cv2
import fitz
import numpy as np


A4_PORTRAIT = (1240, 1754)
A4_LANDSCAPE = (1754, 1240)


def _order_points(points: np.ndarray) -> np.ndarray:
    points = points.astype(np.float32)
    result = np.zeros((4, 2), dtype=np.float32)
    summed = points.sum(axis=1)
    diff = np.diff(points, axis=1).ravel()
    result[0] = points[np.argmin(summed)]
    result[2] = points[np.argmax(summed)]
    result[1] = points[np.argmin(diff)]
    result[3] = points[np.argmax(diff)]
    return result


def _prepare_analysis_masks(image: np.ndarray) -> list[np.ndarray]:
    height, width = image.shape[:2]
    scale = min(1.0, 1600.0 / max(width, height))
    resized = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

    lab = cv2.cvtColor(resized, cv2.COLOR_BGR2LAB)
    luminance, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8))
    luminance = clahe.apply(luminance)
    corrected = cv2.merge((luminance, a, b))
    corrected_bgr = cv2.cvtColor(corrected, cv2.COLOR_LAB2BGR)

    gray = cv2.cvtColor(corrected_bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.bilateralFilter(gray, 7, 55, 55)

    masks: list[np.ndarray] = []

    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    masks.append(cv2.Canny(blurred, 35, 110))

    median = float(np.median(gray))
    lower = int(max(0, 0.66 * median))
    upper = int(min(255, 1.33 * median))
    masks.append(cv2.Canny(blurred, lower, upper))

    adaptive = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        35,
        10,
    )
    masks.append(adaptive)

    _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    masks.append(otsu)

    hsv = cv2.cvtColor(resized, cv2.COLOR_BGR2HSV)
    saturation = hsv[:, :, 1]
    _, saturation_mask = cv2.threshold(saturation, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    masks.append(saturation_mask)

    kernel_close = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
    kernel_dilate = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    prepared_masks: list[np.ndarray] = []
    for mask in masks:
        closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel_close, iterations=2)
        closed = cv2.dilate(closed, kernel_dilate, iterations=1)
        prepared_masks.append(closed)

    return prepared_masks


def _is_valid_document_candidate(
    corners: np.ndarray,
    image_area: float,
) -> bool:
    if corners.shape != (4, 2):
        return False

    corners = corners.astype(np.float32)
    if not cv2.isContourConvex(corners.reshape(-1, 1, 2)):
        return False

    area = abs(cv2.contourArea(corners.reshape(-1, 1, 2)))
    if area < image_area * 0.10 or area > image_area * 0.995:
        return False

    ordered = _order_points(corners)
    width = max(
        np.linalg.norm(ordered[0] - ordered[1]),
        np.linalg.norm(ordered[2] - ordered[3]),
    )
    height = max(
        np.linalg.norm(ordered[1] - ordered[2]),
        np.linalg.norm(ordered[0] - ordered[3]),
    )
    if width < 80 or height < 80:
        return False

    aspect = max(width, height) / max(min(width, height), 1.0)
    if aspect < 1.05 or aspect > 2.20:
        return False

    for index in range(4):
        previous = ordered[index - 1]
        current = ordered[index]
        following = ordered[(index + 1) % 4]
        vector_a = previous - current
        vector_b = following - current
        denominator = np.linalg.norm(vector_a) * np.linalg.norm(vector_b)
        if denominator < 1:
            return False
        cosine = float(np.dot(vector_a, vector_b) / denominator)
        cosine = max(-1.0, min(1.0, cosine))
        angle = abs(np.degrees(np.arccos(cosine)))
        if angle < 35 or angle > 145:
            return False

    return True


def _candidate_score(corners: np.ndarray, image_shape: tuple[int, int]) -> float:
    ordered = _order_points(corners)
    area = abs(cv2.contourArea(ordered.reshape(-1, 1, 2)))
    image_area = image_shape[0] * image_shape[1]

    width = max(
        np.linalg.norm(ordered[0] - ordered[1]),
        np.linalg.norm(ordered[2] - ordered[3]),
    )
    height = max(
        np.linalg.norm(ordered[1] - ordered[2]),
        np.linalg.norm(ordered[0] - ordered[3]),
    )
    aspect = max(width, height) / max(min(width, height), 1.0)
    a4_aspect = 1.414
    aspect_score = max(0.0, 1.0 - abs(aspect - a4_aspect) / 1.2)

    margins = (
        ordered[:, 0].min(),
        ordered[:, 1].min(),
        image_shape[1] - ordered[:, 0].max(),
        image_shape[0] - ordered[:, 1].max(),
    )
    margin_score = max(0.0, 1.0 - sum(max(0.0, margin) for margin in margins) / (image_area ** 0.5 * 2.0))
    area_ratio = area / image_area

    return area_ratio * 0.58 + aspect_score * 0.32 + margin_score * 0.10


def find_document_corners(image: np.ndarray) -> np.ndarray | None:
    height, width = image.shape[:2]
    image_area = float(height * width)
    best: tuple[float, np.ndarray] | None = None

    scale = min(1.0, 1600.0 / max(width, height))

    for mask in _prepare_analysis_masks(image):
        contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        contours = sorted(contours, key=cv2.contourArea, reverse=True)[:35]

        for contour in contours:
            perimeter = cv2.arcLength(contour, True)
            if perimeter <= 1:
                continue

            for epsilon in (0.015, 0.022, 0.03, 0.045):
                approximation = cv2.approxPolyDP(contour, epsilon * perimeter, True)
                if len(approximation) != 4:
                    continue

                corners = approximation.reshape(4, 2).astype(np.float32)
                corners[:, 0] /= scale
                corners[:, 1] /= scale

                if not _is_valid_document_candidate(corners, image_area):
                    continue

                h, w = image.shape[:2]
                score = _candidate_score(corners, (h, w))
                if best is None or score > best[0]:
                    best = (score, _order_points(corners))

    if best is None:
        return None

    return best[1]


def _apply_perspective(image: np.ndarray, corners: np.ndarray | None) -> tuple[np.ndarray, bool]:
    height, width = image.shape[:2]
    if corners is None:
        return image, False

    corners = corners.copy()
    corners[:, 0] = np.clip(corners[:, 0], 0, width - 1)
    corners[:, 1] = np.clip(corners[:, 1], 0, height - 1)

    source_width = max(float(np.linalg.norm(corners[0] - corners[1])), float(np.linalg.norm(corners[2] - corners[3])))
    source_height = max(float(np.linalg.norm(corners[1] - corners[2])), float(np.linalg.norm(corners[0] - corners[3])))

    if source_width >= source_height:
        target_width = 2000
        target_height = max(600, round(2000 * source_height / source_width))
    else:
        target_height = 2000
        target_width = max(600, round(2000 * source_width / source_height))

    destination = np.array(
        [
            [0, 0],
            [target_width - 1, 0],
            [target_width - 1, target_height - 1],
            [0, target_height - 1],
        ],
        dtype=np.float32,
    )

    transform = cv2.getPerspectiveTransform(corners.astype(np.float32), destination)
    warped = cv2.warpPerspective(image, transform, (target_width, target_height), flags=cv2.INTER_CUBIC)
    if warped.shape[1] * warped.shape[0] == 0:
        return image, False
    return warped, True


def _remove_shadows(image: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (0, 0), 35)
    normalized = cv2.divide(gray, cv2.max(blurred, 1), scale=255)
    normalized = cv2.normalize(normalized, None, 0, 255, cv2.NORM_MINMAX)
    return cv2.cvtColor(normalized, cv2.COLOR_GRAY2BGR)


def apply_filter(image: np.ndarray, filter_name: str) -> np.ndarray:
    if filter_name == "original":
        return image.copy()

    if filter_name == "bw":
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        gray = cv2.fastNlMeansDenoising(gray, h=7, templateWindowSize=7, searchWindowSize=21)
        return cv2.adaptiveThreshold(
            gray,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            31,
            11,
        )

    if filter_name in {"gray", "grayscale"}:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        gray = cv2.fastNlMeansDenoising(gray, h=7, templateWindowSize=7, searchWindowSize=21)
        gray = cv2.normalize(gray, None, 0, 255, cv2.NORM_MINMAX)
        return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

    if filter_name == "enhanced":
        result = _remove_shadows(image)
        lab = cv2.cvtColor(result, cv2.COLOR_BGR2LAB)
        luminance, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
        luminance = clahe.apply(luminance)
        result = cv2.cvtColor(cv2.merge((luminance, a, b)), cv2.COLOR_LAB2BGR)
        result = cv2.fastNlMeansDenoisingColored(result, h=5, hColor=5, templateWindowSize=7, searchWindowSize=21)
        gaussian = cv2.GaussianBlur(result, (0, 0), 2.0)
        return cv2.addWeighted(result, 1.18, gaussian, -0.18, 0)

    if filter_name == "color":
        result = _remove_shadows(image)
        lab = cv2.cvtColor(result, cv2.COLOR_BGR2LAB)
        luminance, a, b = cv2.split(lab)
        clahe = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(8, 8))
        luminance = clahe.apply(luminance)
        result = cv2.cvtColor(cv2.merge((luminance, a, b)), cv2.COLOR_LAB2BGR)
        return cv2.fastNlMeansDenoisingColored(result, h=4, hColor=4, templateWindowSize=7, searchWindowSize=21)

    return cv2.fastNlMeansDenoisingColored(image, h=5, hColor=5, templateWindowSize=7, searchWindowSize=21)


def process_scan(source: Path, target: Path, filter_name: str) -> tuple[bool, bool]:
    image = cv2.imdecode(np.fromfile(str(source), dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Telegram не смог передать корректное изображение")

    height, width = image.shape[:2]
    if width * height > 50_000_000:
        scale = min(1.0, (50_000_000 / (width * height)) ** 0.5)
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

    corners = find_document_corners(image)
    warped, document_found = _apply_perspective(image, corners)
    filtered = apply_filter(warped, filter_name)

    encode_success, encoded = cv2.imencode(".jpg", filtered, [cv2.IMWRITE_JPEG_QUALITY, 94])
    if not encode_success:
        raise ValueError("Не удалось сохранить обработанное изображение")
    encoded.tofile(str(target))
    return document_found, target.exists()


def create_scan_pdf(image_paths: list[Path], target: Path) -> Path:
    if not image_paths:
        raise ValueError("Нет страниц для создания PDF")

    document = fitz.open()
    page_width = 595
    page_height = 842

    for image_path in image_paths:
        page = document.new_page(width=page_width, height=page_height)
        page.insert_image(
            fitz.Rect(18, 18, page_width - 18, page_height - 18),
            filename=str(image_path),
            keep_proportion=True,
        )

    document.set_metadata({
        "title": "FileBox_Scan",
        "subject": "Отсканированный документ",
        "creator": "FileBox",
        "producer": "PyMuPDF",
    })
    document.save(str(target), garbage=4, deflate=True)
    document.close()
    return target
