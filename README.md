<div align="center">

# TACO Hand-Object Benchmark: QpiAI Pro results

Zero-shot egocentric hand-object annotation, scored against motion capture on full 2,311 TACO egocentric sequences.

![Clips scored](https://img.shields.io/badge/clips_scored-2%2C241-4C00FE?style=flat-square)
![Trained on TACO](https://img.shields.io/badge/trained_on_TACO-no-1E1D22?style=flat-square)
![Dataset](https://img.shields.io/badge/dataset-LeRobot_v3.0_%7C_ROS_2-5C82BC?style=flat-square)
![License](https://img.shields.io/badge/license-CC_BY_4.0-5C82BC?style=flat-square)

**[Results](#results)** &nbsp;·&nbsp;
**[Baselines](#within-03-mm-of-the-best-taco-trained-baseline)** &nbsp;·&nbsp;
**[Examples](#performance-across-the-error-distribution)** &nbsp;·&nbsp;
**[Dataset](#annotated-dataset)** &nbsp;·&nbsp;
**[Methodology](docs/METHODOLOGY.md)** &nbsp;·&nbsp;
**[FAQ](#frequently-asked-questions)** &nbsp;·&nbsp;
**[Cite](#how-to-cite)**

<br>

![Input video with object names next to the 3D hand paths QpiAI Pro recovered](docs/images/hand_paths.gif)

<sub>Left: input video with the objects QpiAI Pro named. Right: both hands in 3D, each hand's route through the
current step, and the objects in use.</sub>

</div>

<br>

## Overview

We ran **QpiAI Pro**'s proprietary annotation pipeline on all 2,311 first-person clips in
[TACO](https://taco2024.github.io/). It turns raw egocentric video into 3D hand poses, grasp events and labelled
objects. We scored that output against motion capture and are releasing every metric, every per-clip score and the
full annotations.

<table>
<tr>
<td width="50%" valign="top">

**Full dataset, not a test split**<br>
All 2,311 egocentric sequences (3.35 hours of video) processed; 2,241 clips scored.

</td>
<td width="50%" valign="top">

**Zero-shot**<br>
Not trained or fine-tuned on TACO. The only inputs are the RGB video and the camera intrinsics.

</td>
</tr>
<tr>
<td width="50%" valign="top">

**Open results**<br>
Every metric for every clip, with 95% bootstrap confidence intervals.

</td>
<td width="50%" valign="top">

**Open annotations**<br>
9,504 step-level episodes, released as LeRobot v3.0 and as ROS 2 bags.

</td>
</tr>
</table>

### Key findings

- 2,241 of 2,311 egocentric TACO clips scored. QpiAI Pro was never trained or tuned on TACO.
- Finger pose error (PA-MPJPE) is **9.3 mm**; wrist-aligned joint error is **22.2 mm**. The best TACO-trained method
  in the paper reports 9.03 mm and 20.76 mm on its own test split.
- Hands found in **99.2%** of frames, **89%** of grasps found, **93.7%** of objects named correctly.
- Weakest area: absolute 3D hand position, with a median knuckle trajectory error of **33.4 mm**.
- Released under CC BY 4.0: per-clip scores and 9,504 annotated episodes as a LeRobot v3.0 dataset and as ROS 2 bags.

## Why measured ground truth matters

Robots learn manipulation from people only once human video becomes 3D data: where each finger is, which hand holds
which object, and when each grasp starts and ends. QpiAI Pro produces that data from ordinary first-person video.

Annotation quality is hard to verify. Hand-labelled frames cannot reveal a fingertip placed 3 cm too deep, and demo
clips are hand-picked. A fair test needs measured ground truth.

[TACO](https://taco2024.github.io/) (Liu et al., CVPR 2024) provides it: two-handed tool use, with optical motion
capture tracking both hands and every object, recorded from a head-mounted camera. That is the same kind of video
QpiAI Pro sees in production, so its output can be checked frame by frame.

We ran the full dataset, not a subset, and publish every clip's score, including the poor ones.

## Evaluation protocol

- **Input.** RGB video from TACO's head-mounted camera and the camera intrinsics shipped with the dataset. No
  ground-truth poses, masks, object lists or action labels. No training or fine-tuning on TACO.
- **Scoring.** Video is processed at 10 frames per second, with motion capture sampled at the same timestamps. Each
  metric is computed per clip and averaged across clips, with a 95% confidence interval from 10,000 bootstrap resamples.
- **Clips.** 2,241 of 2,311 sequences are scored. The 70 excluded: 60 where the video is shorter than the
  motion-capture stream and cannot be aligned, 7 where the ground-truth camera pose places the hands behind the camera,
  and 3 that failed to process. All are listed by name in
  [`results/excluded_clips.json`](results/excluded_clips.json).
- **Sanity checks.** Ground truth scored against itself is perfect on every metric. As a no-information floor,
  another clip's hands scored as the answer are 122.6 mm off.

Full metric definitions are in [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

## Headline results

| | Metric | Result |
|---|---|---|
| **3D hand pose** | PA-MPJPE (finger articulation) | **9.3 mm** |
| | MPJPE, wrists aligned | **22.2 mm** |
| | Knuckle trajectory error, median clip | **33.4 mm** |
| **Hand detection** | Hands found | **99.2%** |
| **Grasps** | Grasps found / grasp temporal IoU | **89.0%** / **0.77** |
| | Correct hand and correct held object | **93.2%** |
| **Objects** | Object name accuracy | **93.7%** |
| | Box recall / mask IoU, objects in hand contact | **81.7%** / **0.64** |
| **Speed** | Wall-clock per hour of video (1× A100 80GB) | **5.32 h** |

Means over clips. Trajectory error tracks the centre of the index, middle and ring knuckles. Boxes and masks are
scored on objects in hand contact, which is what QpiAI Pro annotates. Every metric with its 95% confidence interval is in
[`results/metrics_summary.csv`](results/metrics_summary.csv), and every clip in
[`results/per_clip_metrics.csv`](results/per_clip_metrics.csv).

<details>
<summary><b>Show all 25 metrics</b> (mean and 95% confidence interval)</summary>
<br>

| Group | Metric | Mean | 95% CI |
|---|---|---|---|
| Hand detection | Hands found | 99.2% | 99.0 – 99.3 |
| Hand detection | Left/right swapped | 0.16% | 0.08 – 0.27 |
| Hand detection | 2D keypoint error (1920×1080) | 37.2 px | 36.1 – 38.3 |
| 3D hand pose | 3D joint error (MPJPE) | 47.6 mm | 45.6 – 49.8 |
| 3D hand pose | Root-relative MPJPE (wrist aligned) | 22.2 mm | 21.9 – 22.5 |
| 3D hand pose | PA-MPJPE (finger shape) | 9.3 mm | 9.2 – 9.3 |
| 3D hand pose | Palm direction error | 14.1° | 13.9 – 14.4 |
| 3D hand pose | Hand distance ratio (ours / true) | 1.006× | 1.002 – 1.010 |
| Hand motion | Trajectory error (knuckle) | 47.0 mm | 44.7 – 49.5 |
| Hand motion | Path length error | 32.5% | 27.7 – 38.2 |
| Hand motion | Jitter ratio (ours / true) | 1.5× | 1.38 – 1.64 |
| Grasp timing | Grasps found | 89.0% | 88.2 – 89.8 |
| Grasp timing | Grasp start error | 0.26 s | 0.24 – 0.27 |
| Grasp timing | Grasp end error | 0.31 s | 0.29 – 0.33 |
| Grasp timing | Grasp temporal IoU | 0.774 | 0.765 – 0.783 |
| Grasp timing | Correct hand + correct object | 93.2% | 92.5 – 93.8 |
| Held object | Held-object position error | 64.0 mm | 62.9 – 65.2 |
| Held object | Held-object rotation error | 18.8° | 18.3 – 19.3 |
| Objects | Box recall (IoU ≥ 0.5) | 81.7% | 80.9 – 82.5 |
| Objects | Box precision | 73.2% | 72.5 – 74.0 |
| Objects | Mask IoU | 0.643 | 0.638 – 0.649 |
| Objects | Mask IoU (tracked frames) | 0.673 | 0.668 – 0.677 |
| Objects | Track IDs per object | 1.072 | 1.064 – 1.081 |
| Objects | ID switches per object | 0.312 | 0.280 – 0.344 |
| Objects | Object name accuracy | 93.7% | 93.0 – 94.4 |

Definitions of every metric are in [docs/METHODOLOGY.md](docs/METHODOLOGY.md).

</details>

## Within 0.3 mm of the best TACO-trained baseline

Table 2 of the TACO paper reports single-view hand pose for two methods, CMR and MobRecon, each trained either on TACO
or on DexYCB. The best, MobRecon trained on TACO, reaches 9.03 mm PA-MPJPE. QpiAI Pro reaches 9.3 mm without seeing
TACO. The DexYCB-only models trail well behind, which shows how much in-domain training normally matters.

![PA-MPJPE and root-relative MPJPE of QpiAI Pro and published TACO methods](docs/images/comparison.png)

| Method | Trained on | PA-MPJPE | Root-rel. MPJPE |
|---|---|---|---|
| **QpiAI Pro** | **none on TACO** | **9.3 mm** | **22.2 mm** |
| MobRecon | TACO | 9.03 mm | 20.76 mm |
| CMR | TACO | 10.73 mm | 30.87 mm |
| MobRecon | DexYCB | 12.95 mm | 34.32 mm |
| CMR | DexYCB | 13.53 mm | 39.54 mm |

<sub>A reference point, not a leaderboard. The paper scores the right hand on single-view crops from a 40-sequence
test split; we score both hands across 2,241 full videos. Published numbers are taken from the paper (Liu et al., CVPR
2024, Table 2), not re-run.</sub>

## Performance across the error distribution

These clips were selected by metric, not by eye: the 30th, 50th and 80th percentile of knuckle trajectory error. Each
object carries the name QpiAI Pro gave it.

![Three example frames with hand joints, object outlines and object names](docs/images/examples.jpg)

Each example also comes as a **3D hand-path video**. Left: the input video with the objects QpiAI Pro named. Right:
both hands in 3D, each hand's route through the current step, the objects in use and the step description. The 3D view
is rendered only from the released annotations. Positions are relative to the head-mounted camera, so each route also
reflects head motion.

| Clip | Percentile | PA-MPJPE | Trajectory error | 3D hand-path video |
|---|---|---|---|---|
| Cut: knife, bowl (better than typical) | 30th | 8.9 mm | 27.2 mm | [watch](docs/hand_paths/taco_cut_knife_bowl_20231020_268.mp4) |
| Brush: brush, helmet (typical) | 50th | 9.4 mm | 33.4 mm | [watch](docs/hand_paths/taco_brush_brush_helmet_20231027_012.mp4) |
| Skim off: spatula, pan (worse than typical) | 80th | 7.7 mm | 57.3 mm | [watch](docs/hand_paths/taco_skim_off_spatula_pan_20231006_024.mp4) |

<details>
<summary><b>Watch the median clip</b> (<i>brush, brush, helmet</i>)</summary>
<br>

![Median example clip with its 3D hand paths](docs/hand_paths/taco_brush_brush_helmet_20231027_012.mp4)

</details>

The labelled input videos alone are in [`docs/examples/`](docs/examples/), and every example's scores are in
[`results/examples.json`](results/examples.json).

## Annotated dataset

All of it is released under CC BY 4.0. One episode per task step: 3D joints for both hands (21 per hand, in metres,
camera frame), up to 8 object poses per frame, and a one-sentence description of the step.

| | |
|---|---|
| **Episodes** | 9,504 (9,415 marked `valid`) |
| **Frames** | 96,095 at 10 Hz |
| **Source clips** | 2,235 |
| **Hands** | 21 joints × xyz per hand, both hands, camera frame, metres |
| **Objects** | Up to 8 per frame, position + quaternion |
| **Text** | A short description of each step |
| **Formats** | LeRobot v3.0 ([`dataset/lerobot/`](dataset/lerobot/README.md)) and ROS 2 bags, MCAP ([`dataset/ros2/`](dataset/ros2/README.md)) |

```python
from lerobot.datasets.lerobot_dataset import LeRobotDataset

ds = LeRobotDataset("qpiai/taco-hand-object", root="dataset/lerobot")
frame = ds[0]
print(frame["task"], frame["observation.right_hand_joints"].shape)
```

Tested with LeRobot 0.6.1. Every field is described in [dataset/lerobot/README.md](dataset/lerobot/README.md).

The ROS 2 bags use standard message types only, one bag per episode. Unlike the LeRobot copy, gaps are not filled: a
frame without a measurement has no message. Unpacking and topics are described in
[dataset/ros2/README.md](dataset/ros2/README.md).

<details>
<summary><b>Repository contents</b></summary>
<br>

| Path | Contents |
|---|---|
| `results/summary.json` | All aggregate numbers: coverage, processing performance, metrics, comparison |
| `results/metrics_summary.csv` | Every metric with mean, 95% CI, median and clip count |
| `results/per_clip_metrics.csv` | Every metric for every scored clip |
| `results/published_comparison.csv` | Comparison with published TACO results |
| `results/excluded_clips.json` | Sequences left out of scoring, and why |
| `results/examples.json` | The three examples: scores and file paths |
| `docs/METHODOLOGY.md` | Dataset, inputs, metric definitions, aggregation |
| `docs/images/` | The images in this README |
| `docs/examples/` | The example videos and frames, with object names |
| `docs/example_sources/` | The example videos and frames before object names were added |
| `docs/hand_paths/` | The 3D hand-path videos, footage and 3D view side by side |
| `dataset/lerobot/` | Annotations for all clips as a LeRobot v3 dataset (9,504 episodes) |
| `dataset/ros2/` | The same episodes as ROS 2 bags (MCAP), one bag per episode, in a compressed archive |
| `tools/label_examples.py` | Adds object names to the example videos and frames |
| `tools/render_hand_paths.py`, `tools/hand_path_data.py` | Draw the 3D hand-path videos and the README GIF from the dataset |
| `tools/readme_figures.py` | Draws the banner, example grid and comparison chart in `docs/images/` |

The website that presents these results lives in its own repository.

</details>

<details>
<summary><b>Building locally</b></summary>
<br>

**Labelled examples, 3D hand paths and README images**

```bash
pip install pillow matplotlib opencv-python pandas pyarrow   # and ffmpeg
python3 tools/label_examples.py --intrinsics-zip /path/to/Egocentric_Camera_Parameters.zip
python3 tools/render_hand_paths.py
python3 tools/readme_figures.py
```

The 3D hand-path renderer uses the Poppins font (`~/.fonts/Poppins-Medium.ttf`).

`Egocentric_Camera_Parameters.zip` is part of the TACO release.

</details>

## Scope of this release

This repository contains the benchmark report, results, annotations and documentation. Not included: the TACO videos
(available from the [TACO release](https://taco2024.github.io/)) and QpiAI Pro itself, which is proprietary.

## Frequently asked questions

<details>
<summary><b>What is the TACO benchmark?</b></summary>
<br>

TACO (Liu et al., CVPR 2024) is a dataset of people using tools on objects with both hands, filmed from a first-person
(egocentric) camera and measured with optical motion capture. It is used to test how well a system recovers 3D hand
pose, grasps and held objects from video. It has 2,311 egocentric sequences.

</details>

<details>
<summary><b>How accurate is QpiAI Pro on TACO?</b></summary>
<br>

Across 2,241 scored TACO clips, QpiAI Pro has a PA-MPJPE (finger pose error) of 9.3 mm, a wrist-aligned joint error of
22.2 mm and a camera-space joint error of 47.6 mm. It finds hands in 99.2% of frames, finds 89% of grasps and names
93.7% of objects correctly.

</details>

<details>
<summary><b>Was QpiAI Pro trained on TACO?</b></summary>
<br>

No. QpiAI Pro was not trained or tuned on any TACO data. The published TACO baselines it is compared with were trained
on TACO.

</details>

<details>
<summary><b>How does QpiAI Pro compare with published methods on TACO?</b></summary>
<br>

QpiAI Pro's PA-MPJPE is 9.3 mm without training on TACO. In the TACO paper (Table 2), MobRecon trained on TACO reports
9.03 mm and CMR trained on TACO reports 10.73 mm, on the paper's own test split rather than all clips.

</details>

<details>
<summary><b>How fast is QpiAI Pro?</b></summary>
<br>

All 3.34 hours of processed TACO video took 17.8 hours on one NVIDIA A100 80GB GPU, about 5.32 hours per hour of
video. It is not real time.

</details>

<details>
<summary><b>What data is released, and under what licence?</b></summary>
<br>

Everything is released under CC BY 4.0: summary metrics with 95% confidence intervals, per-clip scores, the comparison
table, the list of excluded clips, and 9,504 annotated episodes as a LeRobot v3.0 dataset and as ROS 2 bags. The TACO
videos themselves are not included.

</details>

## How to cite

The benchmark belongs to the TACO authors. If you use these results, please cite TACO:

```bibtex
@inproceedings{liu2024taco,
  title     = {TACO: Benchmarking Generalizable Bimanual Tool-ACtion-Object Understanding},
  author    = {Liu, Yun and Yang, Haolin and Si, Xu and Liu, Ling and Li, Zipeng and Zhang, Yuxiang and Liu, Yebin and Yi, Li},
  booktitle = {Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)},
  year      = {2024}
}
```

## License

Results, figures and documentation: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Example frames and
videos, including `docs/images/examples.jpg`, `docs/images/hand_paths.gif`, `docs/examples/`, `docs/example_sources/`
and `docs/hand_paths/`, are derived from TACO and remain subject to the TACO dataset's terms. See [LICENSE](LICENSE).
