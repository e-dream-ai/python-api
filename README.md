# infinidream Python API

copyright (c) 2025 e-dream, inc

Python client for the infinidream API. Generate animated videos ("dreams")
with AI from text prompts and images, and create, manage, and playback dreams
and playlists: everything you can do in the infinidream web app, from code.

### installation

```bash
pip install git+https://github.com/e-dream-ai/python-api.git
```

To set up locally to test or run code, follow
[BUILD.md](BUILD.md).

### simple example

Get an API key from your profile on the server, and store it in a .env
file. Then connect as follows:

```python
import os
from dotenv import load_dotenv
from infinidream.client import create_client

load_dotenv()

client = create_client(
    backend_url=os.getenv("BACKEND_URL", "https://api-alpha.infinidream.ai/api/v1"),
    api_key=os.getenv("API_KEY")
)
user = client.get_logged_user()
print(user)
```

### tests and more examples

There's a file to test api client:

```bash
python tests/run.py
```

this file has an example of every API call.

### playlists and keyframes

Add many items to a playlist in one atomic request. The whole batch
succeeds or nothing does, and the backend rejects it outright if any item
is already on the playlist, so filter first:

```python
from infinidream.types.playlist_types import PlaylistItemType

playlist = client.get_playlist(playlist_uuid)
already = {i["dreamItem"]["uuid"] for i in playlist["items"] if i.get("dreamItem")}

added = client.add_items_to_playlist(playlist_uuid, [
    {"type": PlaylistItemType.DREAM, "uuid": uuid}
    for uuid in dream_uuids if uuid not in already
])
```

At most 500 items per call. For a single item `add_item_to_playlist` is
still the simpler choice.

Keyframes can be looked up by name rather than scanned for:

```python
keyframe = client.find_keyframe_by_name("00248=22588")

# or page through matches yourself -- search is a substring match
page = client.get_keyframes(search="00248=", take=100)
print(page["count"], "matches")
```

### AI generation

Generate a dream from a text prompt. The infinidream servers render it on
GPUs and add it to your dreams when it's done:

```python
import json

dream = client.create_dream_from_prompt({
    "name": "ancient forest",
    "prompt": json.dumps({
        "infinidream_algorithm": "wan-t2v",
        "prompt": "A serene morning in an ancient forest, golden sunlight "
                  "filtering through tall pine trees.",
        "size": "1280*720",
        "duration": 5,
    }),
})
print(dream["uuid"], dream["status"])

# later: poll until the status is "processed"
dream = client.get_dream(dream["uuid"])
```

Every algorithm and its parameters are in `tests/gen.py`; see also the
[Quick Start](https://docs.google.com/document/d/1sXfGgogyrDyaOOxCyG6uvkG1l6uTUE2iNdkqVAa-N0Q).

To smoke-test generation, set `DREAM_UUID` (a processed video dream) and `STILL_UUID` (a processed image dream) in your `.env`. See `.env.example`.

```bash
python tests/gen.py --algo ltx-i2v     # single algorithm
python tests/gen.py --all              # smoke test every endpoint
python tests/gen.py --all --timeout 7200
```

Available algorithms: `animatediff`, `deforum`, `wan-t2v`, `wan-i2v`, `wan-i2v-lora`, `ltx-i2v`, `qwen-image`, `z-image-turbo`, `enhance`, `nvidia-uprez`

For batch/playlist workflows see [engines](https://github.com/e-dream-ai/engines).

### deforum frame interpolation and optical flow

Deforum takes these as extra keys in the same prompt JSON. Leave a key out
to keep its default.

Frame interpolation runs after the render and adds in-between frames:

| key | values | effect |
| --- | --- | --- |
| `frame_interpolation_engine` | `None`, `FILM`, `RIFE v4.6` | which model makes the in-between frames; `None` turns it off |
| `frame_interpolation_x_amount` | 2 to 10 | multiplies the frame count and the fps, so the video is as long as before and smoother |
| `frame_interpolation_slow_mo_enabled` | `true`, `false` | divide the fps by the amount below, so the video plays slower and runs longer |
| `frame_interpolation_slow_mo_amount` | 2 to 10 | the divisor for slow motion |

Optical flow runs during the render. The methods are `None`, `RAFT`,
`DIS Medium`, `DIS Fine` and `Farneback`:

| key | values | effect |
| --- | --- | --- |
| `diffusion_cadence` | 1 to 50 | diffuse only every Nth frame; the frames between are warped and blended |
| `optical_flow_cadence` | a method | with a cadence of 2 or more, warp the frames between along the measured motion |
| `cadence_flow_factor_schedule` | a schedule, default `0: (1)` | how strongly that motion is applied |
| `optical_flow_redo_generation` | a method | generate each frame twice, the second time warped along the motion from the previous frame; takes about twice as long |
| `redo_flow_factor_schedule` | a schedule, default `0: (1)` | how strongly that motion is applied |

```python
import json
from infinidream.types.deforum_types import DeforumFrameInterpolation, DeforumOpticalFlow

smooth: DeforumFrameInterpolation = {
    "frame_interpolation_engine": "RIFE v4.6",
    "frame_interpolation_x_amount": 4,
}
flow: DeforumOpticalFlow = {
    "diffusion_cadence": 2,
    "optical_flow_cadence": "RAFT",
}

dream = client.create_dream_from_prompt({
    "name": "fish, 4x smoother",
    "prompt": json.dumps({
        "infinidream_algorithm": "deforum",
        "prompts": {"0": "a fish on a bicycle"},
        "max_frames": 40,
        "fps": 16,
        **smooth,
        **flow,
    }),
})
```

`python tests/gen.py --algo deforum-interpolation` and
`python tests/gen.py --algo deforum-optical-flow` render one example of each.
To compare several settings side by side in one playlist, use
`scripts/run_deforum_batch.py` in engines.

### REST API

This Python client just wraps the servers' REST API. Its documentation
is served by swagger on
[staging](https://e-dream-76c98b08cc5d.herokuapp.com/api/v1/api-docs).

### older code using edream_sdk

This package used to be called `edream_sdk`. `import edream_sdk` and the
old names `create_edream_client` and `EDreamClient` still work, but new code
should use `infinidream`, `create_client` and `InfinidreamClient`.

The pip name changed too. A requirements line naming `edream_sdk` (for
example `#egg=edream_sdk`) now fails to install; change it to
`infinidream @ git+https://github.com/e-dream-ai/python-api.git@main`.
