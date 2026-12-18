---
name: animate
description: "Make an animated scene move: it turns the cartoon from /cartoon, or any drawing or animated still, into a moving clip like a shot from an animated movie, with everyone in character, the camera moving and the scene's own sound, then saves it as a video. Use for /animate, \"make it move\", \"animate this\", \"bring this cartoon to life\", \"turn this picture into a video\", \"animate my drawing\"."
argument-hint: "[what happens in the scene (the last /cartoon by default)]"
---

# /animate

The cartoon picture, moving: everyone comes to life, does what the scene says, and the camera moves
like an animated film, with the sound of the scene. Seedance 2.5 does the animation.

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/../short-film/animator.py" status
```

If that path doesn't work, it's `~/.claude/skills/short-film/animator.py`. It's on the last picture
made with `/cartoon` (`status` says which). For a short film, each shot gets animated the same way:
`/short-film` sends you here once the pictures are made.

## 1. What moves

- **A picture from `/cartoon`**: already set up. Run `status` to see it.
- **A drawing, or a picture that's already animated** (theirs, or from another app): `animator.py
  cartoon drawing.png --as-is --style toon` uses it as the scene just as it is.
- **What happens**: ask, in one sentence. One clear action works best ("they burst out laughing and
  the dog jumps up"). Put it as `"action"` on the shot in `film.json`, and `"camera"` for a camera
  move ("a slow push-in"). A picture from `/cartoon` with no action just comes to life: everyone
  smiles, blinks and breathes, hair and clothes stir, and the camera drifts slowly in. A drawing
  needs an action.
- **How long**: `"seconds"` on the shot, 5 by default (3 to 10 works best).
- **Someone talks?** `"line"` on the shot, 7 to 10 words, and `"speaker"` when more than one
  person is in it. Seedance says it in the clip; `/voices` gives them a voice that stays the same,
  with their mouth matched to it when they're alone in the shot (in a group shot the line plays
  like a dub).

Real people in it? Ask once that everyone's OK with being animated (a child only with their
parent's OK), unless they already said so for `/cartoon`.

Then run `animator.py shots`: the clip's prompt is in `shots.json`, under `clips`.

## 2. Make it

**With Higgsfield** (its tools include `generate_video` and `estimate_video_cost`):

1. Check the model: `models_explore` with action `get` for `seedance_2_5` (type video).
2. Price it: `estimate_video_cost` with the clip's `params` (Seedance 2.5, `omni_reference`, its
   duration, resolution and aspect ratio). As a guide (December 2026): about 7 credits a second at
   720p, so a 5-second clip is about 35; about 3 a second at 480p (`"resolution": "480p"` in
   `film.json`). Ask: **"Animate it on Higgsfield? It's about X credits."** Nothing is uploaded or spent until
   they say yes.
3. `generate_video` with the `params` exactly, and `medias`: the picture as `start_image` (the job id
   from `/cartoon`, or upload `stills/scene-01.png` with `media_upload`, `curl -X PUT` and
   `media_confirm`), and any characters in its `refs` as `image_references`, in order.
4. `jobs_wait`, then download it into the folder as its `save_as`:
   `curl -fsSL "<video url>" -o scenes/scene-01.mp4`.

**Without it**: any AI video app that starts from a picture (image-to-video). Many video apps give
some free clips, often with a watermark: check their current offer.

1. Upload the picture (`stills/scene-01.png`) as the first frame.
2. Paste the clip's `prompt`, set the length to its `duration` and the shape to the picture's.
3. Save it, then run `animator.py add --clip 1`. It takes the newest video in Downloads (or give it
   the file).

## 3. Check it and save it

Run `animator.py check`: it reads the clip (its length, shape and sound) and makes `contact.jpg`.
Watch the clip itself. Redo it (ask first) if a face changes into someone else, the action doesn't
happen, or there's text on screen.

Then `animator.py cut` makes `film.mp4`: the clip at the right size, with its sound levelled for
phones. Open it with the `OPEN IT` line and show them.

The last line is the question: **want voices and music on it (`/voices`), or a whole story starring
them (`/short-film`)?**
