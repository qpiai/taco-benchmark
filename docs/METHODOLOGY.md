# Methodology

## Dataset

[TACO](https://taco2024.github.io/) (Liu et al., CVPR 2024) records bimanual tool use (brushing, cutting, pouring,
stirring, measuring and more) on a tabletop with optical motion capture. We use the egocentric view only:

- 2,311 egocentric RGB sequences, 1920×1080 at 30 fps, 3.35 hours in total (median clip 4.9 s)
- per-frame MANO hand poses (both hands), object 6-DoF poses, object meshes and camera parameters
  from the official release

## Inputs given to QpiAI Pro

The RGB video and the camera intrinsics shipped with the dataset. QpiAI Pro gets no ground-truth poses,
masks, object lists or action labels. It was not trained or fine-tuned on TACO.

Videos are processed at 10 frames per second (every frame at that rate). Ground truth is sampled at the same timestamps.

## Clips scored

| | Sequences |
|---|---|
| In the dataset | 2,311 |
| Video shorter than the pose stream (cannot be aligned) | −60 |
| Failed to process | −3 |
| Invalid ground truth (camera pose puts hands and objects behind the camera) | −7 |
| **Scored** | **2,241** |

The lists are in [`results/excluded_clips.json`](../results/excluded_clips.json).

## Aggregation

Each metric is computed per clip. The dataset value is the **mean over clips**, with a **95% confidence interval** from
a bootstrap over clips (10,000 resamples). The median over clips is reported as well. Some metrics are undefined for
some clips (grasp timing needs at least one true grasp; held-object pose needs a held object), so clip counts differ
between metrics.

## Metrics

### Hand detection

| Metric | Definition |
|---|---|
| Hands found (%) | Frames with a ground-truth hand in view where that hand is detected |
| Left/right swapped (%) | Detected hands assigned the wrong side |
| 2D keypoint error (px) | Mean distance between predicted and true 2D joints on 1920×1080 frames |

### 3D hand pose

| Metric | Definition |
|---|---|
| MPJPE (mm) | Mean 3D distance over 21 joints in camera coordinates, no alignment |
| Root-relative MPJPE (mm) | MPJPE after translating the prediction so the wrists coincide |
| PA-MPJPE (mm) | MPJPE after Procrustes alignment (scale, rotation and translation removed) |
| Palm direction (°) | Angle between predicted and true palm normals |
| Hand distance ratio | Predicted camera-to-hand distance ÷ true distance (1.0 is perfect) |

### Hand motion

The hand's position is the **knuckle centre**: the mean of the index, middle and ring MCP joints.

| Metric | Definition |
|---|---|
| Trajectory error (mm) | Mean 3D distance between predicted and true knuckle centre over the clip |
| Path length error (%) | Relative error of the total distance travelled |
| Jitter ratio | Mean frame-to-frame change of speed, prediction ÷ ground truth (1.0 = as smooth as the real motion) |

### Grasp timing

A **true grasp** is any period in which a hand is within 5 mm of an object's mesh, computed from the motion-capture
hand and object poses.

| Metric | Definition |
|---|---|
| Grasps found (%) | True grasp episodes matched by a predicted episode |
| Grasp start / end error (s) | Absolute start and end time error of matched grasps |
| Grasp temporal IoU | Time IoU between true and predicted grasp periods; missed grasps count as 0 |
| Correct hand + object (%) | True holding frames where both the hand and the held object are identified correctly |

### Held object

| Metric | Definition |
|---|---|
| Position error (mm) | 3D distance between predicted and true object centre while held |
| Rotation error (°) | Error of the object's rotation relative to the start of the grasp |

### Objects

QpiAI Pro annotates the objects the hands interact with: an object held in a hand, or one being worked on with a
held tool. Box recall and mask IoU are therefore scored on **objects in hand contact**: for each frame, the objects that
a hand is touching (within 5 mm of the object mesh, from the motion-capture poses).

Ground-truth boxes and masks are the **visible** extent of each object, rendered from the object meshes and poses with
hands and other objects occluding them.

| Metric | Definition |
|---|---|
| Box recall (%) | Objects in hand contact with a predicted box at IoU ≥ 0.5, per frame |
| Box precision (%) | Predicted boxes that match a ground-truth object at IoU ≥ 0.5 |
| Mask IoU | IoU with the true visible mask for objects in hand contact; frames where the object is not tracked count as 0 |
| Mask IoU (tracked frames) | Mask IoU over the frames where the object is tracked |
| Track IDs per object | Distinct IDs given to one tracked object (1.0 is perfect) |
| ID switches per object | Times an ID moves from one object to another |
| Object name accuracy (%) | Tracked objects given the correct category name |

## Baseline

As a floor, the true hands of a *different* clip are scored as if they were this clip's answer (knuckle centre error,
200 clip pairs). Any useful prediction should be far below this value.

## Scorer self-check

Scoring each clip's ground truth against itself gives the perfect value for every metric.

## Processing performance

Measured over the whole dataset on one machine with a single NVIDIA A100 80GB PCIe GPU.

- **Wall-clock hours per hour of video**: elapsed time from the first clip started to the last clip finished,
  divided by the hours of video processed

Wall-clock time covers everything from reading the video to writing the final annotation files.
