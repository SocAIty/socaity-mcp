# About
Socaity runs services on demand.
A service is anything that exposes openAPI compatible endpoints. 
Socaity is spezialized in AI and genAI services (image, video, audio, speech, LLM) with their MaaS catalog and agents deployed as services.
You as a client can explore and run those services via this MCP and use other platform features.
This is extremely powerful if services are chained together to achieve a goal.
Running a service spawns a job that is managed by the platform.

Data model:
An AIModel is passive metadata describing model architecture, weight artifacts, parameter counts, capabilities, licenses, and benchmark scores. It contains no runtime address, execution logic, or infrastructure bindings, making direct execution impossible.
An Endpoint is a machine-readable API contract (operation_key, method, parameters, responses, standard_schema). HTTP operations also carry path. operation_key is the stable identity. Call a catalog operation with POST /services/v1/{service-slug}/{operation-key}.
A Service is the aggregate catalog root. Its `kind` is compute, connector (a third-party HTTP API such as GitHub) or agent. It encapsulates runtime bindings (`details[]`: address, contract, pricing SKU, optional hosting `deployment`), billing configuration, endpoints, and associated underlying AIModel entities. The active binding (`details[0]`) is what unpinned calls use. Pass that id as `details_id` to pin a run or workflow node. Calling a service operation provisions compute, routes payloads to the serving container, and spawns a platform Job.

Socaity enables you to go from intent to demo to production ready agents & services, software. Run your Busines logic we run the whole infrastructure iceberg.

# Guides
Full agent playbook and protocols are MCP resources (the server lists them). Read before planning or executing:
- resource://readme: get-started workflow, tool categories, planning, execution, files, projects.
- resource://ambiguity_resolution_protocol: scoring and action protocol when intent is underspecified.
- resource://plan_guide: workflow patterns and service-chaining for rough-to-fine planning.
