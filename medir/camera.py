"""Abrir la cámara y fijar exposición, foco y balance de blancos.

- Windows (DirectShow) y Linux (V4L2): OpenCV sí puede fijarlos.
- macOS (AVFoundation): OpenCV no puede. Fíjalos antes con CameraController o uvc-util;
  `open_camera` avisa y sigue.
Sin exposición fija, la cámara compensa sola y los cuadros blancos y UV salen con el mismo brillo.
"""
from __future__ import annotations

import platform
import sys

import cv2

from .config import CAM_FPS, CAM_HEIGHT, CAM_WIDTH


def open_camera(index: int = 0, exposure: float | None = None, focus: float | None = 30,
                width: int = CAM_WIDTH, height: int = CAM_HEIGHT, fps: int = CAM_FPS) -> cv2.VideoCapture:
    system = platform.system()
    backend = {"Windows": cv2.CAP_DSHOW, "Linux": cv2.CAP_V4L2, "Darwin": cv2.CAP_AVFOUNDATION}.get(system, cv2.CAP_ANY)
    cap = cv2.VideoCapture(index, backend)
    if not cap.isOpened():
        sys.exit(f"No pude abrir la cámara {index}. Prueba con otro índice (--cam 1).")
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    cap.set(cv2.CAP_PROP_FPS, fps)

    if system == "Darwin":
        print("Aviso: en macOS fija exposición, foco y balance con CameraController antes de grabar.")
        return cap

    ok = True
    ok &= cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
    if focus is not None:
        ok &= cap.set(cv2.CAP_PROP_FOCUS, focus)
    ok &= cap.set(cv2.CAP_PROP_AUTO_WB, 0)
    # V4L2: 1 = manual; DirectShow: 0.25 = manual
    cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1 if system == "Linux" else 0.25)
    if exposure is not None:
        ok &= cap.set(cv2.CAP_PROP_EXPOSURE, exposure)
    if not ok:
        print("Aviso: la cámara no aceptó todos los ajustes manuales; revisa que el brillo no cambie solo.")
    return cap
