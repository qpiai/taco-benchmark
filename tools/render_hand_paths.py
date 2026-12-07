"""Render the 3D hand-path videos: the labelled example footage on the left, and on the right a 3D view
of both hands, the route each hand lays down, and the named objects.

Reads the labelled example videos from docs/examples/ and the hands, objects and steps from the
released LeRobot dataset. Writes, for each example clip in results/examples.json:
  docs/hand_paths/<clip>.mp4   footage and 3D view side by side, 1920 x 540
and docs/images/hand_paths.gif, a smaller copy of the middle example for the README.

Positions are head-relative: they are in the head-mounted camera's frame, so a route also
shows how the head moved. Needs numpy, pandas, pyarrow, opencv-python, Pillow and ffmpeg.
Run from the repository root:  python3 tools/render_hand_paths.py
"""
import json
import math
import subprocess
import tempfile
import textwrap
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from hand_path_data import VIDEO_FPS, clip_timeline, load_dataset

ROOT = Path(__file__).resolve().parent.parent
FOOTAGE = ROOT / "docs" / "examples"
OUTPUT = ROOT / "docs" / "hand_paths"
README_GIF = ROOT / "docs" / "images" / "hand_paths.gif"

# The 3D panel is drawn at twice its final size and scaled down, which smooths every line.
PANEL_WIDTH = 960
PANEL_HEIGHT = 540
SUPERSAMPLE = 2
WIDTH = PANEL_WIDTH * SUPERSAMPLE
HEIGHT = PANEL_HEIGHT * SUPERSAMPLE

# Colours from the website palette, on a dark panel.
BACKGROUND = (17, 16, 22)
LEFT_HAND = (242, 240, 247)
RIGHT_HAND = (150, 112, 255)
ACCENT = (124, 77, 255)
TEXT = (242, 240, 247)
MUTED_TEXT = (150, 146, 160)
FLOOR_DOT = (92, 88, 104)
TAG_BACKGROUND = (34, 32, 44, 230)

# Poppins is not bundled; install it in ~/.fonts (https://fonts.google.com/specimen/Poppins).
FONT_PATH = Path.home() / ".fonts" / "Poppins-Medium.ttf"

# Joint numbers in the 21-joint hand layout: wrist, then four joints per finger.
WRIST = 0
FINGERS = [[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16], [17, 18, 19, 20]]
PALM = [0, 5, 9, 13, 17]

# The virtual camera looks forward and down at the hands from just behind and above the wearer,
# and swings slowly left and right so the view reads as 3D.
CAMERA_DISTANCE_M = 0.9
CAMERA_ELEVATION_DEG = 32
ORBIT_SWING_DEG = 24
ORBIT_PERIOD_S = 10


def font(size):
    """Poppins at a size given in final (not supersampled) pixels."""
    return ImageFont.truetype(str(FONT_PATH), size * SUPERSAMPLE)


# How far the head-mounted camera looks down at the table. Estimating it per clip from the hands
# proved unreliable (off by up to 36 degrees), so one typical value is used: on the example clips
# the true tilt is 54 to 73 degrees, so the drawn table is off by at most about 13 degrees.
CAMERA_TILT_DEG = 60


class TableFrame:
    """A frame lying on the table: x right, y away from the wearer, z straight up from the table.

    The head-mounted camera looks down at the table, so the camera's own "down" is not the
    table's. The head is taken to look down by CAMERA_TILT_DEG, without rolling sideways.
    """

    def __init__(self, points):
        tilt = math.radians(CAMERA_TILT_DEG)
        up = np.array([0.0, -math.cos(tilt), -math.sin(tilt)])
        camera_forward = np.array([0.0, 0.0, 1.0])
        forward = camera_forward - (camera_forward @ up) * up
        forward = forward / np.linalg.norm(forward)
        self.up = up
        self.forward = forward
        self.right = np.cross(forward, up)
        self.origin = points.mean(axis=0)

    def convert(self, point):
        """Camera-frame point to table-frame (x right, y forward, z up)."""
        offset = point - self.origin
        return np.array([offset @ self.right, offset @ self.forward, offset @ self.up])


# Set once per clip by scene_layout(); every drawing function converts points through it.
TABLE = None


def to_world(point):
    """Camera-frame point to the table frame of the clip being drawn."""
    return TABLE.convert(point)


