---
name: short-film
description: "Turn a few photos and one sentence into a full animated short film starring the people in them: a real story with a beginning, a middle and an end, every shot drawn in the style they pick (3D animated, anime, claymation, hand-drawn and more), everyone still looking like themselves, moving, with voices, sound and a score, cut together with a title and credits. Use for /short-film, \"make an animated short\", \"turn us into an animated movie\", \"animated film starring my friends\", \"make a short film from these photos\", \"cartoon movie of my family\"."
argument-hint: "[a few photos, and one sentence about what happens]"
---

# /short-film

A whole animated short starring the people in their photos, from one sentence. This skill is the
writer and the director: it turns their sentence into a real story, shot by shot, then takes them
through making every shot, the voices and the music, to a finished `film.mp4`.

## The tool

```bash
python3 "${CLAUDE_SKILL_DIR}/animator.py" new "Lunch Quest" --style 3d
```

If `${CLAUDE_SKILL_DIR}` isn't filled in, it's `~/.claude/skills/short-film/animator.py`. All four
skills use this tool. It remembers the film they're on, so the other skills pick it up without
asking. Each film gets its own folder in `~/Movies/Animation Studio/` (the `FOLDER` line), holding
`cast.json`, `film.json` and everything that gets made.

How every shot gets made, and whose faces can be used, is in `making.md` in this folder. Read it
before you make anything.

## 1. The idea

Ask for what you don't have, in one message:

- **A few photos** of who's in it. One clear face each is best (up to 3 photos a person). A group
  photo works too: ask who's where.
- **One sentence about what happens.** That's all they need to give you: you write the rest.
- **The style.** `animator.py styles` lists eight: `3d` (a 3D animated feature), `2d` (hand-drawn),
  `anime`, `clay` (claymation), `comic` (comic-book 3D), `toon` (a Saturday-morning cartoon),
  `storybook` (watercolour) and `paper` (paper cutout). Not sure? Pick one that fits the story.
- **Where it's going:** 16:9 (YouTube, a TV) or 9:16 (Reels, TikTok, Shorts).
- **How each one sounds**, if they have an idea ("Leo talks like a movie trailer"). If not, you pick.

One photo and no story? That's `/cartoon`, then `/animate`.

## 2. Set it up

