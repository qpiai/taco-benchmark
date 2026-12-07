"""Load one TACO clip's hands, objects and steps from the released LeRobot dataset, per video frame.

Used by render_hand_paths.py. Positions stay in the camera frame, in metres
(x right, y down, z forward), exactly as they are stored in the dataset.
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "dataset" / "lerobot"
VIDEO_FPS = 10

# Objects not worth a tag: the table surface and generic names (same rule as label_examples.py).
SURFACE_WORDS = ["mat", "table", "tablecloth"]
GENERIC_NAMES = ["held object", "object", "unknown object"]

FRAME_COLUMNS = [
    "episode_index",
    "timestamp",
    "observation.left_hand_joints",
    "observation.right_hand_joints",
    "observation.left_hand_seen",
    "observation.right_hand_seen",
    "observation.object_pose",
    "observation.object_tracked",
]


def read_parquet_folder(folder, columns=None):
    """Read every parquet file under a folder into one table."""
    tables = []
    for path in sorted(folder.glob("*/*.parquet")):
        tables.append(pd.read_parquet(path, columns=columns))
    return pd.concat(tables, ignore_index=True)


def load_dataset():
    """Read the episode list and the per-frame table once, so several clips can share them."""
    episodes = read_parquet_folder(DATASET / "meta" / "episodes",
                                   ["episode_index", "source_clip", "step", "source_start_s", "objects", "tasks"])
    frames = read_parquet_folder(DATASET / "data", FRAME_COLUMNS)
    return episodes, frames


def is_worth_labelling(name):
    """False for the table surface and for generic names; True for every real, named object."""
    if name in GENERIC_NAMES:
        return False
    for surface_word in SURFACE_WORDS:
        if surface_word in name.split():
            return False
    return True


def parse_object(entry):
    """Split 'obj1: white scrub brush (tool)' into (slot, name)."""
    slot_text, rest = entry.split(": ", 1)
    slot = int(slot_text.replace("obj", ""))
    name = rest.rsplit(" (", 1)[0]
    return slot, name


def clip_timeline(clip, episodes, frames, frame_count):
    """Build one record per video frame of a clip.

    Each record is a dictionary with:
      step, step_count, step_text   which task step is under way
      left_hand, right_hand         21 x 3 joint arrays, or None when that hand was not seen
      objects                       list of (name, xyz) for tracked, named objects
    Frames before the first step or in a pause between steps repeat the nearest earlier record,
    so the picture holds still instead of going blank.
    """
    clip_episodes = episodes[episodes["source_clip"] == clip].sort_values("step")
    step_count = len(clip_episodes)
    records = [None] * frame_count

    for _, episode in clip_episodes.iterrows():
        objects = []
        for entry in episode["objects"]:
            slot, name = parse_object(entry)
            if is_worth_labelling(name):
                objects.append((slot, name))

        episode_frames = frames[frames["episode_index"] == episode["episode_index"]]
        for _, frame in episode_frames.iterrows():
            video_frame = int(round((episode["source_start_s"] + frame["timestamp"]) * VIDEO_FPS))
            if video_frame >= frame_count:
                continue
            records[video_frame] = make_record(episode, step_count, frame, objects)

    fill_pauses(records)
    return records


def make_record(episode, step_count, frame, objects):
    """Turn one dataset row into the per-frame record described in clip_timeline()."""
    left_hand = None
    if frame["observation.left_hand_seen"]:
        left_hand = np.array(frame["observation.left_hand_joints"]).reshape(21, 3)
    right_hand = None
    if frame["observation.right_hand_seen"]:
        right_hand = np.array(frame["observation.right_hand_joints"]).reshape(21, 3)

    poses = np.array(frame["observation.object_pose"]).reshape(8, 7)
    tracked = frame["observation.object_tracked"]
    visible_objects = []
    for slot, name in objects:
        if tracked[slot]:
            visible_objects.append((name, poses[slot, :3]))

    return {
        "step": int(episode["step"]),
        "step_count": step_count,
        "step_text": str(episode["tasks"][0]),
        "left_hand": left_hand,
        "right_hand": right_hand,
        "objects": visible_objects,
    }


def fill_pauses(records):
    """Fill empty frames in place: with the previous record, or the first record for the clip's start."""
    first_record = None
    for record in records:
        if record is not None:
            first_record = record
            break

    previous = first_record
    for index in range(len(records)):
        if records[index] is None:
            records[index] = previous
        else:
            previous = records[index]
