# OSS Contribution Collaboration

A portable skill for reviewing contributions, judging feedback and keeping a pull request focused. It works with local Git history, hosted PRs and merge requests, or a supplied patch. It needs no other skill, API key, Python environment or hosting provider.

[中文说明](docs/zh-CN.md) · [Evaluation](docs/evaluation.md) · [Pilot results](docs/pilot.md)

## License

This project is source-available under a [custom personal noncommercial license](LICENSE).
“OSS” describes the open-source projects the skill helps you contribute to.

Individuals can use and privately modify it for personal noncommercial
projects and unpaid volunteer contributions to open-source projects.
Commercial use, work for an employer or client, organizational use, resale,
redistribution and marketplace listings (even free ones) require prior written
permission, subject to the exceptions in the license. Share a link to this
repository. Keep the bundled license when installing the skill.

## Use it

Install the [skill directory](skills/oss-contribution-collaboration) in a skill root your agent discovers. For example, from this clone on a POSIX system using the user-level Agent Skills directory, create a link if the destination is free.

```sh
name=oss-contribution-collaboration
mkdir -p "$HOME/.agents/skills"
dest="$HOME/.agents/skills/$name"
if [ ! -e "$dest" ] && [ ! -L "$dest" ]; then
    ln -s "$PWD/skills/$name" "$dest"
else
    printf '%s\n' "Existing installation left unchanged: $dest"
fi
```

Alternatively, copy the directory with its references intact. Start a new session and check the skill catalog. To uninstall a link, verify it points to this clone and unlink only that link.

Try a request like this.

> $oss-contribution-collaboration Review this PR against its linked issue. Try to refute each suspected regression. Give a code verdict and identify checks still pending. Read only.

Or ask whether a reviewer's proposed fix addresses the underlying problem. In environments with limited skill discovery, see [optional project instructions](docs/routing.md).

## What changes in a review

| Situation | Decision |
| --- | --- |
| A proposed fix changes the field but keeps the same failing assumption | Accept the demonstrated diagnosis and test the remedy separately. |
| Both versions fail on the same input | Distinguish an unmet promise from unrelated debt. |
| A third workaround touches one mechanism | Revisit the invariant and compare alternatives before another edit. |
| A fix gets a fresh head | Recheck the earlier failure and the final change, then separate code quality from CI. |
| A submitted test is green | Check whether it would fail on the broken implementation. |

The [entry point](skills/oss-contribution-collaboration/SKILL.md) routes to six small guides. A request for review alone stays read-only. No session tracking or hooks are installed.

## Test the project

```sh
python3 -m unittest discover -s tests -v
sh evals/fixture.sh third
```

The second command prints the path of a disposable Git repository. The offline tests use Python 3.10+ and Git with a POSIX shell for the repository fixture. Compressed session analysis uses Python 3.14 with zstd support. [The optional tools](docs/evaluation.md) only read logs you select. CI uses synthetic data and never needs conversation history.
