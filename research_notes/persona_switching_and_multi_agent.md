# Persona switching and multi-agent frameworks

Research for the runtime (Nico), started 2026-11-24.
It answers two questions from the [meeting notes](../docs/meeting-notes-2026-11-19.md#open-questions):
how one agent "changes hats" per class, and how the main agent and its subagents should be built and talk to each other.
It is written for someone new to this, so it starts from the basics.

Nothing here is decided.
Section 8 is a proposal for Nico to accept, change, or reject.
No code in this note was run; it is read from the docs and the package source.

## 1. Words you need first

| Word | Meaning |
| --- | --- |
| Model call | One request to the LLM: a system prompt, the messages so far, and the list of tools. It returns text or tool calls. |
| System prompt | The instructions at the top of every model call. The model has no memory of its own, so the persona must be in here (or in the messages) on every call. |
| Tool | A Python function the model may ask to run, such as `read_file` or `search_web`. The code runs it, and the result goes back to the model as a message. |
| Agent | A loop: call the model, run the tools it asks for, add the results, call the model again, until it answers with no tool call. |
| Thread | One conversation. A checkpointer saves its messages and state under a `thread_id`, so the next turn picks up where it left off. |
| State | Data saved per thread, such as the messages and any fields you add (for example `class_id`). |
| Runtime context | Data you pass in on each call, such as the student's ID. The model doesn't see it; your code and tools read it. |
| Store | Long-term data shared across threads (in our case, MongoDB). |
| Middleware | Code that runs around each model call or tool call. It can change the system prompt or the tool list right before the call. This is the main hook for persona switching. |
| Subagent | A second agent that the main agent calls like a tool. It works in its own fresh context and returns only its final answer. |

The key idea: **a persona is just what is in the system prompt and the tool list for a model call.**
"Switching persona" means changing those two things before the next call.
Everything below is a different way to decide *when* and *how* to change them.

## 2. Do we need multiple agents at all?

Every source we read says to start with one agent and add more only for a clear reason.

- Anthropic: "we recommend finding the simplest solution possible, and only increasing complexity when needed" ([Building effective agents](https://www.anthropic.com/engineering/building-effective-agents), 2024-12-19).
- LangChain: "not every complex task requires this approach—a single agent with the right (sometimes dynamic) tools and prompt can often achieve similar results" ([Multi-agent overview](https://docs.langchain.com/oss/python/langchain/multi-agent)).
- Anthropic's own research system: multi-agent systems "use about 15× more tokens than chats", and agents use about 4×. Their multi-agent setup beat a single agent by 90.2% on their internal research eval, mainly on broad research questions that split into parallel parts ([Multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system), 2025-06-13).
- The same post says multi-agent is a poor fit when "all agents [need] to share the same context or involve many dependencies between agents".
- Cognition (makers of Devin) argued in 2025 that context should be shared and that each action carries hidden decisions, so splitting work across agents breaks easily. A 2026 follow-up reportedly says multi-agent works when "writes stay single-threaded": helpers can read and advise, but one agent makes the changes. We could not open cognition.ai from our sandbox, so this comes from search summaries, not the posts themselves.

LangChain lists three good reasons to split into several agents:

1. **Context management**: keep long tool output (web pages, big files) out of the main conversation.
2. **Distributed development**: different people build and own different parts.
3. **Parallelization**: run independent subtasks at the same time.

For us, reason 1 fits the deep researcher and artist, and reason 2 fits how you and Joseph split the work.
Persona switching does **not** need multiple agents; it is a prompt change.

## 3. The five multi-agent patterns

From the LangChain [multi-agent overview](https://docs.langchain.com/oss/python/langchain/multi-agent).
OpenAI's Agents SDK uses the same ideas under the names "agents as tools" and "handoffs" ([orchestration docs](https://github.com/openai/openai-agents-python/blob/main/docs/multi_agent.md)).

| Pattern | How it works | Who talks to the student | Good for |
| --- | --- | --- | --- |
| Subagents (also called supervisor) | The main agent calls other agents as tools and combines their answers | Only the main agent | Separate jobs with big outputs: research, making files |
| Handoffs | A tool call sets a state field (such as `active_agent` or `current_step`); the next model call uses a different prompt and tools | Whichever agent or mode is active | Switching mode in a conversation; **this is the persona-switch pattern** |
| Skills | One agent loads extra instructions on demand by reading a skill file | The one agent | Many specialties that don't need their own context, such as templates |
| Router | A classification step picks which agent(s) should answer, then results are merged | The router's output | One-off questions with clear categories |
| Custom workflow | You write the steps as a fixed LangGraph graph, and some steps may be agents | Whatever you design | Fixed pipelines, such as Joseph's intake and fact pipeline |

LangChain's cost comparison, from their own toy benchmarks:

| Pattern | One request | Same request again | Three-domain question |
| --- | --- | --- | --- |
| Subagents | 4 calls | 8 calls | 5 calls, about 9K tokens |
| Handoffs | 3 calls | 5 calls | 7+ calls, about 14K+ tokens |
| Skills | 3 calls | 5 calls | 3 calls, about 15K tokens |
| Router | 3 calls | 6 calls | 5 calls, about 9K tokens |

What to take from it: subagents cost one extra call each time because results go back through the main agent, but they keep big outputs out of the main context.
Handoffs and skills are cheap when the same mode continues across turns.

The older `langgraph-supervisor` library is no longer maintained; LangChain now points to the subagents pattern built with plain tools.
We got this from search results and the API reference summary, not from the migration page itself.

## 4. How persona switching can work: four options

Our setup from the meeting: `fall-2026/AGENTS.md` sets conventions, and `fall-2026/<class>/AGENTS.md` sets the class persona and wins over the semester file.

### Option A: one thread per class, persona fixed for that thread

The user flow already says "one repository and one chat per class".
So each class chat is its own thread, and the thread knows its `class_id` from the start.
Before each model call, middleware builds the system prompt from the semester file plus that class's file.
The persona never switches inside a thread; the student switches by opening another chat.

How in LangChain: the `@dynamic_prompt` middleware reads `request.runtime.context` (or the state) and returns the system prompt string ([context engineering docs](https://docs.langchain.com/oss/python/langchain/context-engineering)).

```python
from dataclasses import dataclass
from langchain.agents import create_agent
from langchain.agents.middleware import dynamic_prompt, ModelRequest

@dataclass
class Context:
    student_id: str
    class_id: str

@dynamic_prompt
def class_persona(request: ModelRequest) -> str:
    class_id = request.runtime.context.class_id
    semester = read_file("fall-2026/AGENTS.md")            # our helper, not LangChain's
    persona = read_file(f"fall-2026/{class_id}/AGENTS.md")
    return semester + "\n\nThe class file below overrides the semester file.\n\n" + persona

agent = create_agent(model, tools=[...], middleware=[class_persona], context_schema=Context)
agent.invoke({"messages": [...]},
             context=Context(student_id="s1", class_id="designing-ai-agents"),
             config={"configurable": {"thread_id": "s1:designing-ai-agents"}})
```

Pros: simplest; matches the planned UI; each class's history stays separate; easy to test.
Cons: the "main view" chat (no class picked) needs its own persona and a way to answer questions that span classes.

### Option B: one thread, a `switch_class` tool (handoffs, single agent)

The conversation can move between classes.
A tool such as `switch_class("designing-ai-agents")` returns a `Command` that sets `active_class` in state.
Middleware (`@wrap_model_call`) reads `active_class` before each model call and swaps the system prompt and the tools with `request.override(system_prompt=..., tools=...)`.
This is exactly the "single agent with middleware" form of handoffs in the [LangChain handoffs docs](https://docs.langchain.com/oss/python/langchain/multi-agent/handoffs), which LangChain recommends over separate agent graphs "for most handoffs use cases".

Pros: one chat can cover several classes; the switch is visible as a tool call in the trace.
Cons: the old class's messages stay in the history after a switch, so the model can mix up classes; one more thing to test.

### Option C: a separate agent per class, with handoffs between them

Each class is its own agent node in a LangGraph graph, and handoff tools jump between nodes (`Command.PARENT`).
LangChain warns this "require[s] careful context engineering": you must choose which messages pass between agents, or the history breaks.
For us it adds agents without adding anything Option B can't do, because only the prompt differs per class, not the toolkit.

### Option D: persona as a skill

The agent calls something like `load_skill("designing-ai-agents")` and the persona text arrives as a tool result.
This is cheap, but the persona lands in the message history instead of replacing the system prompt, so after two switches both personas are in the context.
Skills fit the artist's templates better than personas (section 6).

### About `AGENTS.md` layering

- The [AGENTS.md](https://agents.md) FAQ says: "The closest AGENTS.md to the edited file wins; explicit user chat prompts override everything."
  That rule is written for coding agents editing files, and secondary sources say tools apply it differently: some concatenate the files, others pick one.
- Deep Agents (section 5) **concatenates** the memory files in the order given. It does not drop the semester rules.
  So "class overrides semester" only holds if the prompt says it, for example a line like the one in the code above, with the class file placed last.
- The memory design also says a class's AI policy may only make rules stricter (memory-design section 9).
  Concatenating with a stated priority can't enforce that; a model may still follow a looser line.
  Enforcement would need code, such as the firewall or a fixed rules block that no `AGENTS.md` can change.

## 5. What Deep Agents gives us

[Deep Agents](https://docs.langchain.com/oss/python/deepagents/overview) is LangChain's ready-made harness on top of `create_agent`.
The latest on PyPI on 2026-11-24 is `deepagents` 0.7.41 (Python 3.11+).
The repo's earlier report already suggested it (`reports/Durable agent architecture research.md`).

Built in:

- File tools (`ls`, `read_file`, `write_file`, `edit_file`, `glob`, `grep`) over a pluggable **backend** (in memory, real disk, or a LangGraph store).
- A `task` tool that calls **subagents**, plus a default `general-purpose` subagent.
- `memory=["/path/AGENTS.md", ...]`: loads these files into the system prompt.
- `skills=[...]`: folders of `SKILL.md` files that load on demand.
- `permissions=[FilesystemPermission(...)]`: allow, deny, or `interrupt` (ask the student) per path for the built-in file tools; first matching rule wins.
- `interrupt_on`: pause for human approval before chosen tools.
- Summarization of long threads.

Each subagent is a dict with `name`, `description`, `system_prompt`, and optionally its own `tools`, `model`, `skills`, `permissions`, `interrupt_on`, `response_format` (JSON output for the parent), and `mode` (`"isolated"` by default, or `"fork"` to inherit the parent's conversation).
A subagent's `tools` list **replaces** the parent's tools.
So the scout can get read tools only, and each subagent can use a cheaper model.
Runtime context (such as `class_id`) is passed on to all subagents automatically.

Things we found in the source code (`deepagents/middleware/memory.py` and `graph.py`, 0.7.41) that matter for persona switching:

1. **Memory files load once per thread.** `before_agent` skips loading if `memory_contents` is already in state.
   So `memory=` can't switch persona in the middle of a thread (Option B).
   It is also a problem for Option A: a class thread lasts the whole semester, so an edit to `AGENTS.md` (by the student, or the generated "current context" block in memory-design 6.5) would not reach a thread that already started.
   (Added 2026-11-24.) So for either option, load the two files with our own middleware that reads them on every model call, not with `memory=`.
   This is read from the source and not yet tested; the first prototype should confirm it.
2. **The file paths are fixed when the agent is created.** To get per-class content you can either build the agent per class (a small factory function), or route a path such as `/class/` to a store namespace computed from the runtime context (`StoreBackend(namespace=lambda rt: (...))`, as in the [memory docs](https://docs.langchain.com/oss/python/deepagents/memory)).
3. **The default memory prompt tells the agent to edit its own memory files** with `edit_file` when it learns something.
   That clashes with Joseph's rules: the persona is edited only by the student, and playbook changes need approval (memory-design sections 4 and 6.5).
   To stop it, deny or `interrupt` writes to `**/AGENTS.md` with `permissions`.
   `create_deep_agent` doesn't let you change that memory prompt; you'd add `MemoryMiddleware(..., system_prompt=...)` yourself.
   That prompt also calls memory "reference material, not ... hidden system instructions", which is a useful injection defense to keep.
4. **Isolated subagents don't get the memory files.** Only `mode="fork"` subagents load them.
   So the artist won't know the class persona unless the main agent puts what it needs in the task, or the subagent reads the file.

Caveats: Deep Agents changes fast (features need versions such as 0.5.2 and 0.6.8, so pin one).
Its docs assume LangSmith deployment in places, such as `rt.server_info`.
We haven't checked how well GPT-4o follows its long built-in prompts.

## 6. Our draft subagents, mapped to these patterns

The roles come from the meeting; the fit and risks are a first read, not a decision.

| Draft role | Pattern that fits | Notes |
| --- | --- | --- |
| Main agent | The one agent the student talks to | Holds the persona (section 4); calls subagents through `task` |
| Scout | Subagent with read-only tools, or just read tools on the main agent | Matches "helpers read, one agent writes". If its output is short, a subagent may not be worth the extra call |
| Deep researcher | Subagent | The best fit: web pages are long, so isolate them and return a summary. Anthropic's lessons on task descriptions apply: give it "an objective, an output format, guidance on the tools and sources to use, and clear task boundaries" |
| Artist | Subagent that has **skills** (one skill per template: notes, quiz, code review) | Writes HTML files. Needs the class context passed in (finding 4 above) |
| Reviewer | Evaluator-optimizer loop (Anthropic), or a subagent that returns a structured verdict | Could check the artist's output and the "no graded work" rule |
| Chief of staff | Probably the main agent itself | In the subagents pattern the main agent already combines results; a separate combiner adds a call and passes context through one more hop. Worth deciding whether it's needed |
| Intake, fact pipeline, merge | Custom workflow (fixed code), not agents | Joseph's side; memory-design names these as steps on purpose |
| Firewall | Not an agent; a proxy every model call goes through | Joseph's side |

## 7. How the agents talk to each other

In all these frameworks, agents talk through **tool calls and their results**, not chat between agents.

- Main to subagent: the main agent writes a task description (the tool argument). The subagent sees only that, plus runtime context, unless it is a fork.
- Subagent to main: one final message, or JSON if you set `response_format`.
- Shared data: through files in the backend or the store (MongoDB), not messages. Joseph's memory API (`remember` / `recall` / `update_persona`) would be tools here.
- To the student: only the main agent, except approval prompts (interrupts), which any agent can raise and the webapp shows.

That is why the four contracts in the meeting notes matter: the tool-call shape and the permissions table are what the firewall sees.

## 8. A proposal to discuss (not a decision)

If you want a starting point, this is the smallest setup that matches the user flow:

1. Build the main agent with `create_deep_agent`, using `gpt-4o` or similar during development.
2. **Persona: Option A.** Use one thread per class (`thread_id` = student + class) and pass `class_id` in runtime context.
   Load the semester `AGENTS.md` and then the class `AGENTS.md` on every model call with our own middleware (finding 1 in section 5), with a line saying the class file wins.
   Deny or `interrupt` agent writes to `AGENTS.md`.
3. The main view (no class picked) is its own thread with a "home" persona that can look up any class's facts through the memory API.
   If students need to move between classes in one chat, add Option B later.
4. Start with one subagent (deep researcher), then add the artist with template skills.
   Add the others only when a test shows the main agent struggling without them.
5. Use stub memory tools and an allow-all firewall until Joseph's are ready, as planned.

The first build step could be a tiny prototype: two fake classes, two threads, and a check that each answers in its own persona and refuses to edit `AGENTS.md`.
That tests the riskiest part cheaply.

## 9. Open questions

| # | Question | Notes |
| --- | --- | --- |
| R1 | ~~Option A, B, or both for persona switching?~~ | Answered 2026-11-24: Option A (D14 in memory-design) |
| R2 | ~~Deep Agents (`create_deep_agent`) or plain `create_agent` with our own middleware?~~ | Answered 2026-11-24: Deep Agents (D13) |
| R3 | Is the chief of staff a separate agent or the main agent's job? | Section 6 |
| R4 | Which model per agent? | Subagents can each have their own; a cheaper one may do for scout and artist |
| R5 | Does the main-view persona see all classes' facts, or only summaries? | Affects the memory API and the permissions table |
| R6 | How is "a class policy can only make rules stricter" enforced? | Prompt order alone can't guarantee it (section 4); needs a decision with Joseph |
| R7 | ~~Who may edit the persona part of `AGENTS.md`, and how?~~ | Answered 2026-11-24 (D17): the agent proposes template slots, code renders and checks, the merge step writes. Student approval of each change is still open |

## 10. Sources and how deeply each was read

| Source | How it was read |
| --- | --- |
| LangChain docs: multi-agent overview, handoffs, subagents, skills; context engineering (`@dynamic_prompt`); Deep Agents memory, subagents, permissions | Read in full from the docs' source repo ([langchain-ai/docs](https://github.com/langchain-ai/docs), commit `947c908`, 2026-11-24), because docs.langchain.com was blocked from our sandbox |
| `deepagents` 0.7.41 source: `middleware/memory.py`, `graph.py`, `backends/store.py` | Read the parts on loading memory, subagent middleware, and namespaces |
| [Anthropic, Building effective agents](https://www.anthropic.com/engineering/building-effective-agents) | Read in full |
| [Anthropic, How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system) | Read in full |
| [OpenAI Agents SDK: handoffs](https://github.com/openai/openai-agents-python/blob/main/docs/handoffs.md), [orchestration](https://github.com/openai/openai-agents-python/blob/main/docs/multi_agent.md) | Read the opening sections from GitHub |
| [AGENTS.md](https://agents.md) | README and FAQ from its [GitHub repo](https://github.com/agentsmd/agents.md) |
| [Cognition, Don't build multi-agents](https://cognition.ai/blog/dont-build-multi-agents), and its 2026 follow-up | **Not read**; the site was blocked. Claims come from search summaries |
| LangChain `langgraph-supervisor` migration note | **Not read**; from search summaries |
| Persona-drift papers (for example [arXiv 2511.00222](https://arxiv.org/abs/2511.00222)) | Abstracts only, through search. They study role-play drift over long chats; not read closely |