def palm_centre(hand):
    """Middle of the palm: the mean of the wrist and the four knuckles at the base of the fingers."""
    return hand[PALM].mean(axis=0)


class OrbitCamera:
    """A perspective camera circling a target point. project() turns world points into panel pixels."""

    def __init__(self, target, focal_px):
        self.target = target
        self.focal_px = focal_px
        self.set_angle(0.0)

    def set_angle(self, azimuth_deg):
        """Point the camera from the given swing angle; 0 looks straight ahead, like the wearer."""
        azimuth = math.radians(azimuth_deg)
        elevation = math.radians(CAMERA_ELEVATION_DEG)
        forward = np.array([math.sin(azimuth) * math.cos(elevation),
                            math.cos(azimuth) * math.cos(elevation),
                            -math.sin(elevation)])
        right = np.cross(forward, np.array([0.0, 0.0, 1.0]))
        right = right / np.linalg.norm(right)
        self.forward = forward
        self.right = right
        self.up = np.cross(right, forward)
        self.position = self.target - forward * CAMERA_DISTANCE_M

    def project(self, world_point):
        """Return (x, y) panel pixels for a world point, or None if it is behind the camera."""
        offset = world_point - self.position
        depth = offset @ self.forward
        if depth < 0.05:
            return None
        x = WIDTH / 2 + self.focal_px * (offset @ self.right) / depth
        y = HEIGHT / 2 - self.focal_px * (offset @ self.up) / depth
        return (x, y)


def scene_layout(records):
    """Work out the camera target, the floor height and the zoom that fits every hand point.

    Returns (camera, floor_height).
    """
    global TABLE
    raw_points = []
    for record in records:
        for hand in [record["left_hand"], record["right_hand"]]:
            if hand is not None:
                raw_points.append(palm_centre(hand))
        for _, position in record["objects"]:
            raw_points.append(position)
    TABLE = TableFrame(np.array(raw_points))

    points = []
    for record in records:
        for hand in [record["left_hand"], record["right_hand"]]:
            if hand is not None:
                for joint in hand:
                    points.append(to_world(joint))
    points = np.array(points)

    target = np.median(points, axis=0)
    # The floor is the table top: a little below the lowest joint of the whole clip.
    floor_height = points[:, 2].min() - 0.01

    # Zoom so the widest pose of the clip fills about 84% of the panel.
    camera = OrbitCamera(target, focal_px=1.0)
    widest = 0.0
    for point in points:
        pixel = camera.project(point)
        if pixel is not None:
            widest = max(widest, abs(pixel[0] - WIDTH / 2) / WIDTH, abs(pixel[1] - HEIGHT / 2) / HEIGHT)
    camera.focal_px = 0.42 / widest
    return camera, floor_height


def draw_floor(layer, camera, floor_height):
    """Dotted floor grid, 5 cm apart, fading out towards its edges."""
    draw = ImageDraw.Draw(layer)
    centre_x = camera.target[0]
    centre_y = camera.target[1]
    for step_x in range(-10, 11):
        for step_y in range(-8, 11):
            world = np.array([centre_x + step_x * 0.05, centre_y + step_y * 0.05, floor_height])
            pixel = camera.project(world)
            if pixel is None:
                continue
            distance = math.hypot(step_x / 10, step_y / 10)
            alpha = int(150 * max(0.0, 1.0 - distance))
            radius = 1.6 * SUPERSAMPLE
            draw.ellipse((pixel[0] - radius, pixel[1] - radius, pixel[0] + radius, pixel[1] + radius),
                         fill=FLOOR_DOT + (alpha,))


def project_route(camera, route):
    """Project a list of world points.

    Returns a list of pixel runs. A missing point (hand not seen) ends a run, so the line breaks there.
    """
    runs = [[]]
    for point in route:
        if point is None:
            runs.append([])
            continue
        pixel = camera.project(point)
        if pixel is None:
            runs.append([])
            continue
        runs[-1].append(pixel)
    return [run for run in runs if len(run) >= 2]


def draw_route(layer, camera, route, colour, bright):
    """One hand's route as a line in the air: glowing for the current step, faint for earlier steps."""
    draw = ImageDraw.Draw(layer)
    for run in project_route(camera, route):
        if bright:
            draw.line(run, fill=colour + (60,), width=12 * SUPERSAMPLE, joint="curve")
            draw.line(run, fill=colour + (255,), width=3 * SUPERSAMPLE, joint="curve")
        else:
            draw.line(run, fill=colour + (70,), width=2 * SUPERSAMPLE, joint="curve")


