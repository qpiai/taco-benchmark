# TACO hand-object episodes (ROS 2 bags)

QpiAI annotations of the [TACO](https://taco2024.github.io/) egocentric videos as ROS 2 bags: one bag per task step,
MCAP storage, standard message types only. These are the same episodes as the LeRobot dataset in `../lerobot/`.

- 9,504 bags from 2,235 clips, 9,415 marked `valid`
- No video. The source videos are part of the TACO release.

## Unpacking

The bags are shipped as one zstd-compressed tar archive, split into parts of at most 40 MB:

```bash
cat ros2_bags.tar.zst.part-* | zstd -d | tar -x     # creates ros2_bags/
```

## Layout

- `ros2_bags/<clip>/<episode_id>/` is one bag (`metadata.yaml` + one `.mcap` file).
- `ros2_bags/index.json` lists every bag with its task, main hand, `valid` flag and per-topic message counts.
  Filter on `valid` for training.

## Frames and units

- Everything is in `camera_optical_frame`: x right, y down, z forward, metres (ROS REP 103 optical convention).
  The camera is head-mounted and moves; there is no fixed world frame in these bags.
- Timestamps: `stamp = 1000000000 s + seconds since the start of the source clip`. The offset exists because tf2 reads
  a stamp of 0 as "latest". Bags from the same clip share one timeline.
- Episodes are at 10 Hz; each topic carries at most one message per frame.

## Topics

| Topic | Type | When |
|---|---|---|
| `/tf` | tf2_msgs/TFMessage | each frame: `left_wrist`, `right_wrist`, `left_grip_point`, `right_grip_point`, `obj<slot>` when measured |
| `/hands/left/joints`, `/hands/right/joints` | geometry_msgs/PoseArray | frames where all 21 joints were measured; orientation is identity (joints are points) |
| `/hands/left/seen`, `/hands/right/seen` | std_msgs/Bool | every frame |
| `/objects/obj<slot>/pose` | geometry_msgs/PoseStamped | frames where the object was tracked |
| `/episode/info` | std_msgs/String | once, at the first frame: JSON with task, main hand, `valid` flag, object names and roles |

Joint order in each PoseArray: wrist, then thumb, index, middle, ring and pinky (MCP, PIP, DIP, tip), 21 joints.
The same fields are stored in each bag's `metadata.yaml` under `episode.*`, readable with `ros2 bag info`.

Nothing is interpolated: a frame without a measurement has no message on that topic. (The LeRobot dataset fills gaps
instead, because training code needs a value on every frame.)

## Use

- Replay: `ros2 bag play ros2_bags/<clip>/<episode_id>` (Iron or newer reads MCAP out of the box; on Humble install
  `ros-humble-rosbag2-storage-mcap`).
- Inspect: `ros2 bag info ros2_bags/<clip>/<episode_id>`, or open the `.mcap` file in Foxglove.
- Python without ROS: `pip install rosbags`, then `rosbags.highlevel.AnyReader`.

## License

CC BY 4.0, like the rest of this repository. The episodes are derived from TACO; see the TACO dataset's terms.
