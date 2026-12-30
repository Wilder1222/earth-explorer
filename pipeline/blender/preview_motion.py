"""Render a fixed-camera loop from an opened master, then encode its actual Cycles frames."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

import bpy


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    scene=bpy.context.scene
    is_earth="CAM_Atlantic shelf detail" in bpy.data.objects
    scene.camera=bpy.data.objects["CAM_Atlantic shelf detail" if is_earth else "CAM_Alps water detail"]
    # The camera stays still so that movement belongs to the weather and water.
    width=576 if is_earth else 672
    scene.render.resolution_y=2*round(width*scene.render.resolution_y/scene.render.resolution_x/2)
    scene.render.resolution_x=width
    scene.render.resolution_percentage=100
    scene.cycles.samples=8
    scene.cycles.adaptive_threshold=.12
    scene.cycles.use_animated_seed=False
    scene.render.use_persistent_data=True
    scene.render.image_settings.file_format="PNG"
    output=args.output.resolve()
    output.parent.mkdir(exist_ok=True,parents=True)
    with open(bpy.data.filepath,"rb") as source:
        digest=hashlib.file_digest(source,"sha256")
    digest.update(Path(__file__).read_bytes())
    directory=Path(__file__).resolve().parents[2]/"reports/motion/frames"/(output.stem+"-"+digest.hexdigest()[:10])
    directory.mkdir(parents=True,exist_ok=True)
    frames=range(scene.frame_start,scene.frame_end+1,2)
    for i,frame in enumerate(frames):
        target=directory/f"frame-{i:03d}.png"
        if target.is_file():
            continue
        scene.frame_set(frame)
        staged=directory/"rendering.png"
        scene.render.filepath=str(staged)
        bpy.ops.render.render(write_still=True)
        staged.replace(target)
        print(f"Rendered motion frame {i+1}/{len(frames)}",flush=True)
    temporary_movie=output.with_suffix(".partial.mp4")
    subprocess.run(["ffmpeg","-y","-loglevel","error","-framerate",str(scene.render.fps//2),
                    "-i",str(directory/"frame-%03d.png"),"-frames:v",str(len(frames)),
                    "-c:v","libx264","-crf","17","-preset","medium","-pix_fmt","yuv420p",
                    "-movflags","+faststart",str(temporary_movie)],check=True)
    temporary_movie.replace(output)


main()