def draw_hand(layer, camera, hand, colour):
    """The hand right now: a see-through palm, the finger bones and a ring at the palm centre."""
    draw = ImageDraw.Draw(layer)
    pixels = []
    for joint in hand:
        pixels.append(camera.project(to_world(joint)))
    if None in pixels:
        return

    palm_outline = []
    for joint_number in PALM:
        palm_outline.append(pixels[joint_number])
    draw.polygon(palm_outline, fill=colour + (45,))

    for finger in FINGERS:
        chain = [pixels[WRIST]]
        for joint_number in finger:
            chain.append(pixels[joint_number])
        draw.line(chain, fill=colour + (230,), width=2 * SUPERSAMPLE, joint="curve")
    for pixel in pixels:
        radius = 2.2 * SUPERSAMPLE
        draw.ellipse((pixel[0] - radius, pixel[1] - radius, pixel[0] + radius, pixel[1] + radius),
                     fill=colour + (255,))

    centre = camera.project(to_world(palm_centre(hand)))
    radius = 7 * SUPERSAMPLE
    draw.ellipse((centre[0] - radius, centre[1] - radius, centre[0] + radius, centre[1] + radius),
                 outline=colour + (255,), width=2 * SUPERSAMPLE)


def draw_objects(layer, camera, objects):
    """A dot and a name tag for each tracked object, in the same style as the footage tags."""
    draw = ImageDraw.Draw(layer)
    tag_font = font(13)
    for name, position in sorted(objects, key=object_name):
        pixel = camera.project(to_world(position))
        if pixel is None:
            continue
        radius = 5 * SUPERSAMPLE
        draw.ellipse((pixel[0] - radius, pixel[1] - radius, pixel[0] + radius, pixel[1] + radius),
                     fill=ACCENT + (255,), outline=(255, 255, 255, 255), width=SUPERSAMPLE)
        text_width = draw.textlength(name, font=tag_font)
        tag_height = 26 * SUPERSAMPLE
        left = pixel[0] + 12 * SUPERSAMPLE
        top = pixel[1] - tag_height / 2
        draw.rounded_rectangle((left, top, left + text_width + 24 * SUPERSAMPLE, top + tag_height),
                               radius=tag_height // 2, fill=TAG_BACKGROUND)
        draw.text((left + 12 * SUPERSAMPLE, top + 4 * SUPERSAMPLE), name, font=tag_font, fill=TEXT + (255,))


def object_name(item):
    """Sort key: the name of a (name, position) object."""
    return item[0]


def draw_text(layer, record, camera):
    """Step number and description, the hand key, and a 10 cm scale bar."""
    draw = ImageDraw.Draw(layer)
    margin = 28 * SUPERSAMPLE

    step_label = f"STEP {record['step']} OF {record['step_count']}"
    draw.text((margin, HEIGHT - 86 * SUPERSAMPLE), step_label, font=font(12), fill=ACCENT + (255,))
    lines = textwrap.wrap(record["step_text"][:1].upper() + record["step_text"][1:], width=58)
    for line_number, line in enumerate(lines[:2]):
        draw.text((margin, HEIGHT - (64 - 22 * line_number) * SUPERSAMPLE), line, font=font(16), fill=TEXT + (255,))

    key_font = font(12)
    for row, (label, colour) in enumerate([("Left hand", LEFT_HAND), ("Right hand", RIGHT_HAND)]):
        top = margin + row * 22 * SUPERSAMPLE
        left = WIDTH - 130 * SUPERSAMPLE
        radius = 4 * SUPERSAMPLE
        draw.ellipse((left, top + 6 * SUPERSAMPLE - radius, left + 2 * radius, top + 6 * SUPERSAMPLE + radius),
                     fill=colour + (255,))
        draw.text((left + 16 * SUPERSAMPLE, top - 2 * SUPERSAMPLE), label, font=key_font, fill=MUTED_TEXT + (255,))

    # 10 cm at the depth of the scene centre.
    bar_length = camera.focal_px * 0.10 / CAMERA_DISTANCE_M
    right = WIDTH - margin
    bottom = HEIGHT - 40 * SUPERSAMPLE
    draw.line((right - bar_length, bottom, right, bottom), fill=MUTED_TEXT + (255,), width=SUPERSAMPLE)
    for end in [right - bar_length, right]:
        draw.line((end, bottom - 5 * SUPERSAMPLE, end, bottom + 5 * SUPERSAMPLE), fill=MUTED_TEXT + (255,),
                  width=SUPERSAMPLE)
    draw.text((right - bar_length / 2 - 18 * SUPERSAMPLE, bottom - 24 * SUPERSAMPLE), "10 cm", font=font(11),
              fill=MUTED_TEXT + (255,))


def hand_routes(records, upto_index, which_hand):
    """The palm-centre route of one hand from the clip's start up to a frame, split by step.

    Returns (earlier_steps_route, current_step_route), each a list of world points or None gaps.
    """
    current_step = records[upto_index]["step"]
    earlier = []
    current = []
    for index in range(upto_index + 1):
        record = records[index]
        hand = record[which_hand]
        point = None
        if hand is not None:
            point = to_world(palm_centre(hand))
        if record["step"] == current_step:
            current.append(point)
        else:
            earlier.append(point)
    # Join the earlier route to the current one, so the line does not break at a step change.
    if earlier and current and current[0] is not None:
        earlier.append(current[0])
    return earlier, current


def render_panel(records, index, camera, floor_height):
    """Draw the 3D panel for one video frame and return it at final size."""
    seconds = index / VIDEO_FPS
    camera.set_angle(ORBIT_SWING_DEG * math.sin(2 * math.pi * seconds / ORBIT_PERIOD_S))

    panel = Image.new("RGBA", (WIDTH, HEIGHT), BACKGROUND + (255,))
    layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw_floor(layer, camera, floor_height)
    panel = Image.alpha_composite(panel, layer)

    record = records[index]
    for which_hand, colour in [("left_hand", LEFT_HAND), ("right_hand", RIGHT_HAND)]:
        earlier, current = hand_routes(records, index, which_hand)
        layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
        draw_route(layer, camera, earlier, colour, bright=False)
        draw_route(layer, camera, current, colour, bright=True)
        if record[which_hand] is not None:
            draw_hand(layer, camera, record[which_hand], colour)
        panel = Image.alpha_composite(panel, layer)

    layer = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw_objects(layer, camera, record["objects"])
    draw_text(layer, record, camera)
    panel = Image.alpha_composite(panel, layer)
    return panel.convert("RGB").resize((PANEL_WIDTH, PANEL_HEIGHT), Image.LANCZOS)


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
                   "-crf", "22", "-movflags", "+faststart", str(path)]
        subprocess.run(command, check=True)


