---
name: cartoon
description: "Turn any photo into a scene from an animated movie where everyone still looks like themselves: 3D animated, anime, claymation, hand-drawn, comic-book, Saturday-morning cartoon, storybook watercolour or paper cutout, with the photo and the cartoon side by side to compare. Use for /cartoon, \"turn this photo into a cartoon\", \"make us animated\", \"animated version of this picture\", \"make me a cartoon\", \"anime version of this photo\"."
argument-hint: "[a photo, and a style: 3d, 2d, anime, clay, comic, toon, storybook or paper]"
---

# /cartoon

Any photo, turned into a frame from an animated movie: the same people, in the same place, doing the
same thing, and everyone still looks like themselves. Then `/animate` makes it move.

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/../short-film/animator.py" cartoon ~/Desktop/beach.jpg --style 3d
```

If that path doesn't work, it's `~/.claude/skills/short-film/animator.py`. Each picture gets its own
folder in `~/Movies/Animation Studio/` (the `FOLDER` line), and the tool remembers it, so `/animate`
and `/voices` pick it up without asking.

## 1. The photo

Ask for what you don't have, in one message:

- **The photo.** Any photo: a selfie, a group shot, the family on the couch, the dog. The clearer the
  faces, the more each person looks like themselves.
- **The style.** `animator.py styles` lists eight: `3d` (a 3D animated feature, the default), `2d`
  (hand-drawn), `anime`, `clay` (claymation), `comic` (comic-book 3D), `toon` (a Saturday-morning
  cartoon), `storybook` (watercolour) and `paper` (paper cutout). Not sure? Show them the list.
- **Who's in it**, left to right (`--who "Maya, Leo"`). The names go into the prompts ("Maya is the
  person on the left"), so `/animate` can say what each one does and who speaks, and onto the credits.
- **The shape.** By default it keeps the photo's shape. `--format 9:16` for Reels, TikTok and
  Shorts, `16:9` for YouTube: the picture is extended to fill the new shape, nobody cropped out.

Before you make it, ask once: **is everyone in the photo OK with being turned into a cartoon?** A
child only with their parent's OK (their own kids are fine), and never a celebrity. `making.md` in the
short-film folder has the rest.

## 2. Make it

Run `cartoon` with the photo, the style and the rest. It makes the folder, saves the photo as
`photos/scene-01.jpg`, and prints the exact prompt (also in `shots.json`, under `stills`).

**With Higgsfield** (its tools include `generate_image` and `media_upload`):

1. Price it: `estimate_image_cost` with the picture's `params` (model `auto`, `use_case`
   `illustration`, the aspect ratio). It's about 1 credit. Ask: **"Make the cartoon? It uploads your photo to
   Higgsfield and costs about 1 credit."** Nothing is uploaded or spent until they say yes.
2. Upload the photo: `media_upload` with the filename, then `curl -X PUT -T photos/scene-01.jpg
   "<upload_url>"` with the content type it gives, then `media_confirm`.
3. `generate_image` with the `params` exactly, and `medias`: the photo with the role
   `image_references`. Then `jobs_wait`, and download it into the folder as `stills/scene-01.png`:
   `curl -fsSL "<image url>" -o stills/scene-01.png`. Keep the job id: `/animate` starts from it.

**Without it** (ChatGPT, Gemini or any image app that takes a photo):

1. Start a new chat, attach the photo, and paste the prompt exactly, in a code block.
2. Save the picture, then run `animator.py add --still 1`. It takes the newest picture in Downloads
   (or give it the file).

## 3. Check it

Run `animator.py check`. It makes `compare-01.jpg`: the photo and the cartoon side by side. Look at
it before you show them:

- everyone from the photo is there, in the same places and poses;
- each face is recognisably that person (face shape, hair, skin tone, any glasses), with nothing
  added they don't have (glasses, a beard, freckles);
- it's clearly the style they picked, with no text, logos or watermarks, no extra fingers.

Show them `compare-01.jpg`. If a face isn't right, say which and offer one redo (ask before spending
again). Another style? Run `cartoon` again with a different `--style`: it makes a new folder, so they
can compare.

The last line is the question: **want to see it move?** That's `/animate`. A whole story starring
them is `/short-film`.
