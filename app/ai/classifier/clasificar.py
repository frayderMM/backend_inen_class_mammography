"""
Inferencia de clasificacion de masas mamograficas.
Entrada : imagen DICOM de mamografia
Salida  : probabilidad MALIGNANT + etiqueta BENIGN/MALIGNANT

Uso:
    python clasificar.py --imagen ruta/imagen.dcm --vista MLO --lateral L
    python clasificar.py --imagen ruta/imagen.dcm            # infiere vista/lateral del nombre
"""

import argparse
import re
from pathlib import Path

import numpy as np
import cv2
import pydicom
import torch
import torch.nn as nn
import timm


# ── Preprocesamiento ────────────────────────────────────────────────────────

def load_dicom_array(path):
    dcm = pydicom.dcmread(str(path))
    img = dcm.pixel_array.astype(np.float32)
    if 'MONOCHROME1' in str(getattr(dcm, 'PhotometricInterpretation', '')):
        img = img.max() - img
    return img


def remove_markers(img_u8):
    _, binary = cv2.threshold(img_u8, 10, 255, cv2.THRESH_BINARY)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(binary)
    if n <= 1:
        return img_u8
    largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return img_u8 * (labels == largest).astype(np.uint8)


def apply_clahe(img_u8):
    return cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(img_u8)


def resize_with_padding(img, size=512):
    h, w  = img.shape[:2]
    scale = size / max(h, w)
    nh, nw = int(h * scale), int(w * scale)
    img   = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    canvas = np.zeros((size, size), dtype=np.uint8)
    y0 = (size - nh) // 2
    x0 = (size - nw) // 2
    canvas[y0:y0+nh, x0:x0+nw] = img
    return canvas


def preprocess(path, lateral='R', size=512):
    img = load_dicom_array(path)
    img = ((img - img.min()) / (img.max() - img.min() + 1e-8) * 255).astype(np.uint8)
    img = remove_markers(img)
    img = apply_clahe(img)
    img = resize_with_padding(img, size)
    if lateral.upper() == 'L':
        img = cv2.flip(img, 1)
    return np.stack([img, img, img], axis=-1)   # (H, W, 3)


# ── Modelo ───────────────────────────────────────────────────────────────────

