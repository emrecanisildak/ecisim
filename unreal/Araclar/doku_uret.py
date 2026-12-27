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


# --- Kokpitteki harita: M_Zemin'in (malzemeler.py, terrain) kıyısı, tarlaları ve ormanı, kuşbakışı. Gürültü oradakiyle aynı hesaptır.
def hashed(px, py):
    f = np.float32
    a, b = px * f(0.1031), py * f(0.1030)
    a, b = a - np.floor(a), b - np.floor(b)
    d = a * (b + f(33.33)) + b * (a + f(33.33))
    a, b = a + d, b + d
    r = (a + b) * a * f(57.31)
    return r - np.floor(r)


def value(px, py):
    ix, iy = np.floor(px), np.floor(py)
    fx, fy = px - ix, py - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    low = hashed(ix, iy) * (1 - fx) + hashed(ix + 1, iy) * fx
    high = hashed(ix, iy + 1) * (1 - fx) + hashed(ix + 1, iy + 1) * fx
    return low * (1 - fy) + high * fy


def fbm(px, py, octaves):
    total, k = 0, np.float32(0.5)
    for _ in range(octaves):
        total = total + k * value(px, py)
        px, py = (np.float32(0.8) * px - np.float32(0.6) * py) * np.float32(2.03) + np.float32(17.1), (np.float32(0.6) * px + np.float32(0.8) * py) * np.float32(2.03) + np.float32(17.1)
        k *= np.float32(0.5)
    return total


SIZE, HALF = 2048, 25000  # kenar piksel; ortadan kenara metre (TestCourse.cpp aynı değeri kullanır)
north, east = (((np.mgrid[0:SIZE, 0:SIZE] + 0.5) / SIZE * 2 - 1) * HALF).astype(np.float32)
bays = (fbm(north / 3100 + np.float32(3.7), east / 3100 + np.float32(3.7), 5) - 0.5) * 5200
coast = np.minimum(5600 + bays - north, 8200 + bays * 1.3 - np.abs(east - 400))
rx = 0.94 * north + 0.34 * east + (value(north / 900, east / 900) - 0.5) * 160
ry = -0.34 * north + 0.94 * east + (value(north / 900 + 40, east / 900 + 40) - 0.5) * 160
row = np.floor(ry / 260)
wide, slide = 240 + 380 * hashed(row, np.full_like(row, 7)), hashed(row, np.full_like(row, 3)) * 900
column = np.floor((rx + slide) / wide)
pick, tone = hashed(column + 0.5, row + 0.5), hashed(column + np.float32(9.3), row + np.float32(9.3))
crops = np.array([(0.060, 0.080, 0.026), (0.040, 0.066, 0.020), (0.150, 0.118, 0.058), (0.105, 0.074, 0.044), (0.024, 0.040, 0.014)])
land = crops[np.searchsorted([0.30, 0.52, 0.70, 0.84], pick, side="right")] * (0.8 + 0.4 * tone)[..., None]
land[fbm(north / 1300 + 21, east / 1300 + 21, 4) > 0.58] = (0.014, 0.026, 0.009)
field = np.hypot(np.maximum(np.abs(north - 1250) - 1900, 0), np.maximum(np.abs(east - 230) - 420, 0))
land[field < 140] = (0.088, 0.116, 0.042)
land[coast < 45] = (0.32, 0.27, 0.19)
deep = np.sqrt(np.clip(-coast / 420, 0, 1))[..., None]
picture = np.where((coast < 0)[..., None], np.array((0.030, 0.105, 0.115)) * (1 - deep) + np.array((0.0035, 0.018, 0.034)) * deep, land)
picture[(north > -200) & (north < 2800) & (np.abs(east - 400) < 30)] = (0.5, 0.5, 0.52)  # pist; haritada seçilsin diye geniş
picture = np.clip(picture * 1.6, 0, 1)
save("T_Harita", np.where(picture < 0.0031308, picture * 12.92, 1.055 * np.maximum(picture, 1e-6) ** (1 / 2.4) - 0.055))
print("DOKU 5")
