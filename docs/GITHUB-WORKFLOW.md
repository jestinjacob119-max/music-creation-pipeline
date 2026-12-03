# Development workflow

1. Keep main as a reviewed source/documentation baseline; create a short feature/fix branch for each issue.
2. Keep the active immutable local release unchanged while editing a working branch.
3. On the configured Mac, run ./Quality.command and ./Test.command before opening a pull request. Real audio/model gates remain explicit and local; native singing requires its separate approved budget. A passing test suite is not human listening approval.
4. Attach evidence and describe acceptance limitations. Merge only after review; auto-merge is disabled. No claim of enforced private-branch protection is made on the free plan.
5. A software release tag must identify the exact qualified code commit, with its snapshot digest/test evidence. New main documentation is not automatically installed or activated locally.
6. Store selected final music artifacts as private GitHub Release attachments, with SHA-256 and score/source companions. Do not turn Git into a model/cache backup.

## Free-only safeguards

GitHub Actions is disabled at repository settings, so pushes and PRs do not start hosted runners. Do not enable Actions, Codespaces, packages or LFS without establishing applicable remaining free quota and a reliable no-charge cap. Billing permissions were unavailable to the current CLI; the browser fallback had no authenticated session. No paid usage is authorized.

Local check commands already exist; portable hosted test coverage is an explicit improvement issue. Do not call a Mac-only test subset a Linux pass without real execution. A future CI workflow must use least privilege, pinned actions, bounded time, no scheduled runs or production credentials, and no automatic asset/model downloads.
