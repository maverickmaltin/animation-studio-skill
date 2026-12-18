---
name: voices
description: "Add the voices and the sound to an animated scene or short film: a voice for every character that stays the same in every shot, their lines with the mouth moving in sync, a storyteller narrating, sound effects, and a music score written to the story, all mixed together into the finished film. Use for /voices, \"add voices\", \"make them talk\", \"add sound\", \"add music to my cartoon\", \"lip sync\", \"give them voices\"."
argument-hint: "[how each character should sound (optional)]"
---

# /voices

Everything you hear: each character's own voice, the same in every shot, with their mouth matched to
it; a narrator; the sound effects; and a score written to the story, timed to the second. Then it
mixes it all into the finished film.

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/../short-film/animator.py" voice
```

If that path doesn't work, it's `~/.claude/skills/short-film/animator.py`. It works on the film
they're on (`status` says which). `voice` lists every spoken line and narration line, each
character's voice, and what's made so far.

## 1. Who says what

The lines live in `film.json`: `"line"` on a shot (with `"speaker"` when more than one person is in
it) and `"vo"` on any scene for the narrator. Add or change them there with them, then run `script`:
it warns when a line is too long for its shot. Lines of 7 to 10 words land best, said by someone
alone in the shot: long enough to lip-sync (about 2 seconds of talking), short enough to fit.

Ask how each character should sound, unless they've said: it goes in `cast.json` as `"sounds"` ("a
deep, dramatic man's voice", "a fast, squeaky little girl's voice"). Say whose voice it is (a man's, a
woman's, a girl's): the free draft voices go by those words. The narrator comes from the style (`animator.py styles`)
unless `"narrator"` in `film.json` says otherwise.

## 2. A free draft first

`animator.py voice --say` (on a Mac) reads every line with a different free Mac voice for each
character, picked from their `"sounds"`, and the narrator in the style's voice. `"say"` in
`cast.json` picks a character's Mac voice by name (`say -v '?'` lists them). Then `animator.py cut`:
they hear the whole film with the timing, for free. A `TOO LONG` line needs fewer words or a longer
shot. It's a robot draft, saved as `sound/line-03.say.wav`: the real voices come next, and each one
replaces its draft (`shots` and `check` still count a line with only a draft as not made).

## 3. The real voices

**With Higgsfield** (its tools include `list_voices` and `generate_audio`):

1. Run `list_voices` and pick a voice for each character that fits their `"sounds"`, a different
   voice each, and a storyteller for the narrator. Play the previews if there are any, and let them
   choose if they care. Never use a voice the user saved of themselves or of anyone else for a
   character, unless it's their own voice for their own character and they ask for it.
2. Put each pick in `cast.json` (`"voice": "<its name>"`, `"voice_id": "<id>"`) and the narrator's in
   `film.json` (`"narrator_voice"`, `"narrator_voice_id"`). Run `animator.py shots`: every line in
   `shots.json` (`lines` and `narration`) now carries its voice.
3. Price it: `estimate_audio_cost` for a line (model `elevenlabs_v4`, the line as the prompt, its
   `dialogue`). About a quarter of a credit a line (December 2026). Ask before making them.
4. `generate_audio` (or `generate_audio_batch`) with each line's `params`, and download each as its
   `save_as`: `curl -fsSL "<audio url>" -o sound/line-03.mp3`.

**Their own voices** (the best free option): each person records their own lines as voice memos,
one file a line, and `animator.py add memo.m4a --line 3` (or `--vo 1` for narration) brings each one
in.

## 4. The lip-sync

A clip that talks (`"talks"` in `shots.json`) has the character saying the line in a voice Seedance
picks, so it can change from shot to shot. The lip-sync matches the mouth to the character's own
line instead. It works on a shot with the speaker alone in it: given a group shot, Intone rebuilt
the shot around the speaker and dropped everyone else (December 2026), so a line in a group shot
plays like a dub, and `shots` lists a lip-sync only for the solo shots.

For each one, once its clip and its line are made, run `animator.py shots` again: it makes
`sound/line-03-sync.mp3`, the line with silence before it, so the words land where they fall in the
shot (`lipsync` in `shots.json`).

1. Upload both files with `media_upload`, `curl -X PUT` and `media_confirm`: the clip
   (`scenes/scene-03.mp4`) and the timed line (`sound/line-03-sync.mp3`). The clip has to be
   uploaded: its job id doesn't work here.
2. Price it: `estimate_video_cost` with model `intone`, its `params`, the clip as `video` and the
   timed line as `audio_references`. It costs what the clip did: 12 credits for a 4 second clip at
   480p (December 2026). Ask.
3. `generate_video` with the same, `jobs_wait`, and download it as its `save_as`:
   `scenes/scene-03-talk.mp4`.
4. Watch it before you use it: Intone can say part of the line a little later, or in a slightly
   different tone. Not right? Delete it, and the line plays over the first clip like a dub.

A line needs about 2 seconds of talking (7 words or more) to lip-sync: Intone turns a shorter one
down ("The voice has no speech"), at no cost, and `shots` marks it `too_short`. A short line still
plays, like a dub. That works best when the speaker is seen from behind or far away.

The cut uses the lip-synced clip in place of the first one, with the character's own voice. It
stops a second or so after the last word, and the rest of the shot comes from the first clip. With a
line made but no lip-sync, the line plays over the clip like a dub (the clip's own sound is off for
that shot). With no line made, the clip's own sound plays, with Seedance's voice.

## 5. The sound effects

Every clip comes with its own sound, made by Seedance for what happens on screen: the cut keeps it at
70% (`"scene_sound"` in `film.json`, or `"sound"` from 0 to 1 on one shot). For one extra effect on a
shot, write it as `"sfx"` ("a big whoosh and a spray of sand") and `"sfx_at"` (the second it lands).
With Higgsfield: `search_sound_effects` for it, and `download_sound_effect` for the one they like (ask
first: it uses their sound-effect downloads), saved as `sound/sfx-04.mp3`. Or any free sound-effects
library: `animator.py add whoosh.wav --sfx 4`.

## 6. The music

`shots.json` has the brief under `music`: a score written to this film, with its timestamps (the
title, the big moment, the ending). With Higgsfield: `estimate_audio_cost`, then `generate_audio`
with its `params` (model `elevenlabs_music_v2_5`, instrumental), about 9 credits a minute (December
2026). Download it as `sound/music.mp3`. Or a track they have the rights to: `"music":
"~/Music/track.mp3"` in `film.json` and `"music_by"` to credit it. A song they don't own can get the
film muted or taken down.

## 7. The mix

`animator.py check`, then `animator.py cut`. The cut sets every sound to the right level: the voices
on top, the clip sounds under them, the music lowered under every line and dropping out on a
`"hush"`, the whole film at streaming loudness. To move a sound: `"line_at"`, `"vo_at"` and
`"sfx_at"` on a scene (seconds into it), `"music_volume"` and `"music_from"` for the music. Open
`film.mp4` with the `OPEN IT` line and listen to it before you show them.

The last line is the question: **how does it sound: want any voice changed?**
