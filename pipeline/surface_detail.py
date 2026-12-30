"""Bake tileable tangent XY normals and perceptual roughness in RGB (linear data)."""
from pathlib import Path
from PIL import Image
import numpy as np
from scipy.ndimage import gaussian_filter

root = Path(__file__).resolve().parents[1]
source = root / 'data/raw/lookdev/rock_face_03'
def channel(name):
    im = Image.open(source / name).convert('L').resize((512, 512), Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255

h = channel('diffuse.jpg')
h -= gaussian_filter(h, 6, mode='wrap')
dy, dx = [(np.roll(h, 1, axis=k)-np.roll(h, -1, axis=k))*2.3 for k in (0, 1)]
z = (1+dx**2+dy**2)**-.5
rough = channel('rough.jpg')
rgb = np.stack([.5+.5*dx*z, .5-.5*dy*z, .5+(rough-rough.mean())*1.8], axis=-1)
Image.fromarray(np.rint(rgb.clip(0,1)*255).astype('uint8')).save(root/'src/engine/surface-detail.png')
