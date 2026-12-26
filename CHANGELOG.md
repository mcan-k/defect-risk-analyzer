# Changelog

The release date of each version is on its [GitHub release](https://github.com/mcan-k/defect-risk-analyzer/releases).

## 1.0.0

The first release.

### What it does

- A risk score from 0 to 100 for each module, calculated from the recorded bugs with a fixed formula, not by an AI.
- Blind spots, patterns and possible duplicates in the bug history.
- AI analysis of a bug, a question or a list of bugs, with your own Groq or OpenAI key. Personal data is masked first, within the limits listed in [SECURITY.md](SECURITY.md#masking-before-an-external-call).
- A dashboard in English and Turkish, an optional API with a Jira webhook, and an example pull request report for GitHub Actions.
- A public demo with sample data.

### Changed since the copies before 1.0.0

- The dashboard and the API accept connections from this computer only. Docker's optional `webhook` service is the exception: it listens on the whole network.
- `BASLAT.bat` is now `START.bat`, and `DURDUR.bat` is now `STOP.bat`.
- An installation without a project folder keeps its settings and data in `.defect-risk-analyzer` in the home folder, no longer in the folder it was started from.
- The API keeps its own search index in `data/chroma_db_api`.
- `POST /webhook/jira` accepts what Jira Automation's "Send web request" sends. The instructions in the dashboard described a Jira screen that cannot send the API key.

### Fixed

- A key changed or cleared on the Settings page could be lost if you pressed Tab before saving. If you did that in an earlier copy, check the value there.
- The dashboard and the API could damage the search index they shared. If you ran both, stop them and delete `data/chroma_db` once; it is built again on the next start.

### Known limits

- Python 3.11 only.
- The current Jira sync and the webhook have not been tried on a live Jira site.
- Three packages have eight published vulnerabilities and no fixed version. This program does not use the affected code; the [list](.github/pip-audit-ignore.toml) gives the reason for each.
