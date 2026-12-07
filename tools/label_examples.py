"""Add object name labels to the example videos and frames shown in the README and on the website.

Reads the unlabelled examples from docs/example_sources/ and writes labelled copies to
docs/examples/ (same file names). Each label sits on the object, at the object
position stored in the released LeRobot dataset, projected into the frame with the TACO
camera intrinsics.

Needs opencv-python, pandas, pyarrow and Pillow, and ffmpeg on the PATH.
Run from the repository root:
    python3 tools/label_examples.py --intrinsics-zip /path/to/Egocentric_Camera_Parameters.zip
"""
import argparse
import io
import json
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

import cv2
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "docs" / "example_sources"
OUTPUT = ROOT / "docs" / "examples"
DATASET = ROOT / "dataset" / "lerobot"

# The example videos are 960 x 540, half the size of the 1920 x 1080 TACO frames.
VIDEO_SCALE = 0.5
VIDEO_FPS = 10

# One accent colour for every tag. The outlines already in the videos use their own
# colours, so colouring tags by role would suggest a match that is not there.
ACCENT = (124, 77, 255)
TAG_BACKGROUND = (20, 20, 26, 210)
TAG_GAP = 4

# Tracking misses the odd frame, and steps have short pauses between them. Gaps up to this
# many frames between two measured positions are filled in a straight line, so tags do not
# flicker. Longer gaps stay empty: guessing over a long gap could put a tag off the object.
MAX_GAP_FRAMES = 8

# Objects that are not worth a tag. The table mat is the surface everything stands on,
# and its centre falls on empty table, between the real objects. A generic name says nothing.
SURFACE_WORDS = ["mat", "table", "tablecloth"]
GENERIC_NAMES = ["held object", "object", "unknown object"]

FONT = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 15)


def read_parquet_folder(folder, columns=None):
    """Read every parquet file under a folder into one table."""
    tables = []
    for path in sorted(folder.glob("*/*.parquet")):
        tables.append(pd.read_parquet(path, columns=columns))
    return pd.concat(tables, ignore_index=True)


def read_intrinsics(intrinsics_zip, action, recording):
    """Return the 3 x 3 camera matrix of one TACO recording, scaled to the example video size."""
    inner_path = f"Egocentric_Camera_Parameters/({action})/{recording}/egocentric_intrinsic.txt"
    with zipfile.ZipFile(intrinsics_zip) as archive:
        text = archive.read(inner_path).decode()
    matrix = np.loadtxt(io.StringIO(text))
    matrix[0, :] = matrix[0, :] * VIDEO_SCALE
    matrix[1, :] = matrix[1, :] * VIDEO_SCALE
    return matrix


def parse_object(entry):
    """Split an episode object entry such as 'obj1: white scrub brush (tool)' into (slot, name, role)."""
    slot_text, rest = entry.split(": ", 1)
    slot = int(slot_text.replace("obj", ""))
    name, role = rest.rsplit(" (", 1)
    return slot, name, role.rstrip(")")


def is_worth_labelling(name):
    """False for the table surface and for generic names; True for every real, named object."""
    if name in GENERIC_NAMES:
        return False
    words = name.split()
    for surface_word in SURFACE_WORDS:
        if surface_word in words:
            return False
    return True


def project(camera_matrix, position):
    """Project a 3D camera-frame point to (x, y) pixels. Returns None if it is behind the camera."""
    if position[2] <= 0.01:
        return None
    pixel = camera_matrix @ position
    return pixel[0] / pixel[2], pixel[1] / pixel[2]


