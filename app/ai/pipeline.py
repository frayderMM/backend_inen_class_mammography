"""
Pipeline de inferencia para deteccion y clasificacion de masas mamograficas.

Entrada : rutas DICOM de una paciente (MLO y CC)
Salida  : probabilidad de malignidad, diagnostico, bboxes y mascaras

Uso desde otro modulo:
    from pipeline import Pipeline
    pipe = Pipeline()
    result = pipe.run(mlo_path="...", cc_path="...", lateral="L")

Uso desde terminal:
    python pipeline.py --mlo ruta_mlo.dcm --cc ruta_cc.dcm --lateral L
"""

import os
import argparse
import tempfile
from pathlib import Path

import numpy as np
import cv2
import pydicom
import torch
import torch.nn as nn
import yaml
import timm
import segmentation_models_pytorch as smp
from ultralytics import YOLO

# ── Rutas de modelos (relativas a este archivo) ───────────────────────────────
_HERE = Path(__file__).parent / 'models'

_PATHS = {
    'cls_mlo'     : _HERE / 'cls_effb3_cbam_MLO.pth',
    'cls_mlo_cfg' : _HERE / 'cls_effb3_cbam_MLO_config.yaml',
    'cls_cc'      : _HERE / 'cls_effb3_cbam_CC.pth',
    'cls_cc_cfg'  : _HERE / 'cls_effb3_cbam_CC_config.yaml',
    'det_mlo'     : _HERE / 'det_yolov8n_MLO' / 'weights' / 'best.pt',
    'det_cc'      : _HERE / 'det_yolov8n_CC'  / 'weights' / 'best.pt',
    'seg_mlo'     : _HERE / 'seg_unet_effb3_MLO.pth',
    'seg_mlo_cfg' : _HERE / 'seg_unet_effb3_MLO_config.yaml',
    'seg_cc'      : _HERE / 'seg_unet_effb3_CC.pth',
    'seg_cc_cfg'  : _HERE / 'seg_unet_effb3_CC_config.yaml',
}

IMG_SIZE = 512
MEAN     = np.array([0.131, 0.131, 0.131])
STD      = np.array([0.231, 0.231, 0.231])


# ── Arquitectura clasificador ─────────────────────────────────────────────────

