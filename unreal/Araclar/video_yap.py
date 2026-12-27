"""Numaralı kareleri H.264 videoya çevirir. Blender'ın içindeki FFmpeg kullanılır, ayrı kurulum gerekmez.

blender -b --factory-startup --python video_yap.py -- <kare klasörü> <çıktı.mp4> <kare/s> [Mbit/s]
"""
import os
import sys

import bpy

folder, output, fps = sys.argv[sys.argv.index("--") + 1:][:3]
rate = float(sys.argv[-1]) if len(sys.argv) - sys.argv.index("--") > 4 else 16
names = sorted(n for n in os.listdir(folder) if n.endswith(".jpg"))
if not names:
    raise SystemExit("Error: kare yok: " + folder)

scene = bpy.context.scene
size = bpy.data.images.load(os.path.join(folder, names[0])).size
render = scene.render
render.resolution_x, render.resolution_y, render.resolution_percentage = size[0], size[1], 100
render.fps, render.fps_base = int(fps), 1
scene.frame_start, scene.frame_end = 1, len(names)
scene.view_settings.view_transform = "Standard"  # kareler zaten ekrandaki renklerinde

editor = scene.sequence_editor_create()
strip = editor.strips.new_image("kareler", os.path.join(folder, names[0]), 1, 1)
for name in names[1:]:
    strip.elements.append(name)

if hasattr(render.image_settings, "media_type"):
    render.image_settings.media_type = "VIDEO"
render.image_settings.file_format = "FFMPEG"
video = render.ffmpeg
video.format, video.codec, video.ffmpeg_preset, video.gopsize = "MPEG4", "H264", "GOOD", int(fps)
video.constant_rate_factor = "NONE"
video.video_bitrate, video.maxrate, video.buffersize = int(rate * 1000), int(rate * 1500), int(rate * 2000)
video.audio_codec = "NONE"
render.use_file_extension = False
render.filepath = output
bpy.ops.render.render(animation=True)
print("VIDEO", output, len(names), "kare")
