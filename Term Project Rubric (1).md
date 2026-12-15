# Term Project Rubric&#32;

Dec 8, 2026

## Overview

The rubric totals 100 points across six criteria. Each criterion is scored on four levels: Excellent, Good, Basic, and Missing.

The assignment instructions must also state the must-have rule, the 10-minute limit, the everyone-speaks rule, and the AI-use disclosure rule.

## Criterion 1: Use Cases (10 points)

| Level | Points | Description |
| --- | --- | --- |
| Excellent | 10 | At least 4 use cases. Each lists the user (actor), the goal, the main steps, at least one error or alternative path, and the result. Each use case can be found in the demo. |
| Good | 8 | 3–4 use cases with actor, main steps, and result. Most can be found in the demo. One may lack an error path. |
| Basic | 5 | 2–3 use cases, or vague ones such as "user manages data." Few can be found in the demo. |
| Missing | 0 | No use cases, or they do not appear in the product. |

## Criterion 2: Working System (25 points)

| Level | Points | Description |
| --- | --- | --- |
| Excellent | 25 | Front end, back end, and database work together from start to finish on stored data. Input is validated and login/roles are checked on the server. The database has keys and constraints. Automated tests pass. The README lets someone set up the project from scratch. |
| Good | 19 | Every part works end to end. One or two gaps, such as validation only in the browser, partial tests, or unclear setup steps. |
| Basic | 12 | Parts work separately but the flow breaks in places. Some data is hardcoded or mocked. Little validation. |
| Missing | 0 | The front end, back end, or database is absent or does not run. |

## Criterion 3: AI Feature (15 points)

| Level | Points | Description |
| --- | --- | --- |
| Excellent | 15 | The AI performs a defined task inside a use case, and the team explains why it chose this approach. Output is checked against rules (format or content). Failures fall back safely. There is a measured result on a test set, such as accuracy, error rate, or response time. The API key is kept off the frontend. |
| Good | 11 | The AI performs a defined task with output checks and a fallback. Evaluation is informal, such as a few examples with no numbers. |
| Basic | 8 | The AI is a plain chat call with no output checks or fallback. Its purpose is only loosely connected to the use cases. |
| Missing | 0 | No AI feature, or it is shown but does not work in the demo. |

## Criterion 4: Monitoring and Alerting (20 points)

| Level | Points | Description |
| --- | --- | --- |
| Excellent | 20 | At least 3 metrics across system (e.g., response time, error rate), business (e.g., orders per day), and AI (e.g., AI response time, fallback rate) categories. Each has a threshold with a one-sentence reason. An alert fires live and the notification is received. The alert message includes the metric, value, and threshold. The team has written response steps for the alert. |
| Basic | 10 | The alert appears only in screenshots, or it fires but no notification arrives in the demo. |
| Missing | 0 | No monitoring, or no alert. |

## Criterion 5: Presentation and Demo (20 points)

| Level | Points | Description |
| --- | --- | --- |
| Excellent | 20 | Finishes within 10 minutes. The story flows: problem → use cases → system → AI → monitoring → demo. Every member speaks clearly about their part. The demo runs live without restarts, and every slide claim is shown. |
| Good | 15 | Finishes within 10 minutes. One member speaks briefly, or one slide claim is not shown. The demo has one minor problem that is recovered quickly. |
| Basic | 10 | Runs over time, or one member barely speaks. The demo is recorded or needs a major restart. Several claims are not supported by the demo. |
| Missing | 0 | No presentation, or no demo. |

## Criterion 6: AI-use disclosure (5 points)

| Level | Points | Description |
| --- | --- | --- |
| Basic | 5 | Submit one page listing the AI tools used, where they were used, and how the output was checked.&#32; |
| Missing | 0 | Missing disclosure costs 5 points. |

## Criterion 7: Design(5 points)

| Engaging Design | 5 | The UX/UI is intuitive, visually cohesive, and deeply engaging. Navigation is seamless, interactions are purposeful and responsive, and the design actively elevates the user experience. |
| --- | --- | --- |
| Simple Layout | 3 | The interface is functional and easy to follow, featuring a clean, basic structure, though the overall experience feels standard, static, or lacks interactive polish. |
| Very Primitive | 1 | The design is bare-bones, poorly structured, or difficult to navigate, showing minimal effort toward visual appeal or user engagement. |

## Rules to Put in the Assignment Instructions

Blackboard cannot apply these automatically, so state them in the assignment description and apply them when grading:

- **Must-haves:** Use cases, front end, back end, database, AI feature, monitoring, and a working alert. If any is missing or does not work in the demo, the total is capped at 50.
- **Time limit:** Presentation and demo must finish within 10 minutes. Anything after that is not graded.
- **Everyone speaks:** If a member does not speak, Criterion 5 is capped at 10.
- **AI-use disclosure:** Submit one page listing the AI tools used, where they were used, and how the output was checked. Missing disclosure costs 5 points.
