# Making the film

`animator.py shots` writes `shots.json` in the film folder: every character design, picture, clip,
voice line, lip-sync and song the film needs, each with its exact prompt, settings and file name.
This is how to turn them into the real thing, with Higgsfield or without it, and how to check them.

## Whose faces

- **Only people who said yes.** Everyone whose face goes in has agreed to be in it. If it isn't clear,
  ask once: "Is everyone in these photos OK with being in it?" Anyone who isn't comes out of
  `cast.json` and the story, and a photo shot with them in it gets cropped or swapped.
- **Children only with their parent's OK.** Their own kids are fine. With a child in it, the story
  stays gentle: no peril, nothing scary, nobody getting hurt, even as a joke.
- **Never a celebrity** or public figure, and nobody who didn't say yes.
- **Nothing that could pass as real.** It's animation: keep it obviously a cartoon, with no real
  brands or logos, and no one shown doing something that could embarrass them if it got out of the
  group chat. PG: slapstick and adventure, no gore, nothing hateful.
- **"Made with AI" stays on.** The end card carries it. Don't take it off.

## Photos that work

One clear face per photo: front-on or a little turned, eyes open, in good light, no sunglasses, no
heavy filter, ideally 1000 pixels or more on the short side (`cast` warns under 512). A second photo from a slight angle and a
full-length one make the character more exact: up to 3 a person, in `"photos"` in `cast.json`. A
group photo works for a person if `"spot"` says which one they are ("on the left, in the red cap").

A photo shot (`"photo"` on a shot) uses the whole photo as the scene: any photo works, the busier the
better, and people in it need no photo of their own.

## With Higgsfield

Use this when the Higgsfield connector is connected (its tools include `generate_image`,
`generate_video`, `generate_audio`, `media_upload` and `estimate_video_cost`). Make everything in this
order: the characters first, because they're cheap and every shot is drawn from them; then the
pictures; then the clips, which start from the pictures; then the voices, the lip-sync and the music.

1. **Check the models.** Run `models_explore` with action `get` for `seedance_2_5` and `intone` (type
   video), `auto` (type image), and `elevenlabs_v4` and `elevenlabs_music_v2_5` (type audio), to
   confirm the modes, durations and media roles below. Seedance 2.5 is the video model: it starts
   from a picture, keeps characters on model from reference images, and makes the sound in the same
   clip. Intone matches a drawn character's mouth to a voice line.
2. **Price it, then ask.** Run the estimates for what `shots.json` lists:
   - `estimate_image_cost` for the characters and the pictures (model `auto`, with each one's
     `use_case`; price one of each and multiply);
   - `estimate_video_cost` for each clip with its own `params` (Seedance 2.5, `omni_reference`, its
     duration, resolution and aspect ratio). Clips with the same length cost the same;
   - `estimate_audio_cost` for a voice line (model `elevenlabs_v4`, the line as the prompt, its
     `dialogue`) and the music (its `params`).

   A lip-sync (`lipsync`, only for a shot with the speaker alone in it) costs what its clip does:
   count it in, at the clip's price. It can only be estimated once its clip and line exist. Add it
   all up and ask once: **"Make the whole film with Higgsfield? It uploads the photos to Higgsfield
   and costs about X credits."** Say what a cheaper draft costs too: `"resolution": "480p"` in
   `film.json` is less than half the price. Nothing is uploaded or spent until they say yes. If
   Higgsfield asks which balance to pay from, ask them that too.
3. **Upload the photos, once.** For each file in `photos/`, run `media_upload` with the filename,
   then `curl -X PUT -T photos/maya-1.jpg "<upload_url>"` with the content type it gives, then
   `media_confirm`. Write the ids into `photos/higgsfield.json` (`{"maya-1.jpg": "<id>"}`) so a later
   chat doesn't upload them again. Do the same for every other file you send later (a character, a
   picture, a clip, a line), into a `higgsfield.json` in its folder.
4. **The characters.** For each item in `characters` with `"needed": true`, call `generate_image` with
   its `params` exactly, and `medias`: the photos in its `refs`, in that order, each with the role
   `image_references`. Several at once: `generate_image_batch`, then `jobs_wait`. Download each as its
   `save_as`: `curl -fsSL "<image url>" -o characters/maya.png`. Show them all together: each one has
   to be clearly the person, in the style. Ask before spending on a redo.
