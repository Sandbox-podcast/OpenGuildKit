# OpenGuildKit roadmap sync

The [project](https://github.com/orgs/Sandbox-podcast/projects/1/views/1) mirrors the issues in the [development plan](https://github.com/Sandbox-podcast/OpenGuildKit/issues/814). Edit the priority label and the **Blocked by** relationships on the issue. The next sync overwrites manual edits to **Priorité** and **Prérequis RFC** in the project.

- Exactly one of P1, P2 and P3 sets the priority. Removing the label clears the field. Conflicting or unsupported priorities leave the selection unchanged and fail the run.
- **Prérequis RFC** lists direct blockers in numeric order, including closed issues. Remove the relationship to remove the reference. An empty list becomes **Aucun**. A visible private blocker leaves the field unchanged and fails the run without publishing its details.
- The workflow reads all pages of project items. It only updates unarchived issues from this repository already in the project. It never adds issues, changes dates or edits issue relationships. Incomplete label or dependency lists abort the scan before any writes.
- If an unarchived item has no visible content, the workflow reports a partial sync and exits with an error. It counts unreadable items without logging their identifiers and still updates visible issues.

## Set up or renew access

1. In the repository settings, restrict the `roadmap-sync` environment to the `main` branch.
2. Create a [fine-grained access token](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens) owned by a member of Sandbox-podcast. Select Sandbox-podcast as resource owner, only OpenGuildKit as the repository, **Issues** read and **Organization projects** read and write. The latter permission covers organization projects. Use a short expiration, arrange renewal and obtain organization approval if required.
3. Save it as the environment secret `ROADMAP_PROJECT_TOKEN`. Keep the token out of logs, repository files and issue comments. The default repository token [cannot access the project](https://docs.github.com/en/issues/planning-and-tracking-with-projects/automating-your-project/automating-projects-using-actions).

## Verify and recover

After merge, open **Actions → Sync OpenGuildKit roadmap → Run workflow** on `main`. Leave the preview box checked to see the issue count, dependencies and pending fields. Clear it to apply. Run the preview again to check that no changes remain. Inspect failed runs for configuration problems or conflicting labels. Fix the source and rerun. Successful writes survive a later error and the next scan only writes remaining differences.

Priority label changes trigger a full scan. A scheduled scan at minutes 07, 22, 37 and 52 of each hour picks up dependency changes and new project items. GitHub may delay runs or disable schedules on inactive public repositories. Check **Actions** to resume a disabled workflow.
