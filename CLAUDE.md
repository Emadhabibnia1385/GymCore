# GymCore — rules for Claude

Read the `gymcore-engineering` skill (`.claude/skills/gymcore-engineering`) before touching any code.

## README must follow every update

After **any** change that a user, a coach or an operator can notice — a feature, a screen, a bot
flow, a business rule, an env variable, a migration, an install/update step, a service — update the
README **in the same commit**. Do not leave it for later.

- `README.md` — the English front page: what GymCore is, the features, architecture, install,
  configuration, migrations, the latest migration number.
- `README.fa.md` — the Persian copy of the same page. Keep both files in step; change one, change the other.
- `web/README.md` — only for how to run, build or ship the web panel.
- If a screen changed enough to look different, retake the screenshots
  (`PYTHON=.venv/bin/python ./scripts/readme_shots/run.sh`) so `assets/screenshots/` and the boards in
  `assets/readme/` match what the panel shows. The demo data is invented: never put a real student in a picture.
- A number the README states (migration `00NN`, count of sections, service names, env variables)
  must be re-checked against the code, not copied from the old text.
- Before finishing a task, ask: "does the README still tell the truth?" If not, fix it first.