Run `new` with a title (make one up if they haven't: short and fun, a real film title), the style and
the format: `--format 9:16` for Reels, TikTok and Shorts (16:9 is the default). Then write `cast.json`
in the film folder:

```json
{"people": [
  {"name": "Maya Chen", "photo": "~/Desktop/maya.jpg", "star": true,
   "character": "Captain Crumb", "role": "The Snack Pirate", "why": "Never shares her fries",
   "costume": "a tiny pirate hat", "sounds": "a bright, bossy, quick voice"},
  {"name": "Leo Park", "photo": "~/Desktop/beach.jpg", "spot": "on the left, in the blue shirt",
   "sounds": "a deep, dramatic voice"}
]}
```

- `"photo"` (or `"photos"`, up to 3); `"spot"` says which one they are in a group photo.
- `"character"` and `"role"` are optional: by default they play themselves.
- `"sounds"` is how their voice sounds, and whose voice it is ("a warm woman's voice", "a bright
  little girl's voice"): it picks their voice later.

Run `cast`. It copies the photos into `photos/`, converts iPhone photos, warns about very small ones
(under 512 pixels) and makes the cast sheet. Look at each photo yourself. Each person's id is their
first name in lowercase (`maya`): that's what goes in a shot's `"cast"` (or `"all"`). Two people with
the same first name get their whole name (`sam-b`); `cast` shows any id that isn't the first name.

## 3. Write the story

Write `film.json` in the film folder. A short is 30 to 60 seconds: 5 to 8 shots, in this shape:

1. **The opening**: who they are and where. Often the best first shot is one of their photos coming
   to life (`"photo"`), with a line of narration.
2. **The title** (`title`).
3. **The problem**: what happens, from their sentence.
4. **It gets bigger**: two to four shots, one clear action each. A card ("MEANWHILE...") when the time
   or the place jumps.
5. **The big moment** (`"beat": "big"`): the music peaks here.
6. **The ending**: it lands, with the laugh or the warm moment.
7. **The end card** (`end`): THE END, the title and the credits.

```json
{"title": "The Last Scoop", "tagline": "One truck. Three friends. No brakes.", "style": "3d",
 "format": "16:9",
 "scenes": [
  {"type": "shot", "photo": "~/Desktop/beach.jpg", "cast": "all", "seconds": 5,
   "action": "The three friends on the beach come to life, grinning, as a breeze ruffles their hair",
   "vo": "Maya, Leo and Tess had the perfect beach day planned."},
  {"type": "title"},
  {"type": "shot", "cast": ["leo"], "seconds": 4, "action": "Leo lowers his binoculars, eyes wide in horror",
   "place": "on top of a lifeguard tower", "camera": "fast push-in on his face",
   "line": "Code red! The ice cream truck is leaving!"},
  {"type": "card", "text": "Meanwhile..."},
  {"type": "shot", "cast": ["maya"], "seconds": 5, "beat": "big",
   "action": "Maya skids to a stop at the truck and holds up an enormous three-scoop cone, triumphant",
   "line": "Three scoops each, and nobody tells Mom."},
  {"type": "end"}
 ]}
```

How to write the shots:

- **One clear action a shot**, in one sentence: who does what, where. AI animation does one strong
  action well and three at once badly. Add `place` and `camera` (a slow push-in, a low angle, a wide
  shot) to make it feel like a film. Shots are 3 to 6 seconds.
- **A photo shot** (`"photo"`): that photo, redrawn in the style, then moving. Everyone in it stays
  where they are; `action` says what they do (by default they come to life: smile, blink, breathe).
  People with no photo of their own can only be in that one shot.
- **Everyone in the cast** is in at least one shot, and the star in two or more. Up to 4 people in a
  drawn shot: more than that and faces get lost.
- **Spoken lines** (`line`): two to four in the whole film, 7 to 10 words each, and one speaker a
  shot (`"speaker"`, needed when more than one person is in it). Give each line a shot of the
  speaker alone (a close-up is ideal): the lip-sync matches their mouth to it there, but it needs
  about 2 seconds of talking, and in a group shot it drops everyone else, so those lines play like
  a dub.
- **Narration** (`vo`): one short line, under 16 words (8 to 12 is plenty), about 2.5 words a
  second, never in the same shot as a spoken line. The style picks the storyteller's voice.
- **Cards** (`card`): 2 to 5 words.
- **Their detail**: the running joke, the dog, the thing they always say. Put it in a shot or a line.
  That's what makes them share it.
- More keys, if they want them:
  - **The look:** `"look"` (extra look words), `"accent"` (a colour like `"#FFC83D"`),
    `"resolution"` (`480p` for a cheap draft), `"bars"`.
  - **The credits** on the end card are made up for them: GROUP CHAT ANIMATION STUDIOS PRESENTS (or
    MAYA ANIMATION STUDIOS with one person), STARRING the cast, WRITTEN BY CLAUDE, MUSIC BY AI (only
    when the music was made for it) and DIRECTED BY the star. `"studio"`, `"director"` and
    `"music_by"` change them.
  - **Their own footage** (a shot): `"clip"` (a video file) and `"from"` (the second to start at).
  - **The sound:** `"sfx"`, `"sound"`, `"line_at"`, `"vo_at"`, `"hush"`, and for the whole film
    `"music"`, `"music_from"`, `"music_volume"`, `"music_by"`, `"scene_sound"`, `"narrator"`. See
    `/voices`.

Run `script`. It checks everything, adds an `id` to each scene, prints the film as a timeline and the
music plan, and makes `storyboard.html`. Fix every `WARN` you agree with. Open the storyboard with the
`OPEN IT` line, then show them the story as a short script: the shots, the lines and the narration.
Change anything they want and run `script` again.

"Scene 5" in any message means the scene marked `#5` in the timeline: its id, not its place in the
list. A new scene gets the next free number, so the numbers needn't be in order. Never renumber
scenes once anything is made: the files are named after them (`scene-05.mp4`, `line-05.mp3`).

## 4. Make it

**A free preview first.** `animator.py voice --say` (on a Mac: a different free voice for each
character) and `animator.py cut` make `film-preview.mp4`, with their photo and a card where each
shot will go. It's how they hear the story and check the timing before anything is spent.

Then `animator.py shots` writes every prompt to `shots.json` and prints a rough cost. Price it for
real and ask once, the way `making.md` says, then make it in this order, showing them each step:

1. **The characters**: one design of each person, in the style (about 1 credit each). Show them, and
   fix any that doesn't look like its person before anything else: every shot is drawn from them.
2. **The pictures**: run `shots` again (the prompts now use the characters), then make the first
   frame of every shot. `check` makes a before-and-after of each photo shot: look at them.
3. **The clips**, with `/animate`: every picture, moving.
4. **The voices, the lip-sync and the music**, with `/voices`.
5. **The cut**: `animator.py cut` makes `film.mp4` once every shot is made. Until then it's
   `film-preview.mp4`. To finish without a shot, take it out of `film.json`.

## The lines it won't cross

- **Real faces only with a yes.** Their own face, and people who agreed. Children only with their
  parent's OK (their own kids are fine). Never a celebrity or public figure.
- **PG.** Funny, sweet, adventurous: cartoon chases and slapstick, no gore, nothing frightening for
  kids, nothing hateful, nothing mean about a real person, no real brands or logos.
- **Obviously animated.** Nothing that could pass as real footage of a real person. "Made with AI"
  stays on the end card.
- **Original.** Their own story and characters, not a famous film, its characters or a studio's look
  by name: "3D animated", never a studio's name, in every prompt.

The last line is the question: **want to change anything in the story, or shall we make it?**