def measured_positions(clip, episodes, frames, camera_matrix, frame_count):
    """Collect every measured object position of one clip, per object name.

    Returns {name: {video_frame: (x, y)}}. Only frames where the object was actually tracked
    are included, and only objects worth a tag.
    """
    positions = {}
    clip_episodes = episodes[episodes["source_clip"] == clip]

    for _, episode in clip_episodes.iterrows():
        objects = []
        for entry in episode["objects"]:
            objects.append(parse_object(entry))

        episode_frames = frames[frames["episode_index"] == episode["episode_index"]]
        for _, frame in episode_frames.iterrows():
            seconds = episode["source_start_s"] + frame["timestamp"]
            video_frame = int(round(seconds * VIDEO_FPS))
            if video_frame >= frame_count:
                continue

            poses = np.array(frame["observation.object_pose"]).reshape(8, 7)
            tracked = frame["observation.object_tracked"]
            for slot, name, role in objects:
                if not is_worth_labelling(name):
                    continue
                # The dataset fills untracked frames itself; skip those and fill gaps here instead.
                if not tracked[slot]:
                    continue
                point = project(camera_matrix, poses[slot, :3])
                if point is None:
                    continue
                if name not in positions:
                    positions[name] = {}
                positions[name][video_frame] = point
    return positions


def fill_short_gaps(track):
    """Fill gaps of up to MAX_GAP_FRAMES between measured frames of one object, in a straight line.

    track is {video_frame: (x, y)}; returns a new dictionary with the gaps filled.
    """
    filled = dict(track)
    measured_frames = sorted(track)
    for before, after in zip(measured_frames, measured_frames[1:]):
        gap = after - before
        if gap <= 1 or gap > MAX_GAP_FRAMES:
            continue
        start_x, start_y = track[before]
        end_x, end_y = track[after]
        for step in range(1, gap):
            share = step / gap
            filled[before + step] = (start_x + share * (end_x - start_x),
                                     start_y + share * (end_y - start_y))
    return filled


def labels_per_video_frame(clip, episodes, frames, camera_matrix, frame_count):
    """Work out which labels to draw on every video frame of one clip.

    Returns a list with one entry per video frame; each entry is a list of (name, x, y).
    """
    positions = measured_positions(clip, episodes, frames, camera_matrix, frame_count)
    labels = []
    for _ in range(frame_count):
        labels.append([])

    for name, track in positions.items():
        for video_frame, (x, y) in fill_short_gaps(track).items():
            labels[video_frame].append((name, x, y))
    return labels


def boxes_overlap(first, second):
    """True if two (left, top, right, bottom) boxes overlap, counting the gap between tags."""
    if first[2] + TAG_GAP <= second[0] or second[2] + TAG_GAP <= first[0]:
        return False
    if first[3] + TAG_GAP <= second[1] or second[3] + TAG_GAP <= first[1]:
        return False
    return True


def candidate_tops(y, tag_height):
    """Tag top positions to try, best first: just above the object, just below it, then further out."""
    # 12 px keeps the tag clear of its own dot (7 px radius plus the 4 px gap).
    above = int(y - tag_height - 12)
    below = int(y + 12)
    step = tag_height + TAG_GAP
    tops = [above, below]
    for distance in range(1, 6):
        tops.append(above - distance * step)
        tops.append(below + distance * step)
    return tops


def place_tag(x, y, tag_width, tag_height, placed_boxes, image_width, lowest_allowed):
    """Choose where a tag goes: the first candidate spot that is inside the frame and clear of
    every tag and object dot already placed. Falls back to just above the object.

    Returns the tag's (left, top, right, bottom) box.
    """
    left = int(x - tag_width / 2)
    left = max(4, min(left, image_width - tag_width - 4))

    for top in candidate_tops(y, tag_height):
        if top < 4 or top + tag_height > lowest_allowed:
            continue
        box = (left, top, left + tag_width, top + tag_height)
        is_clear = True
        for other in placed_boxes:
            if boxes_overlap(box, other):
                is_clear = False
                break
        if is_clear:
            return box

    top = max(4, min(int(y - tag_height - 10), lowest_allowed - tag_height))
    return (left, top, left + tag_width, top + tag_height)


def own_dot_box(x, y):
    """The small box an object's dot takes up."""
    return (int(x) - 7, int(y) - 7, int(x) + 7, int(y) + 7)


