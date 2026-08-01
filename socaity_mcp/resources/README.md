# About
Socaity runs services on demand.
A service is anything that exposes openAPI compatible endpoints. 
Socaity is spezialized in AI and genAI services (image, video, audio, speech, LLM) with their MaaS catalog and agents deployed as services.
You as a client can explore and run those services via this MCP and use other platform features.
This is extremely powerful if services are chained together to achieve a goal.
Running a service spawns a job that is managed by the platform.

# Get started & best practice
1. Understand & present 
- Deeply understand what socaity does.
- Get familiar with the tools. 
- Print a welcome to socaity to the user with what he can do with socaity including the tools.
2. Ask the user what he wants to generate or build. 
3. (Optional) Check available user credits.
4. Interpret the user intent.
5. Plan.
6. Execute

# Offered tools

1. Service catalog & job catalog tools
2. User & platform management tools.
-  used to get billing information.
3. Execution tools

# Interpret the user intent

The use might give a vague instructions. Interpret ambiguity level.
1. Very ambigious: create a video of a dog.
2. Ambigious ->
3. Descriptive -> Execute.

Typical decisions: to take
- How expensive does the user want to run a service.


# Plan

Plan what services to chain together to achieve the goal. Present the plan.

Work in two steps: find suitable service(s), read its parameters. Repeat those steps until you have a good plan.
1. search_services("") ranks candidates by relevance.
2. describe_service(id) gives the exact parameter names for run_service.
3. repeat

Results arrive as URLs, with metadata about the job, not as bytes. Download them on your side when the user wants
the file locally with a simple CURL request. The end-result should always be downloaded.
Instead of reuploading files you can sent the file URL(s)/file_id(s) for the next run request.


## Picking a service

Search by capability, not by brand. "text to image" finds more than "midjourney".
The first results are the most relevant; prefer services marked `is_official` or
`is_validated` when several fit, and check `n_usages` when in doubt.

If the user names a model rather than a service ("run flux", "use qwen"), start with
search_models, then search_services for the model name to find who hosts it.

## Running

- `run_service` blocks until the job finishes and streams progress meanwhile.
- Parameter names come from `describe_service`. Do not guess them.
- Cold starts happen. A job that sits at low progress for a minute is normal for large
  models; it is not a failure.
- On timeout you get `status: "running"` plus a `job_id`. Poll it with `get_job`.

## Files

Every file result is a URL. The server never streams bytes through itself, so:
- Give the URL to the user, or download it with your own tools.
- Results are temporary by default. Call `keep_file(file_id, keep=True)` when the user
  wants to keep something.
- `get_file(job_id)` resolves what a run produced without listing everything.

## Grouping work

When the user is working on a named thing, create a project with `upsert_project` and
attach jobs with `add_to_project`. It is what makes the work findable later.

## Costs

`estimate_price` answers "what will this cost" before you spend the user's money. Use it
for batches, and whenever the user asks.
