#!/usr/bin/env python3
"""
Download YOLOv11-pose model for BJJ pose detection.

This script downloads the YOLOv11n-pose (nano) model from Ultralytics.

Models available:
- yolov11n-pose.pt: Nano (fastest, least accurate) - DEFAULT
- yolov11s-pose.pt: Small (balanced)
- yolov11m-pose.pt: Medium (slower, more accurate)
- yolov11l-pose.pt: Large (slowest, most accurate)

Usage:
    python scripts/download_yolo_model.py

The model will be downloaded to: models/yolov11n-pose.pt
"""

import os
from ultralytics import YOLO
import shutil

def main():
    # 1. Asegurar que el directorio existe
    os.makedirs("models", exist_ok=True)

    # Nota: Ultralytics cambió el nombre interno a 'yolo11' (sin la v) 
    # pero 'yolo11n-pose.pt' es el estándar actual.
    model_name = "yolo11n-pose.pt" 
    target_path = os.path.join("models", model_name)

    print(f"Iniciando descarga de: {model_name}")

    # Intentamos cargar/descargar directamente en la ruta de destino
    # Al pasarle una ruta con carpetas, Ultralytics lo baja ahí.
    try:
        model = YOLO(target_path) 
        print(f"Modelo verificado en: {target_path}")
    except Exception as e:
        print(f"Error inicial (esperado por versión): {e}")
        print("Intentando descarga forzada...")
        # Forzamos la descarga al directorio actual y luego lo movemos
        model = YOLO(model_name)
        if os.path.exists(model_name):
            shutil.move(model_name, target_path)
            print(f"Modelo movido a: {target_path}")

    print(f"\n✅ Info del Modelo:")
    print(f"  - Ruta final: {os.path.abspath(target_path)}")
    print(f"  - Tamaño: {os.path.getsize(target_path) / (1024*1024):.2f} MB")

if __name__ == "__main__":
    main()
