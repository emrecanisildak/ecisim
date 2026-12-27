# Bütün malzemelerin paylaştığı, kenarları birleşen yüzey dokularını üretir:
#   T_Tane   deri ve plastik pütürü (normal)      T_Kumas  dokuma (normal)      T_Leke  kir ve aşınma lekesi (gri)
#   T_Duman  efekt taneciklerinin 4x4 karelik bulutu (gri, yumuşak kenarlı)
#   blender -b --factory-startup --python doku_uret.py -- <cikti klasörü>
import os
import sys

import bpy
import numpy as np

folder = sys.argv[sys.argv.index("--") + 1]
os.makedirs(folder, exist_ok=True)
rng = np.random.default_rng(7)


def noise(size, low, high, power=0.0):
    """Frekansı low ile high arasında olan gürültü; Fourier ile kurulduğu için kenarları birleşir. Ortalaması 0, sapması 1."""
    f = np.fft.fftfreq(size) * size
    r = np.hypot(*np.meshgrid(f, f))
    band = ((r >= low) & (r <= high)) * np.where(r > 0, np.maximum(r, 1), 1) ** -power
    field = np.fft.ifft2(np.fft.fft2(rng.standard_normal((size, size))) * band).real
    return (field - field.mean()) / field.std()


def save(name, rgb):
    height, width = rgb.shape[:2]
    rgba = np.ones((height, width, 4), np.float32)
    rgba[..., :3] = rgb if rgb.ndim == 3 else rgb[..., None]
    image = bpy.data.images.new(name, width, height, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    image.pixels.foreach_set(np.clip(rgba, 0, 1).ravel())
    image.filepath_raw = os.path.join(folder, name + ".png")
    image.file_format = "PNG"
    image.save()


def normal_map(height, slope):
    """DirectX yönünde (yeşil aşağı) normal haritası."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * slope
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * slope
    n = np.stack([-dx, dy, np.ones_like(dx)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5


SIZE = 512
grain = noise(SIZE, 20, 90)
save("T_Tane", normal_map(np.tanh(grain * 1.2), 0.9))

y, x = np.mgrid[0:SIZE, 0:SIZE] / SIZE
threads = 32
u, v = x * threads, y * threads
over = (np.floor(u) + np.floor(v)) % 2  # hangi iplik üstte
across = np.abs(np.sin(np.pi * u)) ** 0.7 * (0.55 + 0.45 * np.sin(np.pi * v) ** 2)
along = np.abs(np.sin(np.pi * v)) ** 0.7 * (0.55 + 0.45 * np.sin(np.pi * u) ** 2)
save("T_Kumas", normal_map(np.where(over > 0, across, along) * 2.2 + noise(SIZE, 40, 200) * 0.18, 0.8))

stain = noise(1024, 2, 300, 1.15)
save("T_Leke", 1 / (1 + np.exp(-1.5 * stain)))

cell, cells = 256, 4
sheet = np.zeros((cell * cells, cell * cells))
yy, xx = (np.mgrid[0:cell, 0:cell] + 0.5) / cell * 2 - 1
radius = np.hypot(xx, yy)
for row in range(cells):
    for column in range(cells):
        puff = 0.72 + 0.13 * noise(cell, 1, 60, 1.9)
        edge = np.clip(1.0 - radius + 0.13 * noise(cell, 1, 12, 1.2), 0, 1)
        fade = np.clip((1 - radius) * 4, 0, 1)
        sheet[row * cell:(row + 1) * cell, column * cell:(column + 1) * cell] = edge ** 1.4 * np.clip(puff, 0, 1) * 1.5 * fade * fade * (3 - 2 * fade)
save("T_Duman", sheet)
print("DOKU 4")
