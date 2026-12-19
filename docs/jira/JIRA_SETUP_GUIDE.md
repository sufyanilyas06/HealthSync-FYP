# HealthSync — Jira Scrum Board & Sprint List Setup Guide

This guide walks you through importing [healthsync_jira_import.csv](healthsync_jira_import.csv) into **Jira Cloud** and configuring the **List View** to match your reference screenshot (grouped by Sprint with Epic, Assignee, Task Type, Status, Story Points, and Priority columns).

---

## What's Included in the CSV

Tailored directly from `MODULES_STATE.md`, `ARCHITECTURE.md`, and `docs/healthsync(P2).pdf` (**Group S26CS013 — HealthSync**):

| Sprint | Epic | Story Points | Tasks / Milestones |
|---|---|---:|---:|
| **Sprint 0** | `EP-00 System Architecture & DB Setup` | 10 | 7 (6 Tasks, 1 Milestone) |
| **Sprint 1** | `EP-01 Auth Profiles & QR Linking` | 11 | 7 (6 Tasks, 1 Milestone) |
| **Sprint 2** | `EP-02 OCR Pipeline & HITL Verification` | 21 | 7 (6 Tasks, 1 Milestone) |
| **Sprint 3** | `EP-03 Reference Standards & Trend Visualization` | 18 | 7 (6 Tasks, 1 Milestone) |
| **Sprint 4** | `EP-04 AI Triage Redundancy & Doctor Portal` | 24 | 8 (7 Tasks, 1 Milestone) |
| **Sprint 5** | `EP-05 Recommendations FCM Sync & Offline Cache` | 11 | 7 (6 Tasks, 1 Milestone) |
| **Sprint 6** | `EP-06 QA Testing UAT & Deployment` | 10 | 7 (6 Tasks, 1 Milestone) |
| **Total** | **7 Epics** | **105 pts** | **50 Items (+ 7 Epics = 57 rows)** |

**Team Assignees:** `Arham Zakir` (Scrum Master / ML / Web Portal), `Sufyan Ilyas` (Backend / OCR), `Umair Ali` (Mobile / Database).

---

## Step 1: Create Your Jira Cloud Scrum Project

1. Go to [https://www.atlassian.com/software/jira/free](https://www.atlassian.com/software/jira/free) and sign in to create your Jira site (e.g., `healthsync-fyp.atlassian.net`).
2. Create a new project:
   - Template: **Scrum**
   - Project type: **Company-managed** *(recommended — gives full External System CSV import with automatic Sprint & Status mapping)* or **Team-managed**
   - Name: `HealthSync`
   - Key: `HS`
3. Invite your teammates so Jira recognizes their names as Assignees:
   - Go to **Project Settings → Access → Add people** and invite **Arham Zakir**, **Sufyan Ilyas**, and **Umair Ali**.
4. *(Optional but recommended)* Before importing, replace the display names (`Arham Zakir`, `Sufyan Ilyas`, `Umair Ali`) in `healthsync_jira_import.csv` with their exact **Jira account email addresses** (or map them during import in Step 2).

---

## Step 2: Import the CSV into Jira

### Option A — Admin External System Import *(Recommended: imports Sprints, Epics, Parents, Status = Done, and Story Points all at once)*

1. Click the **Settings gear (⚙️)** in the top-right → **System**.
2. In the left sidebar under **Import and Export**, click **External System Import** → **CSV** *(if shown the new importer, click "Switch to the old experience" if you need `Issue Id` → `Parent` linking)*.
3. Upload `docs/jira/healthsync_jira_import.csv` and click **Next**.
4. Select **Import to Project:** `HealthSync (HS)` and click **Next**.
5. Map the CSV columns to Jira fields:

| CSV Column | Map to Jira Field | Check "Map field value"? |
|---|---|---|
| `Issue Id` | **Issue Id** | No |
| `Parent` | **Parent** | No |
| `Issue Type` | **Issue Type** | Yes (`Epic` → Epic, `Task` → Task) |
| `Summary` | **Summary** | No |
| `Sprint` | **Sprint** | No |
| `Assignee` | **Assignee** | Yes (map names to your 3 Jira users) |
| `Labels` | **Labels** | No *(gives `Task` and `Milestone` badges)* |
| `Status` | **Status** | Yes (`Done` → `Done`) |
| `Story Points` | **Story Points** *(or **Story point estimate** in Team-managed)* | No |
| `Priority` | **Priority** | Yes (`High` → High, `Medium` → Medium) |
| `Description` | **Description** | No |

6. Click **Next**, verify the mapped values on the confirmation screen, and click **Begin Import**.

### Option B — Quick Project-Level Import *(if you don't see External System Import)*

1. Inside your **HealthSync** project, open **All work** (or **Issues**) → click **`...`** (top-right) → **Import issues from CSV**.
2. Map the same columns above.
   - *Note:* The non-admin importer creates all issues in `To Do`. Right after import, select all issues → **Bulk Change → Transition Issues → Done** to mark them `Done` in one step.

---

## Step 3: Recreate the Exact Sprint Table View (from Your Screenshot)

Jira Cloud's **List** view can match your screenshot almost 1:1:

1. In your **HealthSync** project sidebar, click **List** *(if hidden, enable it in **Project Settings → Features → List**)*.
2. Click **Group** (top-right of the List view) → select **Sprint** so every Sprint (`Sprint 0` through `Sprint 6`) appears as a collapsible grouped section.
3. Click the **`+` (Columns)** button on the far right of the table header and enable these exact columns in order:
   1. **Summary** *(Name)*
   2. **Sprint**
   3. **Parent** *(shows `EP-00` .. `EP-06` Epic pills)*
   4. **Assignee**
   5. **Labels** *(shows `Task` / `Milestone` pills — acts as your Task Type column)*
   6. **Status** *(green `DONE` pill)*
   7. **Story Points** *(or **Story point estimate**)*
   8. **Priority** *(High / Medium)*
4. *(Optional)* Switch Jira to **Dark Mode** (**Profile picture → Theme → Dark**) to match the dark-theme look in your screenshot.

---

## Quick Troubleshooting

- **Don't see `Story Points` on Tasks?**
  - *Company-managed:* Go to **Project Settings → Issues → Screens**, open your project's Task screen, and add **Story Points**.
  - *Team-managed:* Go to **Project Settings → Issue types → Task**, drag **Story point estimate** into the fields list, and click **Save changes**.
- **Want a dedicated `Milestone` Issue Type instead of a Label?**
  - Go to **Project Settings → Issue types → Add issue type** → create `Milestone` (with a green icon), then filter `Labels = Milestone` and bulk-move those 7 Stakeholder Review tasks to Issue Type `Milestone`.
- **Want only Sprint 1 & Sprint 2 (like the screenshot)?**
  - Filter the List view to `Sprint in ("Sprint 1", "Sprint 2")` or remove the other sprint rows from the CSV before importing.