5. **The pictures.** Run `animator.py shots` again: now each picture's `refs` are the characters
   instead of the photos. For each item in `stills`, call `generate_image` with its `params` and its
   `refs` as `image_references`, in that order (the prompt names them by number: "the character in
   reference image 2"). Download each as its `save_as` (`stills/scene-03.png`). Keep each picture's
   job id: the clip starts from it.
6. **Check every picture.** Run `animator.py check`: it makes `compare-01.jpg` (the photo and the
   cartoon side by side) for each photo shot, and `contact.jpg`. Look at each picture:
   - every character is on model: the same face, hair and colours as their design;
   - the right people, the right number of them, the action and the place the shot asks for;
   - no text, captions, logos or watermarks, no extra fingers or melted faces.

   Show them and say which ones you'd redo. Ask before spending on a redo.
7. **The clips.** For each item in `clips`, call `generate_video` with its `params` exactly (model
   `seedance_2_5`, `mode` `omni_reference`, duration, resolution, aspect ratio, `generate_audio` true,
   the prompt), and `medias`:
   - its picture as `start_image` (the picture's job id works as the value, or upload the file);
   - the characters in its `refs` as `image_references`, in that order.

   Several at once: `generate_video_batch` (up to 12), then `jobs_wait`. Download each as its
   `save_as`: `curl -fsSL "<video url>" -o scenes/scene-03.mp4`. A clip that `"talks"` has the
   character say their line in the clip's own sound, in a voice Seedance picks.
8. **Check the clips.** Run `animator.py check`. It reads every clip (length, shape, sound) and remakes
   `contact.jpg`. Watch the ones that matter most. Redo a clip when a character drifts off model, the
   action doesn't happen, or there's text on screen. Ask before each redo.
9. **The voices** (`lines` and `narration`). Run `list_voices` and pick a voice for each character
   that matches their `"sounds"`, a different one each (play the previews if there are any), and a
   storyteller for the narrator. Never use a voice the user saved of themselves or anyone else for a
   character, unless it's their own voice for their own character and they asked for it. Put each
   pick in `cast.json` (`"voice": "<its name>"`, `"voice_id": "<id>"`) and the narrator's in
   `film.json` (`"narrator_voice"`, `"narrator_voice_id"`), then run `shots` again so every line's
   params carry its voice. `generate_audio` (or `generate_audio_batch`) with each line's `params`,
   and download each as its `save_as`: `sound/line-03.mp3`, `sound/vo-01.mp3`.
10. **The lip-sync** (`lipsync`: the shots with the speaker alone in them). Once a shot's clip and
    line are made, run `animator.py shots` again: it makes the timed line,
    `sound/line-03-sync.mp3`. Upload the clip and the timed line (a clip's job id doesn't work
    here), check the price with `estimate_video_cost` (model `intone`, its `params`, the clip as
    `video`, the timed line as `audio_references`), then `generate_video` with the same, and
    download it as its `save_as`: `scenes/scene-03-talk.mp4`. It's the same clip with the mouth
    moving to the character's own voice, and the cut uses it in place of the clip. Watch it first:
    Intone can say part of a line a little later or differently. A line with under 2 seconds of
    talking can't be lip-synced (`too_short`; a refused job costs nothing). Skipped, or in a group
    shot, the line plays over the clip like a dub.
11. **The music** (`music`). `generate_audio` with its `params` (model `elevenlabs_music_v2_5`, the
    brief as the prompt, its `duration` and `force_instrumental` true). Download it as
    `sound/music.mp3`. The brief has the timestamps: the title, the big moment and the ending.

Then `animator.py check` once more, and `animator.py cut`.

### What it costs (December 2026)

Always run the estimates: prices change. As a guide, on Higgsfield in December 2026:

- a character design or a picture: about 1 credit;
- Seedance 2.5 video: about 7 credits a second at 720p (a 5-second clip is about 35), about 3 a
  second at 480p, about 16 a second at 1080p;
- a voice line: about a quarter of a credit; the music: about 9 credits a minute;
- a lip-sync: what its clip costs (a 4-second one is about 28 at 720p, 12 at 480p).

A 40-second film with 7 shots (about 30 seconds of video) and 2 lip-syncs comes to about 280
credits at 720p, or about 130 at 480p.

## Without Higgsfield

Every step works with other apps, or for free. Hand them plain steps, one thing at a time, and save
everything into the film folder with the file names in `shots.json`. `animator.py add` brings a file
in: with no file named, it takes the newest one in Downloads (or on the Desktop) and says which.

**The characters and the pictures** (ChatGPT, Gemini or any image app that takes reference images):

1. Start a new chat.
2. Attach the images the item lists in `refs`, in order: name each file and its folder in plain
   words ("1: maya-1.jpg in Movies/Animation Studio/the-last-scoop/photos").
3. Paste its `prompt` exactly, in a code block, and send.
4. Save the picture, then `animator.py add --character maya` or `animator.py add --still 3`.

**The clips** (any AI video app that starts from a picture: image-to-video). Many video apps give
some free clips, often with a watermark: check their current offer.

1. Upload the picture as the first frame (some apps call it the start image or keyframe).
2. Add the character designs as references, if the app takes them.
3. Paste the clip's `prompt`, set the length to at least its `duration` and the shape to the film's
   (16:9 or 9:16), and make it.
4. Save it, then `animator.py add --clip 3`.

**Or use real footage.** Any clip from a phone works as a shot: `"clip": "~/Desktop/jump.mov"` on
the shot in `film.json`, and `"from": 2.5` starts it 2.5 seconds in.

**No clips at all yet?** `animator.py cut` still makes `film-preview.mp4`: the pictures (or the photo)
moving slowly where there's no clip, and a card where there's neither. It's a free way to check the
story and the timing before anything gets made.

**The voices:** the best free option is the people in it recording their own lines as voice memos,
one file a line: `animator.py add memo.m4a --line 3`. Or `animator.py voice --say` on a Mac: a free
draft with a different Mac voice for each character (`sound/line-03.say.wav`). It sounds robotic,
but it's free and it's good for the timing. A draft plays in the cut until a real voice replaces it,
and `shots` still lists its line to make.

**The music:** a track they have the rights to use (their own, a music library they pay for, or a
free library such as YouTube's): `"music": "~/Music/track.mp3"` in `film.json`, and `"music_by"` to
credit the artist. Or the brief with any AI music app, then `animator.py add --music`.

When everything's back, check it the same way as above. If they'd like it done right here next time,
point them to the Higgsfield part of the README.

## What to tell them

It's AI: a character can drift a little from shot to shot, and that's normal. Redo the one shot
that's off instead of the whole film. Real people's faces are in it, so show it to everyone in it
before anyone posts it, and take out anyone who wants out (remove them from `cast.json` and
`film.json`, and cut it again).
