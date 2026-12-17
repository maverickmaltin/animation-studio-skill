# The Animation Studio skill

**Turn Claude into your own animation studio. It turns any photo into a scene from an animated movie
that actually moves.** It's completely free, and it's not just one skill. It's 4 of them, and every
one does a different job:

- **It turns any photo into an animated movie scene** where everyone still looks like themselves: 3D
  animated, anime, claymation, hand-drawn and four more styles, with the photo and the cartoon side
  by side so you can check every face.
- **It makes the scene move.** The cartoon becomes a real clip with Seedance 2.5: everyone comes to
  life, the camera moves like an animated film, and the scene has its own sound.
- **It adds the voices and the sound.** A voice for every character that stays the same in every
  shot, with their mouth moving in sync, a narrator, sound effects, and a score written to the story.
- **The short film.** Give it a few photos and one sentence about what happens, and it turns them
  into a full animated short with a real story, starring the people in your photos: written shot by
  shot, then made, voiced, scored and cut together with a title and credits.

Free and MIT, no API key. **Your photos stay in your chat, and no credits get spent, until you say
yes.** Making the pictures and the clips uses AI credits (on Higgsfield, or the image and video apps
you like, some of which give a few free clips): it tells you the cost first. Writing the story, the
storyboard, a preview with free voices, and the final cut are all free.

## Install in 30 seconds

1. Open the **Claude desktop app** and choose **Code**. Under the message box, keep **Local** picked
   and choose a folder.
2. Paste this in and press Enter:

```
https://github.com/maverickmaltin/animation-studio-skill
Install this skill, then confirm /short-film works.
```

Just the link and "install this skill" works too. Then start a new Code chat and type `/cartoon`.

You need a paid Claude plan (Pro or higher), because the Code tab isn't on the Free plan. It has to
be **Code**: pasting the link into a normal chat doesn't install anything.

### What "install this skill" does

It puts the 4 skill folders in `~/.claude/skills/`, where Claude Code finds your skills in every
session. On a Mac, Linux, or Windows with Git Bash, that's one command, and it doesn't need Git:

```bash
mkdir -p ~/.claude/skills && cd ~/.claude/skills && curl -fsSL https://github.com/maverickmaltin/animation-studio-skill/archive/refs/heads/main.tar.gz | tar -xz && cp -R animation-studio-skill-main/skills/* . && rm -rf animation-studio-skill-main && ls -d cartoon animate voices short-film
```

It downloads this repo, copies the 4 skill folders across, deletes the download and lists what's
installed: `cartoon`, `animate`, `voices` and `short-film`. To check the tools work:

```bash
python3 ~/.claude/skills/short-film/animator.py doctor
```

It lists what your computer has, and ends with `READY` when everything's there. If it says ffmpeg is
missing, it gives the one command to install it (below). Claude, if you're installing this for
someone: first check whether `~/.claude/skills/` already has a folder with one of those 4 names
that isn't from this pack, and ask before replacing it. Then run those two commands, install ffmpeg
if `doctor` asks for it (tell them first), and tell them to type `/cartoon` in a new Code chat, or
`/reload-skills` in this one.

After that:

- **New skills show up in a new Code chat.** If typing `/car` shows nothing, start one, or type
  `/reload-skills`.
- **Python 3 runs the tools.** Check with `python3 --version`. On a Mac, if it's missing, a box from
  Apple offers to install it for free. Click Install, wait, and try again.
