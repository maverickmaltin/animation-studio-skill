# Sample: a `/short-film` run

A real run of the tool, up to the free preview. The "photos" are drawn stand-ins of three made-up
friends (Rosa, Malik and Tess, all samples), not real people, and nothing was generated: no credits
were spent. With real photos and Higgsfield connected, the next steps make every shot.

## What they gave it

Three photos (a portrait of Rosa, one of Malik, and a beach photo of all three, with Tess on the
right), the style `3d`, and one sentence:

> The three of us on a beach day, racing to catch the ice cream truck before it leaves.

## What it wrote

`cast.json` (shortened):

```json
{"people": [
  {"name": "Rosa (sample)", "photo": "rosa.jpg", "star": true, "role": "The Planner",
   "costume": "a red sundress with sunglasses pushed up on her head", "sounds": "a bright, bossy, quick woman's voice"},
  {"name": "Malik (sample)", "photo": "malik.jpg", "role": "The Lookout", "sounds": "a deep, dramatic man's voice"},
  {"name": "Tess (sample)", "photo": "beach.jpg", "spot": "on the right, in the green shirt",
   "role": "The Wildcard", "sounds": "a laid-back, sunny voice"}
]}
```

Then the story in `film.json`, and `animator.py script` printed it as a timeline:

```
FILM       The Last Scoop (3D animated movie, 16:9, 0:40, 10 scenes)
TAGLINE    One truck. Three friends. No brakes.

   0:00  SHOT  #1   5.0 s  [Rosa, Malik, Tess] (from the photo) The three friends on the beach come to life, grinning, as a breeze ruffles their hair
                      NARRATOR "Rosa, Malik and Tess had the perfect beach day planned."
   0:05  TITLE #2   3.5 s  The Last Scoop / One truck. Three friends. No brakes.
   0:08  SHOT  #3   4.0 s  [Malik] Malik lowers his binoculars, eyes wide in horror
                      MALIK: "Code red! The ice cream truck is leaving!"
   0:12  SHOT  #4   4.0 s  [Rosa] Rosa leaps over a giant sandcastle in slow motion
                      ROSA: "Nobody gets between me and my ice cream!"
   0:16  SHOT  #5   4.0 s  [Tess] Tess surfs down a sand dune on a boogie board, whooping
   0:20  CARD  #6   2.0 s  MEANWHILE...
   0:22  SHOT  #7   3.0 s  [no cast] An ice cream truck putters along the beach road, its jingle playing
   0:26  SHOT  #8   5.0 s  [Rosa, Malik, Tess] The three friends skid to a stop at the truck and hold up three enormous ice cream cones, triumphant
   0:30  SHOT  #9   4.0 s  [Rosa, Malik, Tess] A scoop slides off and lands on Malik's head, and everyone bursts out laughing
                      NARRATOR "Worth it."
   0:34  END   #10  6.0 s  THE END, then the credits

MUSIC      a 42 s score (a second longer than the film, to fade out), the biggest moment at 0:25.5.
LOOKS GOOD nothing to fix
```

It also made `storyboard.html` (every shot as a card, with its lines) and `cast.html` (the cast
sheet).

## Every prompt, and the cost

`animator.py shots` wrote every prompt to `shots.json`:

```
CHARACTER  Rosa (sample): to make
CHARACTER  Malik (sample): to make
CHARACTER  Tess (sample): to make
SHOT 1     picture (the photo, redrawn) to make; 5 s clip (5 s used) to make
SHOT 3     picture (1 reference) to make; 4 s clip (4 s used) to make, talks
SHOT 4     picture (1 reference) to make; 4 s clip (4 s used) to make, talks
...
TO MAKE    3 characters, 7 pictures, 7 clips (30 s of video at 720p, 16:9), 4 voice lines, 2 lip-syncs, 42 s of music
ROUGHLY    about 281 credits on Higgsfield at 720p (about 129 at 480p), the lip-syncs included.
```

Malik's character design, the first thing made (every shot of him is drawn from it):

> A character design sheet for a 3D animated film: Malik (the person in reference photo 1) as the
> Lookout. Turn them into a 3D animated character who still looks exactly like themselves: the same
> face shape, eyes, nose, smile, hair (its colour, length and style), skin tone, age and build, and
> any glasses, beard or freckles, so anyone who knows them would recognise them at once. A full-body
> front view in a relaxed, friendly pose, and a large close-up of the face beside it. Plain light
> background. Look: a modern 3D animated feature film, soft global illumination, appealing rounded
> character design with big expressive eyes, [...] No text, no labels, no logos, no watermarks.

Shot 3's clip, made from its picture with Seedance 2.5:

> Animate this frame as a shot from a 3D animated film. Malik lowers his binoculars, eyes wide in
> horror. Camera: fast push-in on his face. Setting: on top of a lifeguard tower. Start from the
> first frame exactly, and keep every character on model [...] Malik says, in a deep, dramatic
> man's voice: "Code red! The ice cream truck is leaving!" Sound: lively, cartoony sound effects for
> what happens on screen. No music. No on-screen text or subtitles.

Higgsfield's own price check on these exact settings (December 18, 2026): Malik's character design
1 credit, a shot's picture 0.75, shot 3's 4-second clip at 720p 28, and the 42-second score 6.11.

## The free preview

`animator.py voice --say` read every line with a different free Mac voice for each character, and
`animator.py cut` made `film-preview.mp4`, 40 seconds at 1920 by 1080:

```
LINE 03    line-03.say.wav, 2.5 s, Malik in Rishi's voice  "Code red! The ice cream truck is leaving!"
LINE 04    line-04.say.wav, 2.2 s, Rosa in Samantha's voice  "Nobody gets between me and my ice cream!"
VO 01      vo-01.say.wav, 3.8 s  "Rosa, Malik and Tess had the perfect beach day planned."
VO 09      vo-09.say.wav, 0.8 s  "Worth it."
NOTE       The voices are free Mac drafts for now (vo-01.say.wav, line-03.say.wav, line-04.say.wav,
           vo-09.say.wav): make the real ones (voices) before anyone else sees it.
SOUND      2 lines in the characters' voices, 2 narration lines; loudness -14.0 LUFS (streaming apps play at -14)
PREVIEW    not made yet: scene 1 (the photo for now), 3, 4, 5, 7, 8, 9. This is a moving storyboard to check
           the story and the timing.
```

A frame from every scene of the preview: the beach photo where the first shot goes, the title and
the end card with the credits, and a card where each shot will be.

![The free preview, a frame from every scene](short-film-sample.jpg)

## What happens next

With their yes to the cost, it makes the three characters and shows them, then the seven pictures
(with a before-and-after of the beach photo), then the clips, the voices, the two lip-syncs and the
score, and `animator.py cut` puts the real shots, voices and music where the cards are, as
`film.mp4`.
