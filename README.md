# Eddy

Eddy is the git server a [nopekit](https://github.com/neuman/nopekit) project is pushed
to. A thing is one git repository. Eddy keeps it, refuses every push that breaks the
nopekit structure, and shows the person every candidate of the design: a family tree,
an engineering view, a marketing view and the files.

One standard-library Python process. No dependencies but git (2.34 or later) and
Python (3.10 or later).

## Two branches, one open question

Where do the push rules live? Each branch of this repository pairs with one branch of
nopekit and answers it one way.

| | this repository | nopekit | where the rules live |
|---|---|---|---|
| **A** | `lint-in-eddy` (this branch) | `eddy-lint-in-eddy` | In Eddy. The validator, the hook and the contract are here. The plugin has no `nopekit validate`: an agent pushes and reads the refusal lines. |
| **B** | `lint-in-plugin` | `eddy-lint-in-plugin` | In the plugin. `nopekit validate`, the hook script and the contract are nopekit's. An agent can ask what a push will be told before it pushes. Eddy holds no rule of its own. |

Either way a push is judged with nopekit's spine (its records, round record and verdict
cache readers), so this repository pins one nopekit commit as the submodule
`vendor/nopekit`. `lint-in-eddy` is `lint-in-plugin` plus the commits that move the
validator in: `git diff lint-in-plugin lint-in-eddy` is the whole difference.

Both were cut from nopekit's branch `eddy-m0` at commit `9632a9b`, which still holds
everything in one repository.

## Get it

```sh
git clone --recurse-submodules -b lint-in-eddy git@github.com:neuman/eddy.git
cd eddy
python3 -m unittest discover -s tests        # the server, the validator and the hook
```

A clone made without `--recurse-submodules` has an empty `vendor/nopekit`; fill it with
`git submodule update --init`. After switching branch, run `git submodule update`: the
two branches pin different nopekit commits.

## Run it

```sh
python3 server/eddy.py token <login>     # prints a token, once
python3 server/eddy.py new <thing>       # a bare repository under the hook
python3 server/eddy.py serve             # http://127.0.0.1:8765/
python3 server/eddy.py validate <repo> <ref> <old> <new>   # what the hook says of a push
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
`curl <address>/agent.md` is its guide. On this branch the agent has no validator of
its own. It pushes, and a refused push comes back as `remote:` lines that say what to
change.

## Working on Eddy and nopekit together

`vendor/nopekit` is a full clone of nopekit. To change both:

```sh
cd vendor/nopekit
git switch eddy-lint-in-eddy             # the submodule checks out a commit, not a branch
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
| `src/eddylint/receive.py` | the push validator: the ref layout, the trailer schema, each claiming commit's tree, the state file, the object scan, and the rule table. Executes nothing from a tree, starts no git process itself, writes nothing in the repository, fails closed |
| `src/eddylint/cli.py` | its command, `validate`: the hook's entry and the keeper's |
| `server/pre-receive` | the hook: the validator with git's quarantine handed over, and a crash read as a refusal |
| `server/eddy.py` | the server: git over HTTP through the hook, tokens, the screens' data routes, the push events |
| `server/post-receive` | writes one event row per ref a push moved |
| `server/static/` | the screens: one page, plain HTML, CSS and JavaScript. It draws a candidate from the baked files in that candidate's own commit and computes no status |
| `server/AGENT.md` | the agent's guide, served at `/agent.md` with the server's address filled in |
| `server/Dockerfile` | the image |
| `docs/EDDY_CONTRACT.md` | the contract: refs, trailers, the candidate tree, the spec tree, the state file, the rule table (held equal to the code by a test), the hook, the server, and what the hook cannot see |
| `tests/test_receive.py` | one hostile test per rule, in process and through the real hook |
| `tests/test_lint_meta.py` | what the validator must never do, read from its source: no import beyond the standard library and nopekit, no clock, no process, no environment |
| `tests/test_eddy_server.py` | the server in process on a loopback port: real `git push` and `git clone` through the hook |
| `vendor/nopekit` | the pinned nopekit: the spine the validator reads a tree with, and the bundled packs |

## Licence

Apache-2.0, as nopekit.
