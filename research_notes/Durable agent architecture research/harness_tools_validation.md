# Agent harness, sub agents, tools, and Pydantic validation layer

How these notes were gathered (2026-10-29): every page below was fetched with WebFetch, which returns a model summary of the page, not the raw text. So "read" here means "read through a summary that was asked for exact API names". No page was read word for word. Two long pages were cut off at 100,000 characters (Deep Agents subagents, pydantic-settings), so their tails were not read. Pages that could not be fetched are listed in each Gaps section. API names below are as the docs gave them; check versions before relying on them, because several features need recent releases (for example `langchain>=1.3.14` for `ToolErrorMiddleware`, `deepagents>=0.7` for `delete`).

## LangChain agents: what create_agent provides, middleware, tools, response_format, checkpointer and thread_id

### Takeaway
`create_agent` is a small core (model, tools, system prompt, structured output, state, checkpointer). Nearly every feature this project needs comes from a middleware list: summarization, PII, human approval, retries, call limits, planning, sub agents, filesystem, and a shell with a Docker execution policy. A checkpointer plus a `thread_id` gives durable, resumable conversations, and human in the loop needs both.

### Cited Findings
- Import is `from langchain.agents import create_agent`. Documented parameters: `model` ("provider:model" string or model instance), `tools` ("pass any Python callable, LangChain tool, or tool dict"), `system_prompt` (string or `SystemMessage`), `response_format`, `state_schema` (an `AgentState` subclass), `context_schema`, `checkpointer`, `middleware` (list of instances), and `name` (useful when the agent is embedded as a subgraph) - [LangChain Agents](https://docs.langchain.com/oss/python/langchain/agents)
- `AgentState.messages` is "Append-only: new messages are added, never replaced"; custom state fields come from subclassing `AgentState` and passing `state_schema=` - [LangChain Agents](https://docs.langchain.com/oss/python/langchain/agents)
- Persistence: `checkpointer=InMemorySaver()` (from `langgraph.checkpoint.memory`) with `config = {"configurable": {"thread_id": ...}}`. The `thread_id` scopes message history and checkpoints, and reusing it keeps history across calls. A checkpointer is required for persistence, and LangSmith deployments provision one automatically - [LangChain Agents](https://docs.langchain.com/oss/python/langchain/agents)
- `context=` passes per run data (for example a user id) that tools and middleware read through `runtime.context` - [LangChain Agents](https://docs.langchain.com/oss/python/langchain/agents)
- Structured output is read from `result["structured_response"]` - [LangChain Agents](https://docs.langchain.com/oss/python/langchain/agents)
- Built-in middleware listed in the docs, with key parameters:
  - `ToolErrorMiddleware`: turns tool exceptions into error messages the model can read instead of ending the run. Needs `langchain>=1.3.14`.
  - `ToolRetryMiddleware` and `ModelRetryMiddleware`: exponential backoff. `max_retries` defaults to 2, plus `retry_on`, `backoff_factor`, `initial_delay`, `max_delay`, `jitter` and `on_failure`.
  - `ModelFallbackMiddleware`: switches to other models when the primary fails.
  - `SummarizationMiddleware`: `model` is required. Also `trigger`, and `keep`, which defaults to `("messages", 20)`.
  - `HumanInTheLoopMiddleware`: needs a checkpointer. Takes `interrupt_on` and `interrupt_mode`.
  - `ModelCallLimitMiddleware` and `ToolCallLimitMiddleware`: take `thread_limit`, `run_limit` and `exit_behavior`. The tool version also takes an optional `tool_name`.
  - `PIIMiddleware`: takes `pii_type`, `strategy`, `detector`, `apply_to_input`, `apply_to_output` and `apply_to_tool_results`.
  - `TodoListMiddleware`: adds the `write_todos` tool.
  - `LLMToolSelectorMiddleware`: takes `max_tools` and `always_include`.
  - `ProviderToolSearchMiddleware`: Anthropic and OpenAI only.
  - `ShellToolMiddleware`: takes `workspace_root`, `execution_policy`, `redaction_rules` and `env`.
  - `FilesystemMiddleware` and `SubAgentMiddleware`: both come from `deepagents`.
  - `RubricMiddleware`: beta. The agent grades itself against a rubric and iterates. Needs `deepagents>=0.6.5`.
  - `FilesystemFileSearchMiddleware`: Glob and Grep tools.
  - `ContextEditingMiddleware`: clears old tool outputs.
  - `LLMToolEmulator`: an LLM fakes tool results for testing.
  - Source: [Built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
- `PIIMiddleware` strategies are `'block'`, `'redact'` (default), `'mask'`, `'hash'`; built in types are `email`, `credit_card`, `ip`, `mac_address`, `url`; a `detector` can be a regex string, compiled regex, or a function returning `PIIMatch` dicts (`type`, `value`, `start`, `end`) - [Built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
- `ShellToolMiddleware` execution policies:
  - `HostExecutionPolicy` is the default and has full host access. It is meant for trusted environments such as a container the agent already runs in.
  - `DockerExecutionPolicy` "Launches a separate Docker container for each agent run, providing harder isolation".
  - `CodexSandboxExecutionPolicy` adds syscall and filesystem restrictions.
  - Redaction rules run after execution, so they do not stop exfiltration under the host policy.
  - Persistent shell sessions do not currently work with human in the loop interrupts.
  - Source: [Built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
- Human in the loop:
  - `interrupt_on` maps tool names to `True`, `False`, or an `InterruptOnConfig`.
  - `allowed_decisions` is drawn from `'approve'`, `'edit'`, `'reject'` and `'respond'`.
  - Resuming takes `Command(resume={"decisions": [{"type": "approve"}]})` with the same `thread_id`.
  - The docs say "Human-in-the-loop requires checkpointing to handle interrupts".
  - `when=` takes a predicate over a `ToolCallRequest`. Needs `langchain>=1.3.3`.
  - Source: [Human in the loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)
- `interrupt_mode` default conflict: the HITL page says the default is `"batched"` and that `"per_call"` needs `langchain>=1.4.6` ([Human in the loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)). The middleware table, as summarized, only described `"per_call"` and did not state a default ([Built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)).

### Inferences
- A plausible middleware stack for this project:
  - `SummarizationMiddleware` or `ContextEditingMiddleware`, for long running threads.
  - `PIIMiddleware` with a custom `detector` function that calls the Laya model. The documented function signature returns `PIIMatch` dicts, so a small model fits there with no custom middleware class.
  - `ModelRetryMiddleware`, `ToolRetryMiddleware` and `ToolErrorMiddleware`, for fault tolerance.
  - `ModelCallLimitMiddleware` and `ToolCallLimitMiddleware`, so an unattended nightly job cannot loop forever or run up cost.
  - `HumanInTheLoopMiddleware` on risky tools.
- For "runs commands in a Docker sandbox", `ShellToolMiddleware(execution_policy=DockerExecutionPolicy(...))` is the documented path in core LangChain. This matters because the Deep Agents sandbox list has no local Docker backend (see the next section).
- An always on agent needs a persistent checkpointer, not `InMemorySaver`. The docs say a persistent saver is for production but this run did not fetch which saver classes exist (see Gaps).

### Gaps
- The exact constructor arguments of `DockerExecutionPolicy` (image, network, mounts) were not on the fetched page.
- Which persistent checkpointer classes to use (for example Postgres or SQLite savers) was not fetched in this run.
- The custom middleware page (`@wrap_tool_call`, `before_model` and similar hooks) was not fetched, beyond a mention on the tools page.

## Deep Agents: what it includes and whether it fits "ready built with tools and sub agents"

### Takeaway
Deep Agents (`create_deep_agent`) is LangChain's prebuilt harness. It ships a virtual filesystem, a `task` tool for sub agents, `AGENTS.md` long term memory, path permissions, human in the loop, and pluggable sandbox backends. That is a close match for "ready built with tools and sub agents". The one mismatch is that its sandbox list is hosted providers, not a local Docker container.

### Cited Findings
- `create_deep_agent(model=..., tools=[...], system_prompt=...)`, also taking `middleware=`, `permissions=`, `memory`, `interrupt_on` - [Deep Agents overview](https://docs.langchain.com/oss/python/deepagents/overview)
- Built in filesystem tools: `ls`, `read_file`, `write_file`, `edit_file`, `delete` (`deepagents>=0.7`, hidden when the backend cannot delete), `glob`, `grep`, and `execute` (sandbox backends only) - [Deep Agents overview](https://docs.langchain.com/oss/python/deepagents/overview)
- Planning is opt in: "Starting in v0.7 task planning is opt-in only"; `write_todos` comes from `TodoListMiddleware` with statuses `'pending'`, `'in_progress'`, `'completed'` - [Deep Agents overview](https://docs.langchain.com/oss/python/deepagents/overview)
- Long term memory is `AGENTS.md` files passed via `memory`, always loaded, and the agent can update them. The memory section names `StateBackend`, `StoreBackend` and `FilesystemBackend` - [Deep Agents overview](https://docs.langchain.com/oss/python/deepagents/overview)
- `permissions=` rules take `operations` ("read"/"write"), `paths` (globs) and `mode` ("allow"/"deny"). The first match wins and unmatched operations are allowed. Permissions do not apply to sandbox backends - [Deep Agents overview](https://docs.langchain.com/oss/python/deepagents/overview)
- Sub agents:
  - The `task` tool runs sub agents synchronously by default. Async sub agents can be launched, checked, updated and cancelled.
  - The default mode is `mode: "isolated"`. `"fork"` inherits the parent's history.
  - A `general-purpose` sub agent is included by default.
  - Source: [Deep Agents overview](https://docs.langchain.com/oss/python/deepagents/overview)
- Sub agent spec keys:
  - `name` (required) and `description` (required).
  - `system_prompt`, which is required in isolated mode because the main prompt is not inherited.
  - `mode`, `tools` (which replaces inherited tools entirely) and `model`.
  - `middleware`, which is not inherited in isolated mode.
  - `interrupt_on`, which needs a checkpointer.
  - `skills`, `response_format`, and `permissions` (which replace the parent's).
  - A `CompiledSubAgent` (`name`, `description`, `runnable`) wraps any compiled graph that has a `"messages"` state key.
  - Source: [Deep Agents subagents](https://docs.langchain.com/oss/python/deepagents/subagents)
- Only the sub agent's final result returns to the main agent and its intermediate tool calls stay out of the main context, which the docs call the main reason to use sub agents - [Deep Agents subagents](https://docs.langchain.com/oss/python/deepagents/subagents)
- Setting `response_format` on a sub agent returns its result to the parent as JSON in the `ToolMessage` content. Needs `deepagents>=0.5.3` - [Deep Agents subagents](https://docs.langchain.com/oss/python/deepagents/subagents)
- Sandbox backends:
  - They implement `SandboxBackendProtocolV2` and add `execute`.
  - The listed providers are `LangSmithSandbox`, `DaytonaSandbox` (`langchain-daytona`), `E2BSandbox`, `ModalSandbox`, `RunloopSandbox`, `VercelSandbox`, `AgentCoreSandbox`, `DatabricksSandbox` and `OpenShellSandbox`.
  - No local Docker sandbox is listed. Docker appears only in a Dockerfile example for the "agent in sandbox" pattern.
  - Source: [Deep Agents sandboxes](https://docs.langchain.com/oss/python/deepagents/sandboxes)
- Sandbox security guidance:
  - "Never put secrets inside a sandbox". Keep secrets in tools outside the sandbox instead.
  - Sandboxes do not stop prompt injection.
  - An agent can exfiltrate over HTTP or DNS unless the network is blocked. Modal's `blockNetwork: true` is one example.
  - "Treat everything produced inside the sandbox as untrusted input".
  - Source: [Deep Agents sandboxes](https://docs.langchain.com/oss/python/deepagents/sandboxes)

### Inferences
- Building on `create_deep_agent` instead of assembling `create_agent` plus middleware probably saves the most time for two students in six weeks. Filesystem, sub agents, memory and permissions are already wired. The open question is the sandbox.
- There are two ways to get Docker execution:
  - (a) Run the whole agent process inside a container and use a filesystem or host style backend. This is the "agent in sandbox" pattern.
  - (b) Use core LangChain's `ShellToolMiddleware` with `DockerExecutionPolicy` as an extra middleware.
  - Writing a custom `SandboxBackendProtocolV2` backend for Docker looks small, because providers "must implement one method: `execute()`". That still needs a check against the protocol page.
- The `AGENTS.md` memory file is a natural home for the self improvement "playbook", but it is always loaded and the agent can edit it. That makes it a persistence point for prompt injection, which argues for the Pydantic gate in the next section.

### Gaps
- The `CompositeBackend` routing API was not described on the pages fetched.
- The async sub agents page was not fetched.
- The subagents page was truncated at 100,000 of 105,078 characters.
- The `SandboxBackendProtocolV2` method signatures were not fetched.
- The Deep Agents GitHub repo was not consulted.

## Pydantic: core API, how LangChain uses it, where this project should validate, and what happens on failure

### Takeaway
Pydantic v2 (docs show v2.14.1) gives typed models (`BaseModel`), custom checks (`field_validator`, `model_validator`), no coercion (strict mode), rejection of unknown keys (`extra='forbid'`), validation for non model types (`TypeAdapter`), schema export (`model_json_schema`), and typed config (`pydantic-settings`). LangChain uses Pydantic models for tool argument schemas and for `response_format`. With `ToolStrategy`, a validation failure goes back to the model as a `ToolMessage` so it can retry.

### Cited Findings
- The docs page reads "Documentation for version: v2.14.1". `ValidationError` carries `e.errors()`. Pydantic runs in lax mode, which coerces, or strict mode, "where data is not converted" - [Pydantic get started](https://pydantic.dev/docs/validation/latest/get-started/)
- `model_validate()` takes Python data and accepts an `extra` override. `model_validate_json()` takes a JSON str or bytes. `model_dump()`, `model_dump_json()` and `model_json_schema()` serialize - [Pydantic models](https://pydantic.dev/docs/validation/latest/concepts/models/)
- On extra data, the docs say "By default, Pydantic models won't error when you provide extra data, and these values will simply be ignored". `'forbid'` means "Providing extra data is not permitted". `frozen=True` raises "Instance is frozen" on assignment, but this is not deep immutability - [Pydantic models](https://pydantic.dev/docs/validation/latest/concepts/models/)
- There are four ways to turn on strict mode: `strict=True` per call, `Field(strict=True)`, `Strict()`/`StrictInt` and friends, and `ConfigDict(strict=True)`. In strict mode `'123'` fails for `int`. "strict mode is looser when validating from JSON", so for example dates still accept strings - [Pydantic strict mode](https://pydantic.dev/docs/validation/latest/concepts/strict_mode/)
- Validators:
  - `AfterValidator`, `BeforeValidator`, `PlainValidator` and `WrapValidator` work through `Annotated` or `@field_validator(..., mode=...)`. `'after'` is the default mode.
  - `@model_validator` supports `after`, `before` and `wrap`. An after validator must return the instance.
  - Raise `ValueError` or `PydanticCustomError`. Avoid `assert`, because `-O` skips it.
  - `info.context` is filled by `model_validate(data, context={...})`.
  - Source: [Pydantic validators](https://pydantic.dev/docs/validation/latest/concepts/validators/)
- `TypeAdapter(list[User])` with `validate_python` and `dump_json` covers types that are not models. The docs say to "create a `TypeAdapter` for a given type just once and reuse it", and not to use it as a field annotation - [Pydantic TypeAdapter](https://pydantic.dev/docs/validation/latest/concepts/type_adapter/)
- `model_json_schema(mode='validation'|'serialization')` and `TypeAdapter(...).json_schema()` export schemas. `Field(description=..., title=..., examples=...)` flows into the schema - [Pydantic JSON Schema](https://pydantic.dev/docs/validation/latest/concepts/json_schema/)
- pydantic-settings:
  - `BaseSettings` fills unset fields from the environment.
  - `SettingsConfigDict` takes `env_prefix`, `env_file` and `secrets_dir`. "environment variables will always take priority over values loaded from a dotenv file". A missing `secrets_dir` only warns.
  - `env_nested_delimiter='__'` builds nested values.
  - Values that are not valid JSON for complex types raise `SettingsError`. Defaults are validated by default.
  - `SecretStr` appears in the examples.
  - Source: [pydantic-settings](https://pydantic.dev/docs/validation/latest/concepts/pydantic_settings/)
- LangChain tools:
  - `@tool` uses the docstring as the description and the type hints, which are required, as the schema.
  - Complex inputs use `@tool(args_schema=SomeBaseModel)` with `Field(description=...)`.
  - A `runtime: ToolRuntime` parameter, "hidden from the model", gives `runtime.state`, `runtime.context` and `runtime.store`. `config` and `runtime` are reserved names.
  - Tools can return a `Command(update=...)`, which must include a `ToolMessage` with the matching tool call id. `return_direct=True` is also available.
  - Source: [LangChain tools](https://docs.langchain.com/oss/python/langchain/tools)
- Structured output:
  - `response_format` accepts `ToolStrategy`, `ProviderStrategy`, a bare schema type, or `None`.
  - With a bare type, LangChain picks `ProviderStrategy` when the provider supports native structured output and `ToolStrategy` otherwise.
  - Accepted schemas are a Pydantic `BaseModel` (returns a validated instance), a dataclass or `TypedDict` (returns a dict), or a JSON Schema dict. The dict needs `title` and `description` and must be wrapped explicitly.
  - Only `ToolStrategy` accepts union types.
  - Source: [Structured output](https://docs.langchain.com/oss/python/langchain/structured-output)
- On validation failure with `ToolStrategy`, "invalid output is reported back to the model in a `ToolMessage` so it can correct itself". `handle_errors` can be:
  - `True` (default): send the default message.
  - A `str`: send that fixed retry text.
  - An exception type or tuple of types: retry only for those, raise others.
  - A `Callable[[Exception], str]`: build the message.
  - `False`: raise.
  - The exception classes are `StructuredOutputValidationError` and `MultipleStructuredOutputsError`, from `langchain.agents.structured_output`.
  - Source: [Structured output](https://docs.langchain.com/oss/python/langchain/structured-output)
- `ProviderStrategy(schema, strict=None)`. `strict` turns on strict schema adherence where the provider supports it, such as OpenAI and xAI. Needs `langchain>=1.2` - [Structured output](https://docs.langchain.com/oss/python/langchain/structured-output)
- For exceptions inside tool bodies, `ToolErrorMiddleware` or a `@wrap_tool_call` hook converts them into a `ToolMessage` the model can read ([Built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in); [LangChain tools](https://docs.langchain.com/oss/python/langchain/tools)). `ToolRetryMiddleware` retries with backoff ([Built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)).

### Inferences
These map the cited mechanisms onto the six places the brief asks about. They are design suggestions, not documented recipes.
- **Tool inputs:** each tool gets an `args_schema` `BaseModel` with `ConfigDict(extra='forbid')` and `Field` descriptions. Descriptions double as the model facing schema. Allowlists such as permitted paths, command prefixes or email domains go in `field_validator`s, so that a bad argument fails inside the tool layer before anything runs. Keep `ToolErrorMiddleware` on so the failure goes back to the model and does not crash the run.
- **Tool outputs:** validate with a model or a reused `TypeAdapter` before returning, especially for web and email tools whose content is untrusted. Treat sandbox output as untrusted, as the sandbox docs say.
- **Structured LLM output:** use `response_format=SomeModel`. Prefer `ProviderStrategy` with `strict=True` where the provider supports it, otherwise `ToolStrategy` with a `handle_errors` callable that gives a short, specific correction. Pair it with `ModelCallLimitMiddleware` so retries are bounded.
- **Telemetry records:** use a frozen `BaseModel` with `extra='forbid'`, written with `model_dump_json()`. Redact through the PII detector before writing.
- **Curator playbook edits:** this is the most important gate. The Curator should emit a typed `PlaybookEdit` model through `response_format`. Example fields are an operation enum, a target section, bounded length text, and a source run id. `field_validator`s reject instruction like content, URLs and length outliers, and a `model_validator` checks the edit against the current playbook (for example via `info.context`). The `AGENTS.md` file should be written only by a deterministic function that accepts a validated `PlaybookEdit`, never by the agent's own `write_file`/`edit_file`. Deep Agents `permissions=` can deny agent writes to that path, though permissions do not apply to sandbox backends. Validation catches malformed or out of policy edits, but it cannot detect a well formed but malicious sentence. A human approval step, or a diff log reviewed before the next run, is still needed.
- **Config and secrets:** use one `BaseSettings` class with `env_prefix`, `SecretStr` for API keys, and `secrets_dir` for mounted secrets. Load it once at startup so a bad config fails fast. Keep secrets out of the sandbox, as the sandbox docs say.
- **Messages between sub agents:** give each sub agent a `response_format` so the parent receives JSON (`deepagents>=0.5.3`). The parent then validates it with `model_validate_json` before acting.
- **Failure policy summary:** structured output gets retried by the model through a `ToolMessage` (`handle_errors`). Tool exceptions become an error `ToolMessage` (`ToolErrorMiddleware`) or a retry with backoff for transient faults (`ToolRetryMiddleware`). Config errors fail fast at startup. Curator edits are rejected and logged, never retried into the live playbook.
- Watch strict mode: with JSON input it is looser, for example date strings pass. Tool arguments arrive from the model as JSON, so strict does not mean "no strings".

### Gaps
- How LangChain reports a tool call whose arguments fail `args_schema` validation, before the tool body runs, was not on the tools page. It is unknown whether this produces an error `ToolMessage` by default or raises.
- How `SecretStr` masks values in `repr`/logs was not on the settings page as summarized, and the page was truncated at 100,000 of 126,658 characters. Check the API reference.
- `TypeAdapter.validate_json` and `json_schema` signatures were not on the TypeAdapter page. `json_schema()` usage does appear on the JSON Schema page.
- Observation, not a cited finding: the WebFetch summarizer reported that two pydantic.dev pages contained embedded instructions for agents (to append `intent`, `stack`, `harness` query parameters to URLs), and it ignored them. This was not verified against the raw page.

## Multi agent orchestration patterns

### Takeaway
LangChain's multi agent docs name five patterns: Subagents (a supervisor that calls sub agents as tools), Handoffs, Skills, Router, and Custom workflow. They also say a single agent with the right tools often matches a multi agent setup. The Smithers patterns catalog loaded but its pattern names were not in the fetched content, and the Wayback copy could not be fetched.

### Cited Findings
- **Subagents:** "A main agent coordinates subagents as tools". Good for parallel work, many tools, or specialized long prompts. Sub agents are stateless, which adds one extra model call per request and gives weak direct user interaction - [LangChain multi agent](https://docs.langchain.com/oss/python/langchain/multi-agent)
- **Handoffs:** "Tool calls update a state variable that triggers routing or configuration changes". Execution is sequential, which suits direct user interaction and repeat requests (2 calls on turn 2) but not parallel research - [LangChain multi agent](https://docs.langchain.com/oss/python/langchain/multi-agent)
- **Skills:** "Specialized prompts and knowledge loaded on-demand" with one agent in control. A loaded skill is reprocessed on later calls, which reaches about 15K tokens in the multi domain example - [LangChain multi agent](https://docs.langchain.com/oss/python/langchain/multi-agent)
- **Router:** "A routing step classifies input and directs it to one or more specialized agents". It is stateless and does not support multi hop - [LangChain multi agent](https://docs.langchain.com/oss/python/langchain/multi-agent)
- **Custom workflow:** a bespoke LangGraph flow that mixes deterministic logic with agents, and can embed the other patterns as nodes - [LangChain multi agent](https://docs.langchain.com/oss/python/langchain/multi-agent)
- The docs say a single agent with the right dynamic tools and prompt can often match a multi agent setup, and that patterns can be combined - [LangChain multi agent](https://docs.langchain.com/oss/python/langchain/multi-agent)
- The live patterns.smithers.sh page loaded as "Orchestration Patterns, part of the Smithers Field Guide (2026)". It is a visual catalog of control flow Primitives, Composites, and Use cases, citing the @smthrs/flow and @smthrs/patterns packages. No individual pattern names were in the fetched content, likely because they render as inline SVG or client side - [Smithers Orchestration Patterns](https://patterns.smithers.sh/)
- The archive copy https://web.archive.org/web/20260810154704/https://patterns.smithers.sh/ could not be fetched: the tool returned "Claude Code is unable to fetch from web.archive.org".

### Inferences
- For this project, a Subagents (supervisor) pattern via Deep Agents' `task` tool fits the interactive assistant, because it gives context isolation and per sub agent tool lists. The nightly self improvement routine fits a Custom workflow better: a deterministic LangGraph pipeline (gather traces, reflect, then Curator emits a `PlaybookEdit`, then validate, then approve or log) rather than a free running agent. That keeps the unattended path bounded.
- Given the docs' own caution, start with one agent plus a small number of sub agents, for example a researcher with web tools and an executor with the sandbox. Add more only when context or tool count demands it.

### Gaps
- The Smithers pattern names and descriptions are unknown. Fetching the page's sub sections or the @smthrs/patterns package source might recover them.
- The per pattern LangChain pages, for exact handoff tool APIs and `Command`-based routing, were not fetched. The overview did not name those APIs.

## Tools for an always on assistant and per tool permission scoping

### Takeaway
The docs give several permission levers that stack: per sub agent tool lists, Deep Agents path `permissions=`, human approval per tool (`interrupt_on`), call limits per tool (`ToolCallLimitMiddleware`), PII filters on tool results, and sandbox isolation for shell. No fetched source gave a canonical tool list for an always on assistant, so the tool set below is inference.

### Cited Findings
- The sub agent `tools` list replaces inherited tools entirely, and the docs advise keeping it minimal. Sub agent `permissions` replace the parent's - [Deep Agents subagents](https://docs.langchain.com/oss/python/deepagents/subagents)
- Path permission rules (read/write, globs, allow/deny, first match wins) do not apply to sandbox backends. Unmatched operations are allowed by default - [Deep Agents overview](https://docs.langchain.com/oss/python/deepagents/overview)
- `ToolCallLimitMiddleware(tool_name=..., thread_limit=..., run_limit=..., exit_behavior=...)` caps one named tool. `PIIMiddleware(apply_to_tool_results=...)` filters tool output. `LLMToolSelectorMiddleware(max_tools, always_include)` narrows the visible tools per call - [Built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
- `interrupt_on` can set allowed decisions per tool, and `when=` can interrupt conditionally on the call - [Human in the loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)
- Shell isolation goes through `DockerExecutionPolicy`. Redaction does not stop exfiltration under the host policy - [Built-in middleware](https://docs.langchain.com/oss/python/langchain/middleware/built-in)
- In a sandbox: no secrets, block the network where possible, and treat output as untrusted - [Deep Agents sandboxes](https://docs.langchain.com/oss/python/deepagents/sandboxes)
- `ToolRuntime` with `runtime.context` hides per run identity such as a user id from the model, so tools can scope actions by it - [LangChain tools](https://docs.langchain.com/oss/python/langchain/tools)

### Inferences
- **Suggested tool set and scope:**
  - Filesystem (Deep Agents built-ins), with write permission denied on the playbook, config and secrets paths.
  - Sandbox shell (`execute` or `ShellToolMiddleware` with Docker), with no network by default and no secrets mounted.
  - Web search and fetch, read only, with results passed through PII redaction and treated as untrusted.
  - Calendar and email, split into read tools and write tools. Read tools such as `list_events` and `search_threads` run without approval. Write tools such as `send_message` or `create_event` sit behind `interrupt_on` with `allowed_decisions=["approve","edit","reject"]` and a low `ToolCallLimitMiddleware` cap.
  - A memory or playbook tool that only accepts a validated `PlaybookEdit`.
- During unattended runs such as the nightly job, no human can approve. So the nightly graph should simply not be given the outward facing write tools, which means scoping by tool list rather than by approval.
- **Feasibility for two students in six weeks:** using `create_deep_agent` plus documented middleware and a Pydantic schema module looks feasible. Riskier pieces:
  - A custom Docker sandbox backend.
  - Calendar and email OAuth integration.
  - A durable scheduler and checkpointer for cloud deployment. That is likely covered by the separate interface and operations notes, not here.
  - A well trained Laya PII detector.
  - A sensible tracer bullet is one agent, one sandbox tool, a persistent checkpointer, PII middleware with regex detectors, and the Pydantic `PlaybookEdit` gate. Calendar and email would come last.

### Gaps
- No fetched source covered calendar or email tool integrations for LangChain (for example Google toolkits) or OAuth scoping. Not researched in this run.
- No fetched source gave a recommended tool list for always on assistants. The list above is inference only.