def draw_labels(image, frame_labels):
    """Draw one rounded name tag per object onto a PIL image, with a dot on the object itself."""
    draw = ImageDraw.Draw(image, "RGBA")
    # Keep tags clear of the caption bar at the bottom of the video.
    lowest_allowed = image.height - 50

    # Place tags in a fixed order (by name), so when two objects are close together each
    # keeps the same spot from frame to frame instead of the two tags swapping places.
    ordered_labels = sorted(frame_labels)

    # Every object's dot counts as taken, so no tag hides another object's position.
    placed_boxes = []
    for _, x, y in frame_labels:
        placed_boxes.append(own_dot_box(x, y))
    for name, x, y in ordered_labels:
        text_box = draw.textbbox((0, 0), name, font=FONT)
        tag_width = text_box[2] - text_box[0] + 30
        tag_height = text_box[3] - text_box[1] + 14
        box = place_tag(x, y, tag_width, tag_height, placed_boxes, image.width, lowest_allowed)
        placed_boxes.append(box)

        left, top, right, bottom = box
        draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=ACCENT + (255,), outline=(255, 255, 255, 255), width=2)
        draw.rounded_rectangle(box, radius=tag_height // 2, fill=TAG_BACKGROUND)
        dot_y = top + tag_height // 2
        draw.ellipse((left + 9, dot_y - 4, left + 17, dot_y + 4), fill=ACCENT + (255,))
        draw.text((left + 22, top + 6 - text_box[1]), name, font=FONT, fill=(255, 255, 255, 255))
    return image


def read_video(path):
    """Read every frame of a video as a list of RGB PIL images."""
    capture = cv2.VideoCapture(str(path))
    images = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        images.append(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)))
    capture.release()
    return images


def write_video(images, path):
    """Write RGB PIL images to an H.264 MP4 that plays in every browser."""
    with tempfile.TemporaryDirectory() as folder:
        for index, image in enumerate(images):
            image.save(f"{folder}/{index:04d}.png")
        command = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(VIDEO_FPS),
                   "-i", f"{folder}/%04d.png", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                   "-crf", "23", "-movflags", "+faststart", str(path)]
        subprocess.run(command, check=True)


def closest_frame_index(still, images):
    """Return the index of the video frame that looks most like the still image."""
    still_pixels = np.asarray(still.convert("RGB").resize(images[0].size), dtype=np.float32)
    best_index = 0
    best_difference = None
    for index, image in enumerate(images):
        difference = np.abs(np.asarray(image, dtype=np.float32) - still_pixels).mean()
        if best_difference is None or difference < best_difference:
            best_index = index
            best_difference = difference
    return best_index


def main():
    """Label every example clip and its still frame."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--intrinsics-zip", required=True,
                        help="Egocentric_Camera_Parameters.zip from the TACO release")
    arguments = parser.parse_args()

    examples = json.loads((ROOT / "results" / "examples.json").read_text())
    episodes = read_parquet_folder(DATASET / "meta" / "episodes",
                                   ["episode_index", "source_clip", "source_start_s", "objects"])
    frames = read_parquet_folder(DATASET / "data",
                                 ["episode_index", "timestamp", "observation.object_pose",
                                  "observation.object_tracked"])

    for example in examples:
        clip = example["clip"]
        action = example["action"]
        recording = clip.rsplit("_", 2)[-2] + "_" + clip.rsplit("_", 1)[-1]
        camera_matrix = read_intrinsics(arguments.intrinsics_zip, action, recording)

        images = read_video(SOURCES / f"{clip}.mp4")
        labels = labels_per_video_frame(clip, episodes, frames, camera_matrix, len(images))

        labelled = []
        for image, frame_labels in zip(images, labels):
            labelled.append(draw_labels(image.copy(), frame_labels))
        write_video(labelled, OUTPUT / f"{clip}.mp4")

        # The still frame is one of the video frames; label it with that frame's objects.
        still = Image.open(SOURCES / f"{clip}.jpg").convert("RGB")
        still_index = closest_frame_index(still, images)
        draw_labels(still, labels[still_index]).save(OUTPUT / f"{clip}.jpg", quality=90)
        print(f"{clip}: {len(images)} frames, still = frame {still_index}")



if __name__ == "__main__":
    if shutil.which("ffmpeg") is None:
        raise SystemExit("ffmpeg is needed to write the videos")
    main()
