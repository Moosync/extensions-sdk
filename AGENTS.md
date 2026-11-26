# Extensions SDK Repository Guidelines

1. **Always Use Bazel**: Build and test via `bazel build` / `bazel test`; CI is hermetic.
2. **No `local_path_override` in `MODULE.bazel`**: Never commit `local_path_override` or `local_repository` for `moosync`; always use `git_override` (`https://github.com/Moosync/Moosync`) and verify with `bazel run //tools:check_git_override`.
3. **Prefer `jj` for VCS mutations** in colocated `.jj` + `.git` workspaces; ensure all commits have descriptions before pushing.