def write_gif(images, path, width):
    """Save frames as a looping GIF scaled to the given width."""
    small = []
    for image in images:
        height = round(image.height * width / image.width)
        small.append(image.resize((width, height), Image.LANCZOS).quantize(colors=128, method=Image.MEDIANCUT))
    small[0].save(path, save_all=True, append_images=small[1:], duration=1000 // VIDEO_FPS, loop=0, optimize=True)


def render_clip(clip, episodes, frames):
    """Render one clip's side-by-side video and return its frames."""
    footage = read_video(FOOTAGE / f"{clip}.mp4")
    records = clip_timeline(clip, episodes, frames, len(footage))
    camera, floor_height = scene_layout(records)

    combined = []
    for index, footage_frame in enumerate(footage):
        panel = render_panel(records, index, camera, floor_height)
        frame = Image.new("RGB", (PANEL_WIDTH * 2, PANEL_HEIGHT))
        frame.paste(footage_frame.resize((PANEL_WIDTH, PANEL_HEIGHT)), (0, 0))
        frame.paste(panel, (PANEL_WIDTH, 0))
        combined.append(frame)
    write_video(combined, OUTPUT / f"{clip}.mp4")
    print(f"{clip}: {len(combined)} frames")
    return combined


def main():
    """Render every example clip, then the README GIF from the middle example."""
    OUTPUT.mkdir(parents=True, exist_ok=True)
    examples = json.loads((ROOT / "results" / "examples.json").read_text())
    episodes, frames = load_dataset()

    rendered = []
    for example in examples:
        rendered.append(render_clip(example["clip"], episodes, frames))

    middle = rendered[len(rendered) // 2]
    write_gif(middle, README_GIF, width=1000)
    print(f"Wrote {README_GIF} ({README_GIF.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
