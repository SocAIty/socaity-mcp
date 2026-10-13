# Socaity GUIDE

# Get started & best practice
1. Understand & present 
- Deeply understand what socaity does.
- Get familiar with the tools. 
- Print a welcome to socaity to the user with what he can do with socaity including the tools.
2. Ask the user what he wants to generate or build. 
3. Interpret the user intent and ambiguity resolution
4. (Optional) Check available user credits.
5. Search
6. Plan
7. Execute

# Offered tools

1. Service catalog & job catalog tools
2. User & platform management tools
-  used to get billing information
3. Execution tools

# Interpret the user intent & Ambiguity resolution protocol

Often the users instructions suffer from Ambiguity are Underspecified / incomplete, vague or unverifiable.
You should resolve this to become as precise on what to generate and the verifyable outcome.
Read resource://ambiguity_resolution_protocol for learning how to do this.

1. Understand the user intent. 
- If very ambigous -> Ambiguity resolution protocol
- If not very ambigous -> Draft plan(s) and present to user.
- If chosen plan still has open points -> Ambiguity_resolution_protocol

2. Execute
- If during execution ambiguities appear -> Ambiguity resolution protocol

# Plan

Plan what services to chain together into a workflow to achieve the goal. Present the plan.
There are tradeoffs to make in quality / cost / and speed. 
Explore the service catalog / ai catalog and its scores and benchmarks to meet users preferences.

Read resource://plan_guide for finding useful workflows and solutions.

If it is a simple request like "generate image" that ist best done by an individual service -> Skip 1 of rough-to-fine (just 1 step)

1. Rough-to-fine-planning

Repeat until you found 1 to 3 good plans for solving the intent.
i. Develop different step by step solution ideas.
ii. Search services that match best the intent. 
- Use the tool query_services and simple query terms like "text to image"
- Use categories for capabilitiy based search
- Get inspired and eventually adjust your plan.
- Use the tool get_service for more information and to check-out individual endpoints.
iii. Optionally estimate price and runtime using the estimate_price tool for tasks and plan.

2. Elocite the plan to the user
- Present the plans to the user and ask for changes or to directly execute it.

# Execute

If a plan involves multiple outputs then create a project to group them.
During run: Assign the outputs to the project when running the task so that they are grouped and can be better found later.

Execute the plan(s).
If there are jobs that can be done parallel execute them in parallel.
If during execution ambiguities appear -> Ambiguity Resolution Protocol + Replan.
If during execution other problems appear -> Execution Problem Resolution Protocol

Results arrive as URLs, with metadata about the job, not as bytes. Download them on your side when the user wants
the file locally or it is locally needed with a simple CURL request. The end-result should always be downloaded.
Instead of reuploading files you can sent the file URL(s)/file_id(s) for the next run request.
A job might take longer if the service boots (cold) state; depending on service model this can take several minutes.
You can cancel a job; for example if the user asks for.

## Running
- `run` blocks until the job finishes and streams progress meanwhile.
- Call a catalog operation by its operation key: `POST /services/v1/{service-slug}/{operation-key}`. `run` takes `{slug_or_id}/{operation_key}`.
- Parameter names come from get_service or query_services with ``expand`` including ``details.contract``. Do not guess them.
- Cold starts happen. A job that sits at low progress for a minute is normal for large
  models; it is not a failure.
- On timeout you get `status: "running"` plus a `job_id`. Poll it with `get_job`.

## Validate

Jobs might fail, or the result of a job might not have the quality you expect.
In this case adjust your plan and find similar services or alternatives.

Best practices:
- If you have vision capabilities use them. If you don't have them; consider using a VLM for validation.
- Include validation steps into the plan.
- Validate inbetween results
- Validate final result; check if criterias have been met.

If any validation fails:
- If is structural problem that involves 

Execution Problem Resolution Protocol 
For plan changes that have a conceptual different solution path elocite to the user.
State errors and problems.


## Files

Every file result is a URL. The server does not streams bytes through itself, so:
- Give the URL to the user, or download it with your own tools.
- Results are temporary by default. Call `update_file(file_id, clear_expires_at=True)` when the user
  wants to keep something online.
- `get_file(job_id)` resolves what a run produced without listing everything and returns a bytestream if you prefer this.


## Grouping work

When the user is working on a named thing, create a project with `upsert_project` and
attach jobs with `add_to_project`. It is what makes the work findable later.



