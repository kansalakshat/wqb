# wqb — WorldQuant BRAIN alpha skill

A Claude Code skill plus a stdlib-only Python CLI for WorldQuant BRAIN: find data fields, simulate alphas in parallel, check, and submit.

## Install

```sh
git clone https://github.com/kansalakshat/wqb
cp -r wqb/wq-brain-alphas ~/.claude/skills/
```

Set credentials in your own terminal (never paste them into a chat):

```sh
export WQ_EMAIL=you@example.com WQ_PASSWORD=...      # macOS/Linux
setx WQ_EMAIL you@example.com & setx WQ_PASSWORD ... # Windows
```

## CLI

Run from your working folder; results append to `brain_results.tsv` there.

```sh
python ~/.claude/skills/wq-brain-alphas/brain.py fields analyst4 [MIN MAX]   # MATRIX fields by coverage
python ~/.claude/skills/wq-brain-alphas/brain.py sim ideas.txt               # one expr per line, optional `|| {"decay":5}`
python ~/.claude/skills/wq-brain-alphas/brain.py check <alphaId>
python ~/.claude/skills/wq-brain-alphas/brain.py submit <alphaId>
python ~/.claude/skills/wq-brain-alphas/brain.py score
```

Defaults: USA, TOP3000, delay 1, subindustry neutralization, 3 concurrent sims.

`runner.js` is a fallback that runs the same loop inside a logged-in browser tab.

## Use with Claude Code

Ask for something like "simulate alphas on option8 until one passes". The skill tells Claude the workflow and the submission bar. Submitting is irreversible, so Claude submits only when you authorize it.

## License

MIT. Not affiliated with WorldQuant.
