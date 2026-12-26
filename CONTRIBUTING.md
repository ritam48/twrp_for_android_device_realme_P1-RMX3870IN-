# Contributing

Keep changes reproducible on the Android 15 reference. Put support for unrelated firmware or a new device in a separate target until it has independent evidence.

## Before a pull request

1. Run `python3 -B tools/verify.py` from the tree root. This uses no firmware. On a compatible checkout also run `python3 -B tools/build.py` and `python3 -B tests/test_storage.py`.
2. Keep a clean upstream baseline. For C++ changes, regenerate the unified diff with paths relative to the Android root. Review preimage and result hashes, then update the associated checks. Keep the libtar and recovery dependencies aligned.
3. For a ramdisk change, review every destination in `config/ramdisk.tsv`. Some VINTF sources supply two paths. Preserve ownership, modes and the stock boot components. Record a new reference only after validating the complete image.
4. Describe what you actually ran. Distinguish simulated checks, ARM64 compilation, offline packing and results observed on a phone.
5. Review `git diff --cached --stat`, `git diff --cached --check` and `git ls-files`. Keep proprietary files, generated binaries, raw logs, private manifests, signing materials and personal identifiers out of commits.

## Release checklist

- Use the repository root containing `AndroidProducts.mk`. Include the dotfiles and GitHub workflow. Keep extracted binaries and the private ZIP outside the source release.
- Record the source revision, firmware fingerprint, build dependencies, observed test results and open issues. Capture a reviewed, revision-pinned Android manifest when a complete checkout is available.
- Check the archive after extracting it into a new directory. Run host verification again and confirm that the stock extractor generates only ignored paths.
- Keep the release marked unofficial and experimental until the [test matrix](docs/TESTING.md) has evidence for the exact build. Keep Android 17 and ROM installation out of supported features.
- Use a separate review for binary distribution. The public project contains no installation recipe.

## Reporting a problem

Use the [issue template](.github/ISSUE_TEMPLATE/bug_report.md). If authentication fails, stop the attempt. Report only the fixed stage labels. Never post a PIN, pattern, secret, bootloader serial number, screenshot of personal files, contents of persist or a full log.
