---
license: cc-by-4.0
tags: [LeRobot, egocentric, hand-object-interaction, TACO]
configs:
- config_name: default
  data_files: data/*/*.parquet
---
# TACO hand-object episodes (LeRobot v3.0)

QpiAI annotations of the [TACO](https://taco2024.github.io/) egocentric videos, one episode per task step.

- 9,504 episodes from 2,235 clips, 96,095 frames at 10 Hz
- 9,415 episodes marked `valid`
- 9,300 distinct step descriptions
- No video. The source videos are part of the TACO release.

## Loading

```python
from lerobot.datasets.lerobot_dataset import LeRobotDataset

ds = LeRobotDataset("qpiai/taco-hand-object", root="dataset/lerobot")
frame = ds[0]
print(frame["task"], frame["observation.right_hand_joints"].shape)
```

Tested with LeRobot 0.6.1.

## Conventions

- Positions are in metres in the camera frame (x right, y down, z forward). The camera is head-mounted.
- Hand joints follow the 21-joint layout: wrist, then thumb, index, middle, ring and pinky (MCP, PIP, DIP, tip).
- Gaps are filled by interpolation inside an episode and by the nearest value at the ends.
  `observation.left_hand_seen`, `observation.right_hand_seen` and `observation.object_tracked` mark the frames that
  were actually measured.
- The last frame of each episode has zero motion.

## Features

| Key | Type | Shape | Contents |
|---|---|---|---|
| `observation.state` | float32 | 6 | Left and right grip point (between thumb and index finger), xyz |
| `action` | float32 | 3 | Main hand's grip-point motion to the next frame, xyz |
| `observation.left_hand_seen` | bool | 1 | Left hand measured in this frame |
| `observation.right_hand_seen` | bool | 1 | Right hand measured in this frame |
| `observation.left_wrist_pos` | float32 | 3 | Left wrist position |
| `observation.right_wrist_pos` | float32 | 3 | Right wrist position |
| `observation.left_hand_joints` | float32 | 63 | Left hand, 21 joints × xyz |
| `observation.right_hand_joints` | float32 | 63 | Right hand, 21 joints × xyz |
| `observation.main_hand_is_right` | bool | 1 | Whether the right hand leads this step |
| `observation.object_pose` | float32 | 56 | Up to 8 objects × (position xyz, quaternion xyzw) |
| `observation.object_tracked` | bool | 8 | Object slot measured in this frame |
| `is_first`, `is_last` | bool | 1 | Episode boundaries |
| `timestamp`, `frame_index`, `episode_index`, `index`, `task_index` | | 1 | Standard LeRobot indices |

The task string (`task`) is a short description of the step, for example
"Holds the bowl tilted and brushes along its rim and surface with repeated strokes".

## Episode metadata

`meta/episodes` has these columns as well as the standard LeRobot ones:

| Column | Contents |
|---|---|
| `source_clip` | TACO sequence the episode comes from |
| `step` | Step number within the clip |
| `main_hand` | `left` or `right` |
| `source_start_s`, `source_end_s` | Start and end of the step in the source video, in seconds |
| `objects` | What each object slot holds, with its role: `manipulated`, `tool` or `workpiece` |
| `valid` | `false` for steps shorter than 0.5 s or where the main hand is visible in less than 60% of frames |

## License

Annotations © 2026 QpiAI, CC BY 4.0. The underlying videos and ground truth belong to the TACO authors and are subject
to the TACO dataset's terms. Please cite TACO when using this data:

```bibtex
@inproceedings{liu2024taco,
  title     = {TACO: Benchmarking Generalizable Bimanual Tool-ACtion-Object Understanding},
  author    = {Liu, Yun and Yang, Haolin and Si, Xu and Liu, Ling and Li, Zipeng and Zhang, Yuxiang and Liu, Yebin and Yi, Li},
  booktitle = {Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)},
  year      = {2024}
}
```
