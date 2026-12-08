# CI

The GitHub Actions workflow now lives where GitHub reads it: `.github/workflows/ci.yml`.

`ci/github-actions-ci.yml` was removed because a workflow file outside `.github/workflows/` never runs — the
repository showed no workflow runs or status checks on any commit, which is why "tests passed" could not be
verified by anyone but the machine that ran them.
