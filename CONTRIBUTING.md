# Contributing

Use Python 3.11 or later on macOS or Linux. From the repository root, run

```sh
python3 -m unittest discover -s tests -v
```

Run the README demo for changes to the CLI, report format, or note renderer. Add a regression test for bugs and cover completed, rejected, and unavailable outcomes for new adapter paths.

Use synthetic fixtures and public references in examples. An adapter contribution should document the stage inputs it receives, execution permissions, quota behavior, retry rules, and how to test it offline. Changes to routing should preserve the total budget constraint and distinct drafting and review provider IDs.

Update both READMEs when user-facing behavior changes. Write source comments in Japanese. Contributions are distributed under the project's [MIT license](LICENSE).
