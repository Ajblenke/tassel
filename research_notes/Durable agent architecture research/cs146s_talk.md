# Stanford CS146S talk: "How always on agents work"

Source: [YouTube L1OBRtfPS34](https://www.youtube.com/watch?v=L1OBRtfPS34), about 45 minutes, read from YouTube's automatic captions on 2026-10-29.
Timestamps are `[mm:ss]` from the caption file and mark the start of the caption block that holds the point, so a point can sit up to about 30 seconds later than its stamp.
Quotes are copied from the captions, so wording errors in them belong to the captioner, not the speaker.
The captions do not name Stanford or CS146S; the course link comes from the video title reported in `scheduler_and_durability.md`, and the speaker's references to what students "built" in "week one" and "the last lecture" fit a course setting.

## 1. Speaker and structure

The speaker introduces himself only as "Lee" `[00:00]`.
He says some of what he covers is "in progress we're working on at SpaceX" `[00:00]`, calls the product "Grokbot" `[18:15]`, and says the "delete the product" principle comes from his time "at Cursor uh and now uh at SpaceX" `[37:25]`.
The surname Robinson and the "formerly of Vercel" detail come from the secondary blog post cited in `scheduler_and_durability.md`, not from the captions.

Timestamped outline, using the chapter names reported from the speaker's X post (Digg repost), which the captions match:

- `[00:00]` Introduction: from a harness that dies when "you close your laptop" to an agent that runs on a server, survives crashes, has its own computer, and "knows when to be quiet".
- `[02:13]` How we got here: four eras, copy and paste from ChatGPT, terminal coding agents, dedicated apps with parallel agents, and now always on agents; steering instead of queuing prompts `[04:24]`; auto review `[04:57]`; texting as the interface `[05:28]`.
- `[06:01]` What changed in the models, "I'll go over six": long instruction following with compaction, sub agents `[06:35]`, better tool calling `[07:09]`, full computers and computer use `[07:41]`, files as memory `[08:14]`, and learning skills and routines from demonstration `[08:14]` to `[09:52]`.
- `[09:52]` Inside an always on agent ("part three"): sleep and wake of server and computer, triggers and a router `[10:58]`, the Firecracker computer `[12:04]`, the server and its queue `[13:12]`, thin client and thick server `[13:47]`, message delivery `[15:29]`, job queue versus durable workflow and Temporal `[16:02]`, message priority and batching `[17:10]`.
- `[17:42]` The harness: one `send to user` tool `[18:15]`, rich client rendering `[18:48]`, dynamic tool discovery `[19:54]`, the cheapest option first ladder `[21:34]`, three ways to read the computer `[22:06]`, main agent and helpers `[23:12]`, engineering tidbits `[24:52]`, security `[26:29]`.
- `[27:01]` Context engineering: prompt caching `[27:34]`, long outputs to files and screenshots to helpers `[28:39]`, cache misses as bugs `[29:44]`, fixed prompt order and cache warming `[30:17]`, compaction `[31:26]`, memory layers `[32:33]`.
- `[34:08]` Where this is going: training stages and harness specific training `[34:08]`, latency for the main agent versus helpers `[35:46]`, the inner eval loop and outer training loop `[35:46]` to `[37:25]`, "delete the product" `[37:25]`, predictions for the next 6 to 12 months `[38:31]`, open problems `[40:13]`, the new primitives `[41:51]`.
- `[42:56]` Takeaways: system design matters more than ever, build your own version, learn how LLMs work; the talk ends at about `[45:06]` with no recorded question period.

## 2. Building blocks the talk describes

### Triggers and wake up

- Triggers go beyond typing: "Maybe there was a Slack message or an email or some other type of event that wakes up this agent to go do work" `[01:39]`.
- Wake sources named: a direct prompt, a Slack ping, a phone call or meeting the bot joins, and background routine work finishing `[10:58]` to `[11:32]`.
- Routines are scheduled prompts: "if you're familiar with cron jobs, you know, you're running some prompt basically on some kind of schedule" `[09:52]`.
- Incoming events pass through "a router that dedupes that and figures out how to put it into the conversation" `[11:32]`.

### Proactivity and when to stay quiet

- The agent "doesn't always immediately send you a message. It knows when to be quiet" and may work in the background until "there's an important update" `[01:07]`.
- The router "has this heuristic of do I need to bug the user about this or not? Because not everything is actually important" `[11:32]`; a status update might be needed only "every day depending on the task" `[12:04]`.
- The speaker calls this heuristic unsolved: "I don't think that we have it perfect yet" `[40:45]`, with a class example, "I saw that you missed class yesterday... I took the notes... maybe that's helpful or maybe that's kind of annoying" `[41:18]`.

### State, sleep, and durability

- The server and the computer both start asleep, boot on a trigger, and go back to sleep when done, because always running computers would be too expensive and "there's not enough computers in the world" `[10:25]` to `[10:58]`.
- State "can then be persisted to, you know, a database, the the conversation logs, the memories, the routines, all of that" `[10:58]`.
- Server flow: commands go into a queue, the queue calls the agent loop, "a model calling tools in a loop", and on shutdown state is saved "to the database or storage" `[13:12]` to `[13:47]`.
- Job queue versus durable workflow: with a plain queue a crash at step three means you "have to replay steps one, two, and three"; with a durable workflow "when you retry after a failure, it picks right up on step three" `[16:02]` to `[16:36]`.
- They use "an open source uh tool called Temporal... so that we don't have to rebuild a lot of this very complicated stuff from scratch", while still running its infrastructure `[17:10]`.
- Each helper "is its own durable workflow", so if "the video helper crashes" it "can restart and keep going without losing progress" `[24:52]`.
- Delivery: the client acknowledges a sent message at once, turns are saved to the database, clients subscribe for change signals and fetch the latest state, with deduplication so retries do not show duplicate messages `[15:29]` to `[16:02]`.

### Queue, priority, and steering

- The owner's direct message takes priority: "We actually want that agent loop to stop, and my message is going to have priority over everything else" `[17:10]` to `[17:42]`.
- Group chats, Slack threads, and background routines go "into the queue in the back of the line" `[17:42]`.
- Several quick messages can be batched "so it's just one turn" `[17:42]`.
- Users can steer mid task ("go check this thread", then "actually go do that on Thursday") instead of queuing commands `[04:24]`.

### Server and computer split

- Thin client and thick server, for fast server side updates, heavy computation, and established scaling `[13:47]` to `[14:20]`.
- "The most critical thing here is that if you put the agent loop on the virtual machine, then you can't shut down the virtual machine independently" `[14:20]` to `[14:56]`; keeping everything on the server lets you rebuild the VM, for example for a "zero-day Linux" patch, without downtime `[14:56]`.

### Sandbox computer

- The agent has "its own computer... a Linux machine in the cloud where it has its own desktop, files, browser" `[00:33]` to `[01:07]`.
- It runs "a Firecracker virtual machine", chosen because it is "very easy then to essentially snapshot the state of the machine and shut it down and start it back up" `[12:04]`.
- The user can "have a live view of the machine and actually control it yourself" `[12:39]`.
- Commands run there because "maybe you don't want it on your personal laptop, you want it in this other environment that is, you know, secured and locked down" `[12:39]`.
- Virtual desktops let many bots each have their own browser screen on shared infrastructure `[12:39]` to `[13:12]`.

### Tools

- One client tool: "there's only one tool that communicates between the client and the server, and it's just send to user" `[18:15]`.
- Server tools include shell commands, reading files, "calling on a cloud agent", screen recording, and demos `[18:48]`.
- The client renders each `send to user` payload richly: sign in forms with a password manager, payment flows, a draft to "edit and approve" before an irreversible send, or just an emoji reaction "if you don't actually need to uh send a message" `[19:22]` to `[19:54]`.
- Dynamic tool discovery, also called "the tool search tool": "you're only putting the names of the tools into the every message", and the model reads the full definition from a file when it wants a tool `[20:26]` to `[21:01]`.
- Cheapest option first ladder: conversation history, then a plugin, MCP server, or API, then web search, then the browser, then the full desktop, and "only if all of those fail, then go bug the user" `[21:34]` to `[22:06]`.
- Three ways to read the computer: screenshot, HTML, or "the accessibility tree", which cuts token use; pixel clicks for modals; the user as last resort for two factor codes or CAPTCHAs `[22:40]` to `[23:12]`.
- Engineering tips `[24:52]` to `[25:57]`: "ideally you don't add or remove new tools during turns"; trim long tool descriptions and schemas; if the model spends "90% of its time doing shell commands for this one thing", a dedicated tool is more efficient and more legible; write descriptive error messages, because they are "also very helpful for agents".
- Plugins bundle "skills or servers" for any tool you want `[09:20]`.

### Harness, sub agents, and orchestration

- Sub agents get a fresh working memory, which "effectively can give it an unlimited context" `[06:35]`.
- The main agent is "your orchestrator" and you "want to keep the conversation as sparse as possible"; helpers do the expensive tool calls and come back "only... with the result" `[23:12]` to `[23:46]`.
- The main agent manages "a to-do list" and can check on, message, or stop helpers, "modeled after the ideal way you would scale... a team of engineers" `[24:52]`.
- Latency: the main agent should reply fast, but for a long helper task "the difference between 10 minutes and 12 minutes is kind of negligible" `[35:46]`.

### Memory and context

- Files are the memory: "it's actually very easy for the models then to recall and search this information" `[07:41]` to `[08:14]`.
- A user profile is "included in every single prompt", and a working log is written "just like if you were working with a colleague and they were writing down notes every day" `[08:14]` to `[08:47]`; models search these with shell tools like grep `[08:47]`.
- Skills encode a task's process "into a markdown file" `[08:47]` to `[09:20]`.
- Memory layers `[32:33]` to `[34:08]`: core facts that go in every prompt (the "lowercase text" example), "dated logs" of past conversations, "scratchpad notes" that "are designed to be ephemeral", and "everything else can be found through files".
- Facts need "garbage collection" `[33:05]`.
- Compaction: "all compression is lossy", so the summarization algorithm is the hard part `[31:26]` to `[31:59]`.
- Prompt caching: keep tool definitions and system prompts "as static as possible between different calls so that you don't break the cache" `[28:07]`; "if there's a cash cash miss, it's kind of like a bug in the system" `[29:44]`.
- Tricks: hash prompt sections and keep "a fixed order" so an A/B test does not bust the cache for everyone `[30:17]` to `[30:52]`; warm the cache while the user types `[30:52]`; compact while the cache is still warm so the user returns to a cheaper summary `[31:59]` to `[32:33]`.
- Long outputs go to a file instead of the context, and screenshots go to a helper `[28:39]` to `[29:12]`; context should be "always gardening and trimming" `[29:12]`.

### Human oversight and safety

- Auto review: "a separate AI model that's checking all of the commands that get run", which the speaker argues beats the "fatigue of having to watch hundreds of shell commands" `[04:57]`.
- The blind test claim is framed as a hypothetical ("if you did a blind test... most of the time the the model's actually doing a better job") `[04:57]` to `[05:28]`, not as a reported experiment.
- Security section `[26:29]` to `[27:01]`: the agent works on its own machine, a model reviews every shell command, untrusted inputs such as "a phishing email or some webhook" must not be treated "like it was a user instruction", "non-reversible things like sending emails" need the user asked first, and product workflows keep "passwords and other things outside of the model conversations".
- Prompt injection is called open: "there's plenty of work to do here uh in the industry" `[27:01]`; securing the harness and infrastructure is listed as an open problem `[40:45]`.
- PII is not discussed beyond keeping passwords out of the conversation.

### Learning and improvement

- Skills, memories, and routines come from demonstration: "you can just kind of show the bot how to do some work and it will kind of turn that into skills or memories or routines" `[08:14]`.
- Inner loop: when the agent gets something wrong, "ideally then that gets turned into some kind of evaluation"; the team fixes the harness, prompt, or inference, checks the fix "in the evals", and ships, "every single day" `[36:20]`.
- Outer loop: new models are trained "every few months or every month" on those failures and climb the evals `[36:20]` to `[36:52]`.
- The improvement loop the talk describes is run by the product team, not by the agent editing its own prompt.

### Multi agent settings

- Group chats with bots are "an emergent thing that's being figured out", and incidents show "there are ways that that goes poorly" `[36:52]` to `[37:25]`.

### Design philosophy and outlook

- "Delete the product": assume "the models today are the worst they'll ever be", build "as little as possible" for the next model generation `[37:25]` to `[38:31]`.
- Predictions: agents running "for weeks or months", better recall, voice interfaces, skills learned on the job, and processes written down to be "legible for agents" `[38:31]` to `[40:13]`.
- Open problems: evaluating an agent that runs for a month when models ship monthly, memory, security, the quiet or interrupt heuristic, and token efficiency `[40:13]` to `[41:51]`.
- The new primitives: "durable workflows, sandboxes, computers in the cloud, memory skills... voice, payments, identity, e-vals, observability" `[42:23]` to `[42:56]`.

## 3. What the talk means for each project component

Items marked **CHALLENGE** change or question a proposal in `reports/Durable agent architecture research.md`.

### Scheduler and triggers

- Supports routines as scheduled prompts `[09:52]`, which matches APScheduler firing `run_routine(name)`.
- Supports the cheap pre check before a model call in spirit, through the router's "do I need to bug the user" heuristic `[11:32]`, though the talk applies it to notifying the user, not to skipping model calls.
- **CHALLENGE (adds a component):** the talk puts a router between all triggers and the conversation, which deduplicates events and decides whether to interrupt the user `[11:32]`; the report has notification rate limits but no dedupe and notify gate, and it would sit on the trigger to harness edge.
- **CHALLENGE (queue semantics):** the talk feeds every trigger into one queue with priority for the owner's direct message, which stops the current loop, and batching of quick messages into one turn `[17:10]` to `[17:42]`; the report gives each routine run its own deterministic `thread_id` and says nothing about what happens when a user message arrives during a routine run, so the team needs a rule for preemption and for whether routines share the user's thread.
- The talk names Slack, email, meetings, and calls as triggers; for a class project, Slack or Discord plus a timer covers the talk's main pattern.

### Harness and sub agents

- Supports a main orchestrator with isolated helpers that return only results `[23:12]` to `[23:46]`, which matches Deep Agents' `task` tool and isolated sub agents.
- Adds that the main agent keeps a to do list and can check on, message, or stop helpers `[24:52]`; the report's design returns a JSON result from each sub agent but does not mention checking on or stopping a running one.
- Adds the latency split `[35:46]`: the main agent should be fast, helpers can be slow, which suggests a faster or cheaper model for the chat path and a stronger one for background helpers and the nightly job; this is an inference, not the talk's words.
- Supports "assembly from documented parts" through the "delete the product" principle `[37:25]`.

### Tools

- Supports least privilege and a small tool set; the talk adds a dedicated tool when the shell is used for one task 90% of the time `[25:57]` and descriptive error messages written for the agent `[25:57]` to `[26:29]`.
- **CHALLENGE:** the report suggests LangChain's `LLMToolSelectorMiddleware` approximates the talk's tool discovery, but the talk's method keeps every tool name in every message and lets the main model read a definition from a file `[21:01]`, and it says "ideally you don't add or remove new tools during turns" for prompt caching `[24:52]` to `[25:25]`; a selector that changes the bound tool list per call is likely to break the cache prefix, so it is not a faithful approximation, and with a small tool set the project may not need discovery at all.
- Adds the cheapest option first ladder `[21:34]` to `[22:06]`, which could be written into the system prompt or playbook as an explicit escalation order ending in "ask the user".
- Adds that for browsing, the accessibility tree is cheaper than screenshots or HTML `[22:40]`, if the persona needs a browser.

### Sandbox

- Supports the report's core split: the agent loop stays outside the sandbox so the sandbox can be rebuilt without touching the agent `[14:20]` to `[14:56]`.
- Supports Firecracker as what a production system uses `[12:04]`, which confirms the report's framing of it as the strong option, though the talk gives no hosting detail.
- **CHALLENGE (persistence):** the talk's computer keeps files across sessions and is snapshotted, slept, and woken `[12:04]`, while the report proposes `DockerExecutionPolicy`, which "Launches a separate Docker container for each agent run"; the team should decide whether the sandbox needs a persistent work volume, since a fresh container each run loses files the agent saved.
- Adds a live view and takeover of the sandbox `[12:39]`, which fits the demo plan (a visible kill switch) but is not in the report.
- The talk does not cover network policy, capability dropping, gVisor, or secrets in the sandbox, so the report's Docker hardening proposals stand on their own sources.

### Memory and checkpointing

- Supports one database for state: conversation logs, memories, and routines are persisted to "a database" `[10:58]`.
- Supports checkpointing as step level resume, since the talk's job queue versus durable workflow point `[16:02]` to `[16:36]` is what the LangGraph checkpointer plus idempotency ledger tries to give.
- **CHALLENGE (build versus adopt):** the talk calls durable workflows "kind of a solved problem" and uses Temporal "so that we don't have to rebuild a lot of this very complicated stuff from scratch" `[16:36]` to `[17:10]`; the report's hand built idempotency ledger is a partial rebuild of that, which is defensible for a six week class project but should be framed in the write up as a small, tested substitute, with Temporal as the at scale answer the report already names.
- **CHALLENGE (memory shape):** the talk's memory is files searched with shell tools, in layers of core facts in every prompt, dated logs, ephemeral scratchpad notes, and everything else in files `[33:37]` to `[34:08]`; the report proposes a LangGraph store with namespaced documents, optional semantic search, and `remember`, `recall`, `update_memory`, `forget` tools, so the team should choose between files plus grep, which Deep Agents' virtual filesystem already offers, and a store with semantic search.
- Adds an expiry for scratchpad notes and "garbage collection" of facts `[33:05]`, which matches the survey's governance point that the report already makes.
- Supports rendering the playbook into the system prompt as a fixed section, since core facts go "in every single message" `[33:05]`.
- Adds compaction timing: compact while the provider's cache is still warm `[31:59]` to `[32:33]`; the report's `SummarizationMiddleware` trigger is token based, and a time based trigger after a user goes idle is not in the report.

### Telemetry

- The talk barely covers telemetry; "observability" and "e-vals" appear only in the list of new primitives `[42:56]`.
- Adds a metric: cache hit rate, since a cache miss "is kind of like a bug in the system" `[29:44]`; the report's run record already logs "token usage including cache reads", which makes this cheap to report.
- Adds that each failure should become an eval case `[36:20]`, which gives the run record's outcome label a second use as a source of regression tests.

### Self improvement

- Supports gating changes behind evals: the talk's inner loop is fail, turn into an eval, fix, check "in the evals", ship `[36:20]`, which matches the report's judge, held out tasks, and rollback.
- **CHALLENGE (who edits):** the talk's improvement loop is run by engineers and model training, not by the agent rewriting its own instructions; the closest agent driven learning it mentions is turning a demonstration into "skills or memories or routines" `[08:14]`, so the talk gives no direct support for an autonomous nightly playbook editor, and the report's human review of the diff before the next run looks closer to the talk's practice.
- Supports exposing a new playbook version only from the next run, since changing the prompt mid run would break the cache `[28:07]`, and the fixed section order trick `[30:17]` to `[30:52]` applies to the playbook block.
- The month long evaluation problem `[40:13]` to `[40:45]` is a fair caveat for the project's own before and after comparison over a few weeks.

### Safety

- Supports an automated reviewer on shell commands `[04:57]`, `[26:29]`, and the report's view that it should not be the only layer, since the talk also lists untrusted input handling and asking before irreversible actions `[26:29]` to `[27:01]`.
- Supports treating email and webhook content as data, not user instructions `[26:29]` to `[27:01]`, which matches the report's untrusted tool result blocks.
- Supports human approval for irreversible actions through an editable draft `[19:22]`, `[27:01]`, which matches `interrupt_on` with approve, edit, reject.
- Adds keeping credentials out of the model conversation through product flows, such as a sign in form handled by the client `[19:22]`, `[27:01]`.
- The talk does not discuss PII detection or redaction, so the report's Presidio proposal has no support or contradiction here.
- Nuance: the talk argues that model review can beat human approval fatigue `[04:57]`, which is an argument for keeping human approvals few and meaningful rather than approving every command.

### Interface

- Supports a messaging channel as the main interface: "everyone knows how to text" `[05:28]`, and bots "can live in Slack" `[10:58]`.
- Supports a single outbound `send to user` tool `[18:15]`, which would let one agent serve both the Discord or Slack bot and the read only page; this is a clean seam for the project, with each client deciding how to render.
- Adds client side acknowledgement, subscriptions, and dedupe of retried messages `[15:29]` to `[16:02]`, relevant if the read only page polls the database.
- Adds that the client can show a draft to edit and approve before an irreversible send `[19:22]`; see correction 1 on emoji reactions.

### Persona choice

- The talk's bot is a private colleague you text, which lives in Slack, joins meetings, and works in the background `[05:28]`, `[11:32]`; it is not a public social media reply bot.
- The talk's own proactivity example is a class one, noticing a missed class and offering notes `[41:18]`, which makes the single class persona a natural fit for demonstrating the quiet or interrupt heuristic, the talk's named open problem.
- Group chats with bots are "important to get it right" and can go poorly `[37:25]`, which raises the cost of a class persona that posts into a shared class channel.
- A personal assistant persona matches the talk's main framing but pulls in email, calendar, and credential flows, which the talk handles with client side forms and payment integrations `[19:22]` that a two person team cannot easily reproduce.

## 4. Corrections to the report

1. Emoji reaction approval is not supported.
   The report says irreversible actions go through "a draft the user approves, sometimes with just an emoji reaction"; the talk describes the draft approval and, separately, the bot itself leaving "an emoji reaction if you don't actually need to uh send a message" `[19:22]` to `[19:54]`, so the emoji is a lightweight reply from the bot, not a user approval.
   The report's proposal of "approvals by reaction" in the chat bot may still be a good design, but it should not be attributed to the talk.
2. The tools on the server do not include browsing.
   The talk lists shell commands, reading files, calling a cloud agent, screen recording, and demos as server tools `[18:48]`, while the browser lives on the separate Linux computer `[12:39]`, `[22:06]`; the report's "shell, files, and browsing on the server" blurs the server and computer split that the talk calls "the most critical thing" `[14:20]`.
3. Message priority is narrower than "a user's message".
   The talk gives priority to the owner's direct message ("my message"), while messages in "a group chat or a Slack thread" join the back of the queue alongside routines `[17:10]` to `[17:42]`; batching is described for several quick messages arriving at the agent, not only for routine messages.
4. The Temporal quote is a back translation.
   The report quotes the talk as "continues directly from step three", which comes from the Chinese write up; the speaker's words are "when you retry after a failure, it picks right up on step three" `[16:36]`.
   The substance, Temporal and step level resume, is supported `[16:36]` to `[17:10]`.
5. `LLMToolSelectorMiddleware` is not a close approximation of the talk's tool discovery.
   The talk keeps every tool name in every message and has the main model read definitions from files `[21:01]`, and it warns against adding or removing tools during turns `[24:52]` to `[25:25]`; see the Tools section above.
6. "Grok style bot" as a public bot is not the talk's Grokbot.
   The report's alternatives say "A public Grok style bot carries the largest injection surface and depends on a platform API"; the talk's Grokbot is a private assistant reached by texting, Slack, and meetings, so the risk claim may be right for a public bot but should not be pinned to the talk's design.
7. The video exists, but its official status is still unconfirmed.
   The report's open question cites a blog claiming CS146S lectures have no official video; a 45 minute captioned video exists at the team's link, but the captions do not say who uploaded it, and they never name Stanford or CS146S, so the channel should be checked before the write up calls it an official Stanford recording.

One correction applies to the sibling note `interface_and_operations.md` rather than the report: it says "in a blind test the model reviewed better than humans", but the talk frames the blind test as a hypothetical `[04:57]` to `[05:28]`.

The report's other talk claims check out against the captions: the single `send to user` tool `[18:15]`, rich client rendering `[18:48]` to `[19:22]`, the automated shell command reviewer `[04:57]`, and tool names only in each message `[21:01]`.

## 5. Caption reliability

These captions are automatic, and the following names and terms are likely misheard or uncertain.

- "Lee" `[00:00]`: the only name given; the surname comes from secondary sources.
- "SpaceX" `[00:00]`, `[11:32]`, `[37:25]`: repeated consistently, so probably right, but odd for a Grok product, so worth checking against the video.
- "Grokbot" `[18:15]`, `[44:01]`: could be "Grok bot" or a product name with different spelling.
- "MTP servers" `[20:26]`: almost certainly "MCP servers".
- "cash" `[29:44]`, `[30:17]`, `[30:52]`, `[31:59]`: "cache".
- "Open Claw" `[29:44]`: probably "OpenClaw".
- "Multibook or the Hugging Face incident" `[36:52]`: "Multibook" may be "Moltbook"; the incident is not described.
- "XMoney" `[19:22]`: probably "X Money"; "Stripe Link" `[19:22]` is likely right.
- "one password" `[19:22]`: probably 1Password.
- "Johnny Ive" `[39:37]`: Jony Ive.
- "Alex from Open Router" `[41:51]`: OpenRouter; the person's full name is not given.
- "e-vals" `[42:56]`: evals.
- "slot forked" `[44:01]`: unclear, possibly "sloppily forked" or "soft forked".
- "dynamic context" `[20:26]` to `[21:01]`: the speaker may have said "dynamic tool discovery", which he uses a moment earlier `[19:54]`.
- "Firecracker" `[12:04]` and "Temporal" `[17:10]` read cleanly and fit the context.
