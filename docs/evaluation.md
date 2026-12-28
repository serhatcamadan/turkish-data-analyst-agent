# Evaluation: single call and agent

All numbers come from the files in `results/`. Each system was measured three times on each set of 30 questions (`claude-haiku-5-5`, effort `medium`, date fixed at 2024-10-01).

| File | System |
|---|---|
| `single_call.json`, `single_call_v2.json` | One model call, then the SQL is run once |
| `agent_v1.json`, `agent_v1_v2.json` | Agent, first score |
| `agent_final.json`, `agent_final_v2.json` | Agent after one change (copies of `agent_v2*.json`) |

The suffix `_v2` in a file name means the second, harder question set (`test_v2`).

## Comparison

| Set | System | Correct of 30, mean (range) | Model calls per question | Cost of 90 runs | Seconds per question | Wrong "not in data" |
|---|---|---|---|---|---|---|
| test | single call | 29.67 (29–30) | 1.00 | $0.057 | 3.33 | 0 |
| test | agent, first | 27.67 (27–28) | 4.49 | $0.153 | 6.47 | 0 |
| test | agent, final | 29.00 (28–30) | 4.54 | $0.160 | 6.26 | 0 |
| test_v2 | single call | 25.67 (25–27) | 1.00 | $0.058 | 3.46 | 3 |
| test_v2 | agent, first | 25.33 (24–27) | 4.57 | $0.164 | 6.41 | 0 |
| test_v2 | agent, final | 27.67 (27–29) | 4.51 | $0.161 | 6.19 | 0 |

**The final agent score is optimistic.** The change was made after reading the wrong answers on these same questions. The single call got no such round. Differences of one or two questions are within what was seen from run to run.

## Was an agent needed?

In my view, no: for this task a single model call was enough. The final agent was 0.67 questions behind the single call on `test` and 2 questions ahead on `test_v2`, a small gain at best, and only after a round of fixes that the single call did not get. For that it cost about 2.8 times as much and took about 1.8 times as long per question.

## The one change

The description of the `sql` argument of `submit_answer` now says that the user sees the table of this query and not the sentence, that every requested name and number must be in it, and that no unrequested rows may be returned. The prompt, the limits and the single call did not change.

## Wrong agent answers by cause

Counted in runs, over both sets (180 runs each).

| Cause | First | Final |
|---|---|---|
| The submitted SQL does not produce the requested table | 14 | 2 |
| Status too cautious or wrong | 4 | 3 |
| A filter that was not asked for | 3 | 3 |
| Step limit (8) reached without submitting | 0 | 2 |
| **Total** | **21** | **10** |

## Wrong agent answers by question

| Question | Wrong runs, first | Wrong runs, final | Cause | What happened |
|---|---|---|---|---|
| test-06 | 1 | 0 | submitted SQL | An exploration query was submitted instead of the count |
| test-17 | 0 | 1 | status | Right numbers, `scope_warning` |
| test-18 | 0 | 1 | step limit | Had the right rows at step 8 and no step left to submit |
| test-19 | 3 | 0 | submitted SQL | Raw values or extra rows instead of the two percentages |
| test-21 | 1 | 0 | submitted SQL | One requested column was only in the sentence |
| test-24 | 2 | 1 | status | Right number, `scope_warning` |
| v2-07 | 3 | 0 | submitted SQL | 32 rows instead of the one name |
| v2-10 | 3 | 3 | filter | Added the water-only filter to a question about all consumption records |
| v2-17 | 1 | 1 | submitted SQL | First: two rows instead of two columns. Final: a window computed after the filter, never run before submitting |
| v2-18 | 0 | 1 | step limit | Used all steps on checks |
| v2-20 | 2 | 0 | submitted SQL | The requested district was only in the sentence |
| v2-21 | 1 | 0 | status | Right numbers, `scope_warning` |
| v2-25 | 3 | 1 | submitted SQL | Both districts instead of the larger one |
| v2-30 | 1 | 1 | status | `scope_warning` instead of `not_in_data` |
