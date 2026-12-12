# durable-runner

A small durable execution engine for multi-step Python workflows, backed by Postgres. If the worker process dies in the middle of a workflow, the workflow can be resumed without repeating the steps that already finished.

This is a learning project. It runs a single worker and is not meant for production use.

## How it works

A workflow is an async Python function. Anything slow or with a side effect goes through `ctx.step`:

```python
@workflow
async def summarize_article(ctx, url, email):
    page = await ctx.step("fetch", fetch_page, url)
    summary = await ctx.step("summarize", summarize, page)
    await ctx.step("email", send_email, email, summary)
    return summary
```

- Starting a workflow inserts a row into the `workflows` table with status `pending`.
- A worker claims the row and calls the function with a fresh `Context`.
- Each `ctx.step` call gets the next position number (0, 1, 2, ...) and looks in the `steps` table for a saved result at that position. If there is one, it is returned and the step function is not called. If not, the function runs and its result is saved before the next step starts.
- If the worker dies, the run stays `running`. The next worker to start claims it and runs the function from the top. Steps already saved return instantly, and execution continues from the first unsaved step.

Step results and workflow inputs are stored as JSONB, so they must be JSON-serializable.

## Running it

Requires Python 3.12 and Docker.

```bash
docker compose up -d
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
set -a; source .env; set +a

python -m durable_runner.worker examples.summarize   # terminal 1
python -m examples.start                             # terminal 2
```

To see recovery, press Ctrl+C in the worker after the `[summarize]` line and before `[email]`, then start it again. Only the email step should run.

## Chaos test

`examples/chaos_test` starts N workflows of three steps each. Every real execution of a step inserts a row into a separate table, so repeated executions can be counted. The test then runs the worker as a subprocess and kills it with SIGKILL at random intervals, restarting it each time, until all workflows finish.

```bash
python -m examples.chaos_test.chaos_test 100
```

## Limitations

- **One worker only.** Starting a second worker would execute the same runs twice, because a `running` row is treated as left over from a crash. Safe parallel workers would need row locking, claim expiry and heartbeats, which are not implemented.
- **Steps are at-least-once.** A crash between a step finishing and its result being saved causes that step to run again. Steps with external side effects need to be safe to repeat.
- **No retries.** A step that raises an exception fails the run.
- **Workflow code must replay the same way.** The same steps must be reached in the same order. The engine checks step names against the saved ones and raises an error on a mismatch, but it does not catch every case.
- **No waiting for external input, no API, no dashboard.**
- **A run that crashes the worker every time is retried on every restart.** There is no attempt limit.