class _ChannelAttention(nn.Module):
    def __init__(self, channels, r=16):
        super().__init__()
        self.avg = nn.AdaptiveAvgPool2d(1)
        self.max = nn.AdaptiveMaxPool2d(1)
        self.fc  = nn.Sequential(
            nn.Linear(channels, channels // r, bias=False), nn.ReLU(),
            nn.Linear(channels // r, channels, bias=False))
        self.sig = nn.Sigmoid()
    def forward(self, x):
        b, c, _, _ = x.size()
        avg_out = self.fc(self.avg(x).view(b, c))
        max_out = self.fc(self.max(x).view(b, c))
        out = self.sig(avg_out + max_out).view(b, c, 1, 1)
        return x * out


class _SpatialAttention(nn.Module):
    def __init__(self):
        super().__init__()
        self.conv = nn.Conv2d(2, 1, 7, padding=3, bias=False)
        self.sig  = nn.Sigmoid()
    def forward(self, x):
        avg = x.mean(dim=1, keepdim=True)
        mx, _ = x.max(dim=1, keepdim=True)
        return x * self.sig(self.conv(torch.cat([avg, mx], dim=1)))


class _CBAMBlock(nn.Module):
    def __init__(self, channels, r=16):
        super().__init__()
        self.ca = _ChannelAttention(channels, r)
        self.sa = _SpatialAttention()
    def forward(self, x):
        return self.sa(self.ca(x))


class _EfficientNetCBAM(nn.Module):
    def __init__(self):
        super().__init__()
        self.backbone = timm.create_model('efficientnet_b3', pretrained=False, num_classes=0)
        feat = self.backbone.num_features
        self.cbam = _CBAMBlock(feat)
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.head = nn.Linear(feat, 1)
    def forward(self, x):
        x = self.backbone.forward_features(x)
        x = self.cbam(x)
        x = self.pool(x).flatten(1)
        return self.head(x)


# ── Preprocesamiento ──────────────────────────────────────────────────────────

def _load_dicom(path):
    dcm = pydicom.dcmread(str(path))
    img = dcm.pixel_array.astype(np.float32)
    if 'MONOCHROME1' in str(getattr(dcm, 'PhotometricInterpretation', '')):
        img = img.max() - img
    return img


def _remove_markers(img_u8):
    _, binary = cv2.threshold(img_u8, 10, 255, cv2.THRESH_BINARY)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(binary)
    if n <= 1:
        return img_u8
    largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return img_u8 * (labels == largest).astype(np.uint8)


def _preprocess(path, lateral):
    img = _load_dicom(path)
    img = ((img - img.min()) / (img.max() - img.min() + 1e-8) * 255).astype(np.uint8)
    img = _remove_markers(img)
    img = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(img)
    h, w = img.shape[:2]
    scale = IMG_SIZE / max(h, w)
    nh, nw = int(h * scale), int(w * scale)
    x0, y0 = (IMG_SIZE - nw) // 2, (IMG_SIZE - nh) // 2
    img = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    canvas = np.zeros((IMG_SIZE, IMG_SIZE), dtype=np.uint8)
    canvas[y0:y0+nh, x0:x0+nw] = img
    if str(lateral).upper() == 'LEFT' or str(lateral).upper() == 'L':
        canvas = cv2.flip(canvas, 1)
    return np.stack([canvas, canvas, canvas], axis=-1)


def _to_tensor(img_hwc, device):
    t = img_hwc.astype(np.float32) / 255.0
    t = (t - MEAN) / STD
    return torch.from_numpy(t).permute(2, 0, 1).unsqueeze(0).float().to(device)


# ── Clase principal ───────────────────────────────────────────────────────────

class Pipeline:
    def __init__(self, device=None):
        self.device = device or ('cuda' if torch.cuda.is_available() else 'cpu')
        self._models    = {}
        self._auc_w     = {'MLO': 0.5, 'CC': 0.5}
        self._load_all()

    def _load_all(self):
        for view in ('MLO', 'CC'):
            v = view.lower()

            # Clasificador
            m = _EfficientNetCBAM().to(self.device)
            m.load_state_dict(torch.load(str(_PATHS[f'cls_{v}']), map_location=self.device))
            m.eval()
            self._models[f'cls_{v}'] = m

            # Segmentador
            s = smp.Unet(
                encoder_name='efficientnet-b3',
                encoder_weights=None,
                in_channels=3, classes=1, activation=None,
            ).to(self.device)
            s.load_state_dict(torch.load(str(_PATHS[f'seg_{v}']), map_location=self.device))
            s.eval()
            self._models[f'seg_{v}'] = s

            # Detector
            self._models[f'det_{v}'] = YOLO(str(_PATHS[f'det_{v}']))

            # Peso AUC
            cfg_path = _PATHS[f'cls_{v}_cfg']
            if cfg_path.exists():
                with open(cfg_path) as f:
                    cfg = yaml.safe_load(f)
                auc = cfg.get('cv_auc_mean') or cfg.get('best_val_auc') or cfg.get('test_auc', 0.5)
                self._auc_w[view] = float(auc) if auc else 0.5

        total = sum(self._auc_w.values())
        self._auc_w = {k: v / total for k, v in self._auc_w.items()}
        print(f'Modelos cargados en {self.device}')
        print(f'Pesos AUC: MLO={self._auc_w["MLO"]:.3f}  CC={self._auc_w["CC"]:.3f}')

    def _compute_grad_cam(self, model: '_EfficientNetCBAM', tensor: torch.Tensor) -> np.ndarray:
        """Grad-CAM heatmap desde el último bloque de atención del clasificador."""
        activations: dict = {}
        gradients:   dict = {}

        def _fwd(m, inp, out):
            activations['feat'] = out

        def _bwd(m, gin, gout):
            gradients['feat'] = gout[0]

        h1 = model.cbam.register_forward_hook(_fwd)
        h2 = model.cbam.register_full_backward_hook(_bwd)
        try:
            model.zero_grad()
            logit = model(tensor).squeeze()
            logit.backward()
            feat    = activations['feat'].squeeze(0).detach()   # (C, H, W)
            grad    = gradients['feat'].squeeze(0).detach()     # (C, H, W)
            weights = grad.mean(dim=(1, 2))                     # (C,)
            cam     = torch.relu((weights[:, None, None] * feat).sum(0)).cpu().numpy()
            if cam.max() > 0:
                cam /= cam.max()
            return (cv2.resize(cam, (IMG_SIZE, IMG_SIZE)) * 255).astype(np.uint8)
        except Exception as exc:
            print(f'[GradCAM] Error: {exc}')
            return np.zeros((IMG_SIZE, IMG_SIZE), dtype=np.uint8)
        finally:
            h1.remove()
            h2.remove()
            model.zero_grad()

    def run(self, mlo_path=None, cc_path=None, lateral='R',
            cls_thr=0.5, seg_thr=0.5, det_conf=0.25):
        """
        Corre el pipeline completo para una paciente.

        Args:
            mlo_path : str | Path  — DICOM vista MLO (None si no disponible)
            cc_path  : str | Path  — DICOM vista CC  (None si no disponible)
            lateral  : 'L' o 'R'
            cls_thr  : umbral clasificacion (default 0.5)
            seg_thr  : umbral segmentacion  (default 0.5)
            det_conf : confianza minima YOLO (default 0.25)

        Returns dict:
            fused_prob   float        probabilidad de malignidad (0-1)
            fused_label  str          'MALIGNANT' o 'BENIGN'
            mlo:
                prob     float        probabilidad clasificacion MLO
                label    str          'MALIGNANT' o 'BENIGN'
                boxes    list[dict]   [{'xyxy':[x1,y1,x2,y2], 'conf':float}, ...]
                mask     np.ndarray   mascara binaria 512x512 (uint8)
                image    np.ndarray   imagen preprocesada 512x512x3 (uint8)
            cc:
                (misma estructura que mlo)
        """
        result = {
            'fused_prob' : 0.0,
            'fused_label': 'BENIGN',
            'mlo': None,
            'cc' : None,
        }

        probs, weights = [], []

        for view, path in [('MLO', mlo_path), ('CC', cc_path)]:
            if path is None:
                continue
            v   = view.lower()
            img = _preprocess(path, lateral)
            ten = _to_tensor(img, self.device)

            # Clasificacion
            with torch.no_grad():
                logit = self._models[f'cls_{v}'](ten)
            prob  = torch.sigmoid(logit).item()
            label = 'MALIGNANT' if prob >= cls_thr else 'BENIGN'

            # Grad-CAM (segunda pasada CON gradientes)
            gradcam = self._compute_grad_cam(self._models[f'cls_{v}'], ten)

            # Segmentacion
            with torch.no_grad():
                seg_logit = self._models[f'seg_{v}'](ten)
            mask = (torch.sigmoid(seg_logit) >= seg_thr).float().squeeze().cpu().numpy().astype(np.uint8)

            # Deteccion
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                tmp_path = tmp.name
            cv2.imwrite(tmp_path, img)
            det_res = self._models[f'det_{v}'].predict(tmp_path, conf=det_conf, verbose=False)[0]
            os.unlink(tmp_path)
            boxes = []
            if det_res.boxes is not None:
                for box in det_res.boxes:
                    boxes.append({
                        'xyxy': box.xyxy[0].cpu().numpy().tolist(),
                        'conf': float(box.conf[0]),
                        'cls':  self._models[f'det_{v}'].names[int(box.cls[0])]
                    })
            if len(boxes) > 1:
                boxes = [max(boxes, key=lambda b: b['conf'])]

            result[v] = {
                'prob'   : prob,
                'label'  : label,
                'boxes'  : boxes,
                'mask'   : mask,
                'image'  : img,
                'gradcam': gradcam,
            }
            probs.append(prob)
            weights.append(self._auc_w[view])

        # Fusion tardía ponderada por AUC
        if probs:
            w = np.array(weights); w = w / w.sum()
            fused = float(np.dot(w, probs))
        else:
            fused = 0.0

        result['fused_prob']  = fused
        result['fused_label'] = 'MALIGNANT' if fused >= cls_thr else 'BENIGN'
        return result


# ── CLI ───────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--mlo',     required=True, help='Ruta DICOM MLO')
    parser.add_argument('--cc',      required=True, help='Ruta DICOM CC')
    parser.add_argument('--lateral', default='R',   help='L o R (default R)')
    args = parser.parse_args()

    pipe   = Pipeline()
    result = pipe.run(mlo_path=args.mlo, cc_path=args.cc, lateral=args.lateral)

    print()
    print('=' * 50)
    print(f"Diagnostico : {result['fused_label']}")
    print(f"Probabilidad: {result['fused_prob']:.4f}")
    print('=' * 50)
    for view in ('mlo', 'cc'):
        r = result[view]
        if r is None:
            continue
        print(f"\n{view.upper()}:")
        print(f"  Clasificacion : {r['label']} ({r['prob']:.4f})")
        print(f"  Detecciones   : {len(r['boxes'])} masas")
        for i, b in enumerate(r['boxes']):
            print(f"    [{i+1}] xyxy={[round(v) for v in b['xyxy']]}  conf={b['conf']:.3f}")
        pixels = int(r['mask'].sum())
        print(f"  Segmentacion  : {pixels} px positivos en mascara 512x512")