- **ffmpeg cuts the film.** It's free. On a Mac with Homebrew: `brew install ffmpeg` (no Homebrew?
  Get it at [brew.sh](https://brew.sh) first: its installer asks for your Mac password in Terminal).
  On Windows: `winget install --id Gyan.FFmpeg`. On Linux: `sudo apt install ffmpeg`. Writing the
  story, the cast sheet and the prompts work without it.
- **To update**, run the same command again. Your films, in `~/Movies/Animation Studio/`, are left
  alone.
- **To remove it all**, say "remove the animation studio skills", or run
  `rm -rf ~/.claude/skills/{cartoon,animate,voices,short-film}`. Your films stay in
  `~/Movies/Animation Studio/` until you delete them.

## The 4 skills

| Command | What it does |
| --- | --- |
| `/cartoon` | Turns any photo into a frame from an animated movie, in any of 8 styles (3D animated, hand-drawn, anime, claymation, comic-book, Saturday-morning cartoon, storybook watercolour, paper cutout). Everyone stays where they are and still looks like themselves, and it makes a before-and-after to check every face. About 1 credit, or free in ChatGPT or Gemini with the prompt it writes. |
| `/animate` | Makes the scene move with Seedance 2.5: everyone comes to life and does what you say, and the camera moves like an animated film, with the scene's own sound. About 35 credits for 5 seconds at 720p (about 15 at 480p), or any image-to-video app with the prompt it writes. |
| `/voices` | A voice for every character that stays the same in every shot, with the mouth matched to it, a narrator, sound effects and a score written to the story, all mixed at streaming loudness. Free robot voices on a Mac for a draft, or your friends' own voice memos. |
| `/short-film` | A few photos and one sentence become a full animated short starring the people in them: a real story with a beginning, a middle and an end, in 5 to 8 shots. Each person becomes a character once, so they look the same in every shot; then every shot is made, voiced, scored and cut together with a title and credits. A free preview first. |

See it work first: [a sample `/short-film` run](examples/short-film-sample.md).

## Your first 15 minutes

1. **Install it** (above). One minute.
2. **Make a cartoon.** In a new Code chat, type `/cartoon`, attach any photo and pick a style.
3. **Make it move.** Type `/animate` and say what happens.
4. **Make a film.** `/short-film` with a few photos and one sentence. It writes the story shot by shot
   and opens the storyboard. Change anything.
5. **Hear it, free.** Ask for a preview: it cuts the film with your photo and a card where each shot
   will go, and, on a Mac, free robot voices.
6. **Make it.** Connect Higgsfield (below), and it makes every shot after telling you the cost. Then
   the voices and the music, and you've got `film.mp4`.

## Connect Higgsfield (once)

Writing the story, the storyboard, the prompts, the free preview and the cut all work without it.
With it, every picture and clip gets made right inside Claude, and the voices, the lip-sync and the
music too. Without it, you get the exact prompt for every picture and clip, to use in the apps you
like.

To connect it, go to [higgsfield.ai/mcp](https://higgsfield.ai/mcp) and click **Add Higgsfield to
Claude**. It opens Claude's add-connector form already filled in: click **Add**, then **Connect**,
and sign in to Higgsfield. (Or add it by hand: click **Plugins** in Claude's left sidebar, then
**Add**, then **Add custom connector**. Name it **Higgsfield**, paste `https://mcp.higgsfield.ai/mcp`
as the URL, click **Continue**, then **Add**, and sign in. On some accounts it's **Customize**, then
**Connectors**, then **+ Add**.) Test it by asking "What is my Higgsfield credit balance?" It needs a
paid Higgsfield plan.

**What it costs** (December 2026; the skills always check the real price first): a cartoon picture or
a character design is about 1 credit; video is about 7 credits a second at 720p (a 5-second clip is
about 35), or about 3 a second at 480p; a voice line about a quarter of a credit; the music about 9
credits a minute; a lip-sync is priced when you get to it. A 40-second short with 7 shots (about 30 seconds
of video) comes to about 225 credits at 720p, or about 105 as a 480p draft, plus the lip-syncs. It asks before spending
any.

## The fine print

**It's AI.** Characters are drawn from your photos, and they can drift a little from shot to shot.
Each person's character design keeps them steady, the skills check every picture, and they redo the
one shot that's off rather than the whole film (after you say yes to the cost).

**Only people who said yes.** Your own face, and people who agreed to be in it. Children only with
their parent's OK. Never a celebrity, a public figure, or anyone who didn't agree. Show it to everyone
in it before it goes anywhere public, and take out anyone who wants out.

**Obviously animated.** It keeps everything PG, with slapstick and adventure but no gore, nothing
scary for kids, no real brands, and nothing that could pass as real footage of a real person. "Made
with AI" stays on the end card.

**Your own film.** The styles are described in plain words ("a 3D animated feature"), never a
studio's name, and the stories are yours, not remakes of someone else's characters.

**Your photos stay yours.** Claude reads them in your chat, like any photo you send it. They only go
to Higgsfield if you say yes to making the pictures. Your films are saved in
`~/Movies/Animation Studio/` on your computer.

**Music you're allowed to use.** Music made with Higgsfield, or a track you have the rights to. A song
you don't own can get your film muted or taken down.

**Nothing happens without you.** It never posts or sends anything, and no credits get spent until you
say yes to the cost.

**Not made by them.** This isn't affiliated with any animation studio, or with Higgsfield, ByteDance
(Seedance), ElevenLabs, OpenAI or Google.

## For power users

- **As a plugin**, inside Claude Code:
  `/plugin marketplace add maverickmaltin/animation-studio-skill`, then
  `/plugin install animation-studio@animation-studio-skill`. Plugin commands get a prefix:
  `/animation-studio:short-film`.
- **For one project only:** copy the `skills/` folders into that project's `.claude/skills/`.
- **No Claude Code?** Paste any single `SKILL.md` at the top of a chat and it runs as a mode. You lose
  the Python tool, and with it the cut and the preview.
- **Your films somewhere else:** set `ANIMATION_HOME` to a folder, or `animator.py new "Title" --folder
  ~/Desktop/my-film`.

The tool runs on plain Python 3.9 or newer with nothing else to install, plus ffmpeg for the cut (on
Windows, type `python` instead of `python3`). It reads HEIC photos from an iPhone on a Mac.

```bash
python3 skills/short-film/animator.py doctor                  # ffmpeg, the fonts and the free voices
python3 skills/short-film/animator.py styles                  # the 8 styles: look, motion, music, narrator
python3 skills/short-film/animator.py cartoon beach.jpg --style anime   # one photo, ready to become a cartoon
python3 skills/short-film/animator.py new "The Last Scoop" --style 3d --format 16:9
python3 skills/short-film/animator.py cast                    # the photos in cast.json, and the cast sheet
python3 skills/short-film/animator.py script                  # the timeline, the music plan, the storyboard
python3 skills/short-film/animator.py shots                   # every character, picture, clip, line and song: shots.json
python3 skills/short-film/animator.py check                   # what's made, the before-and-afters, a contact sheet
python3 skills/short-film/animator.py voice --say             # free draft voices on a Mac, one for each character
python3 skills/short-film/animator.py add --clip 3            # the newest download, as scene 3's clip
python3 skills/short-film/animator.py cut                     # the film (a preview until every shot is made)
python3 skills/short-film/animator.py status                  # the film you're on, and what's next
```

## License

MIT. Use it, change it, share it.
