# Large-asset policy

Selected historical original orchestra WAVs and editable companion files are kept as private GitHub Release assets in this same repository. This avoids adding large binary blobs to source history and does not create Git LFS storage/bandwidth usage. Each selected asset is checked below the release's2GiB per-file limit, checked for secrets where text is involved, and bound by its uploaded SHA-256.

Excluded: all model checkpoints, sample-library banks, virtual environments, private Hermes profiles/credentials, raw test renders, caches and incomplete vocal recordings. Model/library metadata and original licence notices remain in source; local presence is not permission for unrestricted redistribution. Shared caches and local originals are not deleted.

The complete local workspace is approximately24.10GiB, with13.16GiB of media, including duplicates and test intermediates. GitHub Free LFS's10GiB allowance would not hold all of it, and some model files exceed its2GB per-file limit. Therefore no full-folder or model upload is attempted. GitHub Releases here is for project release examples, not a workaround for general-purpose unlimited personal storage.

Official sources checked December3,2026:
- https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases
- https://docs.github.com/en/billing/concepts/product-billing/git-lfs
- https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-git-large-file-storage