class ChannelAttention(nn.Module):
    def __init__(self, channels, ratio=16):
        super().__init__()
        mid = max(channels // ratio, 8)
        self.avg = nn.AdaptiveAvgPool2d(1)
        self.mx  = nn.AdaptiveMaxPool2d(1)
        self.fc  = nn.Sequential(
            nn.Linear(channels, mid, bias=False),
            nn.ReLU(),
            nn.Linear(mid, channels, bias=False),
        )
        self.sig = nn.Sigmoid()

    def forward(self, x):
        b, c = x.shape[:2]
        w = self.sig(self.fc(self.avg(x).view(b, c)) + self.fc(self.mx(x).view(b, c)))
        return w.view(b, c, 1, 1) * x


class SpatialAttention(nn.Module):
    def __init__(self, kernel_size=7):
        super().__init__()
        self.conv = nn.Conv2d(2, 1, kernel_size, padding=kernel_size // 2, bias=False)
        self.sig  = nn.Sigmoid()

    def forward(self, x):
        avg = x.mean(dim=1, keepdim=True)
        mx  = x.max(dim=1, keepdim=True)[0]
        return self.sig(self.conv(torch.cat([avg, mx], dim=1))) * x


class CBAM(nn.Module):
    def __init__(self, channels):
        super().__init__()
        self.ca = ChannelAttention(channels)
        self.sa = SpatialAttention()

    def forward(self, x):
        return self.sa(self.ca(x))


class EfficientNetB3CBAM(nn.Module):
    def __init__(self, dropout=0.4):
        super().__init__()
        self.backbone = timm.create_model(
            'efficientnet_b3', pretrained=False,
            num_classes=0, global_pool=''
        )
        ch        = self.backbone.num_features
        self.cbam = CBAM(ch)
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.drop = nn.Dropout(dropout)
        self.head = nn.Linear(ch, 1)

    def forward(self, x):
        f = self.backbone(x)
        f = self.cbam(f)
        f = self.pool(f).flatten(1)
        f = self.drop(f)
        return self.head(f)


# ── Inferencia ────────────────────────────────────────────────────────────────

MEAN = np.array([0.131, 0.131, 0.131], dtype=np.float32)
STD  = np.array([0.231, 0.231, 0.231], dtype=np.float32)

MODELS_DIR = Path(__file__).parent


def cargar_modelo(vista='MLO', device='cpu'):
    weights = MODELS_DIR / f'cls_effb3_cbam_{vista}.pth'
    if not weights.exists():
        raise FileNotFoundError(f'Modelo no encontrado: {weights}')
    model = EfficientNetB3CBAM()
    model.load_state_dict(torch.load(str(weights), map_location=device))
    model.to(device).eval()
    return model


def clasificar(imagen_path, vista='MLO', lateral='R', umbral=0.5, device=None):
    """
    Clasifica una mamografia DICOM.

    Parametros
    ----------
    imagen_path : str | Path
        Ruta al archivo DICOM.
    vista       : 'MLO' | 'CC'
        Vista radiologica.
    lateral     : 'L' | 'R'
        Mama izquierda o derecha.
    umbral      : float
        Umbral de decision (default 0.5).
    device      : str | None
        'cuda', 'cpu' o None (auto).

    Retorna
    -------
    dict con:
        prob      : float  — probabilidad de MALIGNANT [0, 1]
        etiqueta  : str    — 'MALIGNANT' o 'BENIGN'
        confianza : float  — certeza de la prediccion [0.5, 1]
    """
    if device is None:
        device = 'cuda' if torch.cuda.is_available() else 'cpu'

    model = cargar_modelo(vista, device)

    # Preprocesar
    img = preprocess(imagen_path, lateral=lateral)          # (512, 512, 3) uint8
    img = img.astype(np.float32) / 255.0
    img = (img - MEAN) / STD                                # normalizar
    img = torch.from_numpy(img).permute(2, 0, 1).unsqueeze(0).float().to(device)

    # Inferir
    with torch.no_grad():
        logit = model(img).squeeze()
        prob  = torch.sigmoid(logit).item()

    etiqueta  = 'MALIGNANT' if prob >= umbral else 'BENIGN'
    confianza = prob if prob >= umbral else 1 - prob

    return {
        'prob'      : round(prob, 4),
        'etiqueta'  : etiqueta,
        'confianza' : round(confianza, 4),
    }


# ── CLI ───────────────────────────────────────────────────────────────────────

def _inferir_desde_nombre(nombre):
    """Intenta extraer vista y lateral del nombre de archivo. Ej: P_00001_L_MLO"""
    vista   = 'MLO'
    lateral = 'R'
    m = re.search(r'_(L|R)_(MLO|CC)', nombre.upper())
    if m:
        lateral = m.group(1)
        vista   = m.group(2)
    return vista, lateral


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Clasificador de masas mamograficas')
    parser.add_argument('--imagen',  required=True, help='Ruta al DICOM')
    parser.add_argument('--vista',   default=None,  choices=['MLO', 'CC'],
                        help='Vista (MLO/CC). Si no se indica, se infiere del nombre.')
    parser.add_argument('--lateral', default=None,  choices=['L', 'R'],
                        help='Lateral (L/R). Si no se indica, se infiere del nombre.')
    parser.add_argument('--umbral',  default=0.5,   type=float,
                        help='Umbral de decision (default 0.5)')
    parser.add_argument('--device',  default=None,
                        help='cuda | cpu (default: auto)')
    args = parser.parse_args()

    imagen_path = Path(args.imagen)
    if not imagen_path.exists():
        print(f'ERROR: archivo no encontrado: {imagen_path}')
        raise SystemExit(1)

    # Inferir vista/lateral del nombre si no se pasaron
    vista_inf, lateral_inf = _inferir_desde_nombre(imagen_path.stem)
    vista   = args.vista   or vista_inf
    lateral = args.lateral or lateral_inf

    print(f'\nImagen  : {imagen_path.name}')
    print(f'Vista   : {vista}   |   Lateral: {lateral}')
    print(f'Umbral  : {args.umbral}')

    resultado = clasificar(
        imagen_path,
        vista=vista,
        lateral=lateral,
        umbral=args.umbral,
        device=args.device,
    )

    print()
    print(f'Probabilidad MALIGNANT : {resultado["prob"]:.4f}')
    print(f'Etiqueta               : {resultado["etiqueta"]}')
    print(f'Confianza              : {resultado["confianza"]:.1%}')
