# Eddy

Eddy is the git server a [nopekit](https://github.com/neuman/nopekit) project is pushed
to. A thing is one git repository. Eddy keeps it, refuses every push that breaks the
nopekit structure, and shows the person every candidate of the design: a family tree,
an engineering view, a marketing view and the files.

One standard-library Python process. No dependencies but git (2.34 or later) and
Python (3.10 or later).

## Two branches, one open question

Where do the push rules live? Each branch of this repository pairs with one branch of
nopekit and answers it one way. C is B taken one step further.

| | this repository | nopekit | where the rules live |
|---|---|---|---|
| **A** | `lint-in-eddy` | `eddy-lint-in-eddy` | In Eddy. The validator, the hook and the contract are here. The plugin has no `nopekit validate`: an agent pushes and reads the refusal lines. |
| **B** | `lint-in-plugin` | `eddy-lint-in-plugin` | In the plugin. `nopekit validate`, the hook script and the contract are nopekit's. An agent can ask what a push will be told before it pushes. Eddy holds no rule of its own. |
| **C** | `lint-standalone` (this branch) | `standalone-lint` | In the plugin, and enforced in the agent's own clone. `nopekit candidate` makes each candidate's commit and moves its line only when the validator accepts it; a local git hook refuses a line moved by hand. Eddy is one reader among others: it runs the same check at its door and shows what landed. |

Either way a push is judged with nopekit's spine (its records, round record and verdict
cache readers), so this repository pins one nopekit commit as the submodule
`vendor/nopekit`. `lint-in-eddy` is `lint-in-plugin` plus the commits that move the
validator in: `git diff lint-in-plugin lint-in-eddy` is the whole difference.
`lint-standalone` is `lint-in-plugin` with the agent's guide rewritten around
`nopekit candidate`; the server's code is the same.

Both were cut from nopekit's branch `eddy-m0` at commit `9632a9b`, which still holds
everything in one repository.

## Get it

```sh
git clone --recurse-submodules -b lint-standalone git@github.com:neuman/eddy.git
cd eddy
python3 -m unittest discover -s tests        # 20 tests, about 15 s
```

A clone made without `--recurse-submodules` has an empty `vendor/nopekit`; fill it with
`git submodule update --init`. After switching branch, run `git submodule update`: the
two branches pin different nopekit commits.

## Run it

```sh
python3 server/eddy.py token <login>     # prints a token, once
python3 server/eddy.py new <thing>       # a bare repository under the hook
python3 server/eddy.py serve             # http://127.0.0.1:8765/
```

The data directory is `$EDDY_ROOT`, or `~/.eddy`. `serve --public-read` opens the
screens and clones without a token; a push always needs one. `serve --host <address>`
listens somewhere other than loopback; plain HTTP carries the token in the clear, so
anything wider than a private network belongs behind TLS.

As an image, whose git is the 2.34.1 the hook was verified on:

```sh
docker build -f server/Dockerfile -t eddy .
docker run -d --name eddy --restart unless-stopped \
       -p 127.0.0.1:8765:8765 -v eddy-data:/srv/eddy eddy
docker exec eddy eddy token <login>
```

An agent with the nopekit plugin needs only the server's address and a token:
`curl <address>/agent.md` is its guide.

## Working on Eddy and nopekit together

`vendor/nopekit` is a full clone of nopekit. To change both:

```sh
cd vendor/nopekit
git switch standalone-lint               # the submodule checks out a commit, not a branch
# edit, run nopekit's tests, commit, git push
cd ../..
git add vendor/nopekit                   # move the pin to the new commit
git commit
```

`git submodule update --remote vendor/nopekit` moves the pin to the tip of the paired
nopekit branch instead.

## Layout

| Path | What |
|---|---|
| `server/eddy.py` | the server: git over HTTP through the hook, tokens, the screens' data routes, the push events |
| `server/post-receive` | writes one event row per ref a push moved |
| `server/static/` | the screens: one page, plain HTML, CSS and JavaScript. It draws a candidate from the baked files in that candidate's own commit and computes no status |
| `server/AGENT.md` | the agent's guide, served at `/agent.md` with the server's address filled in |
| `server/Dockerfile` | the image |
| `tests/` | the server in process on a loopback port: real `git push` and `git clone` through the hook |
| `vendor/nopekit` | the pinned nopekit: the spine, the bundled packs, and on this branch the validator (`src/nopekit/receive.py`), the hook script (`server/pre-receive`) and the contract (`docs/EDDY_CONTRACT.md`) |

The contract's section 14 describes the server: the data directory, the routes, what a
candidate's commit carries for the screens, and the limits.

## Licence

Apache-2.0, as nopekit.
