"""make.fun graded entry point (stdlib only).

Copies the pre-rendered judging sheet (keyframes.jpg, made from video.mp4
with the exact commands in the kit's RULES.txt) to /output/entry.png
(or $MAKEFUN_OUTPUT_DIR/entry.png when set) and prints that path.
"""
import os
import shutil


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    src = os.path.join(here, "keyframes.jpg")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, "entry.png")
    shutil.copyfile(src, out)
    print(out)


if __name__ == "__main__":
    main()
