History: parts of this file describe plans that were later dropped. docs/decisions.md holds the current rules.

# Meeting notes: runtime team, personas, and the user flow

Date: 2026-11-19 (in person).
Source: a recording of the conversation, cleaned up. Off-topic chatter is left out.

## Summary

- The product is **one main agent** per student. It switches **personas** per class and calls a fixed set of **subagents**.
  The toolkit stays the same; the personality and class context change.
- We are **dropping "always on"** for now. No Blackboard, no server, no autonomous scanning of the user's computer.
  The agent wakes when the student types or uploads something. Focus moves to **long-term memory per class**.
- Everything runs in the **LLM's own sandbox**, so uploaded files and changes never touch the student's machine.
- Data will be **synthetic**: a replica of the Designing AI Agents course plus made-up classes, transcripts, and syllabi.
- Work is split into **two roles**, and the webapp is built together:
  - **Runtime team (Nico)**: the main agent loop, personas, subagents, their permissions, and models.
    The agent architecture is still undecided; Nico researches and decides it.
  - **Safety and memory team (Joseph)**: the firewall, CaMeL-style defenses, long-term memory, memory and tool-call tests, synthetic data, and folder initialization.

## Why this product and not plain Claude or ChatGPT

The question to keep answering: why wouldn't a student just upload files to their own chatbot?

- **Long-term memory per class.** Each class keeps its own memory, and the persona for it grows over the semester.
- **Set up automatically.** It is like a Claude Project per class, but the agent builds the structure from your transcript and syllabus.
- **Student-specific toolkit.** Note templates, quizzes, research, linking topics across a course, and progress against the syllabus.
- **Built-in lines of defense** (the safety side).
- General chatbots are general purpose; this one is school focused.

## User flow (agreed draft)

1. **Landing screen.** Inviting, bright colors, with lines or arrows pointing to "upload here".
2. **Upload the transcript.** This is the first contact with the main agent. It builds a **student profile**.
3. **Initialize classes.** From the most recent semester on the transcript, the agent creates **one repository and one chat per class**.
   This should be a reusable **skill** ("repository initialization") backed by hidden **template folders**, so every class is set up the same way.
4. **Upload all syllabi in one go** during setup (drag and drop), and the agent sorts each into its class.
   The syllabus gives the folder the rest of its structure: modules, assignments, grading.
   That lets the agent help with grades and track progress through the semester.
5. **Idle until asked.** After setup, nothing runs until the student asks something.
6. **Later, maybe:** a Google Drive MCP connector, and a calendar (Google Calendar or our own calendar view).

Everything enters by **upload only**, for safety. Scanning the Downloads folder was considered and dropped.

## Architecture

### Main agent

- The agent the student talks to. Lives in the web app.
- Has access to every subagent.
- **Switches persona by class.** When the conversation moves to a class, it "changes hats" for that class.
  Open question: how persona switching actually works (see below).
- Nico designs this loop.

### Persona instructions via `AGENTS.md` layering

Folder layout, for example:

```
fall-2026/
  AGENTS.md                 <- general conventions for the whole semester
  designing-ai-agents/
    AGENTS.md               <- class-specific: how to behave and teach here, what's happening in the class
  ...
```

- The deeper `AGENTS.md` takes priority over the one above it.
- The class file says: these are the conventions, this is how you teach this class, switch to this persona when this class comes up.
- The class persona **updates over time** from the work the student does. That is why memory matters.

### Subagents (draft roles; we can add, rename, or merge)

| Subagent | What it does | Permissions and notes |
| --- | --- | --- |
| **Scout** | Recon: finds file paths, notices new files, connects documents to each other, tells the main agent "here's a new file". | **Read only.** It never moves or edits anything; once it moves files without you knowing, it becomes a problem. Probably lives **above the class level** (one scout for all classes), not one per class. Could own a webhook tool for watching a live document (such as a professor's updating doc), but that's on hold. |
| **Deep researcher** | Specialized research into a topic. | Split out from the scout. Both of us liked this. |
| **Artist** | Makes high-quality **HTML** study artifacts (notes, quizzes, code review sheets), not Markdown, because HTML allows more dynamic visuals. | Needs **templates in its prompt** (quiz template, code-review template, notes template, and so on) so output is consistent. Research which tools other agents and projects use for this; borrow rather than build. |
| **Reviewer** | Reviews work. | Mentioned in passing; role still to define. |
| **Chief of staff (COS)** | Brings the subagents' output together for the main agent. | Name can change for this project. |
| **Firewall** | Safety layer. | Joseph owns it. |
| **Worktree watcher** | Tracks agents working on separate git worktrees and how their work connects or overlaps. | From the partner's existing setup; may or may not carry over. |

The subagents don't change between classes; only the persona does.

### Things Nico must decide and justify

- For each agent: **what level it sits at, why, what permissions it has, and what it can do.**
- **How agents talk to each other.** Look at frameworks for this.
- **Which model at each level.** Use cheap, older models such as GPT-4o for now, not the newest ones.
- Build the agents with **LangChain** (and LangGraph, per the README).
- **Skills** can do things, not just add context: e.g. a graph-making skill, a repository-initialization skill, a skill for a certain output style.

## How we'll work

- **Research first, every time.** Before building a piece, have Claude find similar projects, arXiv papers, frameworks, and blog posts. Read them, ask questions, push back.
- **Stay in the loop.** Don't let agents make decisions for us.
- **Break it down small.** Big plan, then about 12 chunks, each with its own spec, each split into tickets.
  Go as deep as: which packages, why this code, what this function and this loop do.
- **One branch per piece of work.** For example, one subagent per branch. Build and test each subagent on its own, then wire them together.
- **Read every pull request.** Ask questions, ask for diagrams of how the system works.
- Agents make their own branches; work goes into main only through a reviewed pull request. One repo, many branches.
- Slow down; don't take on more than you can understand.

## Working in parallel

Nico's agent doesn't exist yet, so Joseph builds against agreed **interfaces**, not against Nico's code.
Each side swaps a fake for the real thing later.

1. **Agree on four contracts first** (one short doc, one pull request, both review it):
   - **Tool call:** the shape of a tool call and its result (name, arguments, which agent called it, which class).
     The firewall sits between the agent and every tool, so it only needs this shape.
   - **Memory API:** a few functions such as `remember(class_id, fact, source)`, `recall(class_id, query)`, `update_persona(class_id, change)`.
     Nico calls these; Joseph implements them.
   - **Folder layout:** what initialization creates for each class (see the spec Joseph writes).
   - **Permissions table:** which agent may call which tool. The firewall enforces it; Nico's design fills it in.
2. **Joseph builds against a stub agent.** A tiny script that emits scripted tool calls and memory calls from the synthetic data, including attacks.
   That's enough to build and test the firewall, memory, and initialization with no real agent.
3. **Nico builds against stub safety and memory.** A firewall that allows everything and an in-memory store with the same functions.
4. **Separate folders, separate branches.** For example `agent/` for Nico and `safety/`, `memory/` for Joseph, so pull requests rarely conflict.
   A change to a shared contract is its own pull request that both of you review.
5. **Shared tests.** Joseph's attack and memory tests run against the stub now and the real agent later; when Nico's agent passes them, it's integrated.

## Open questions

- **Persona switching:** how does one running model "change hats" per class? Does `AGENTS.md` layering alone do it, or do we need something in the loop?
  Answered 2026-11-24: one thread per class, with the prompt built from both `AGENTS.md` files (D14 in `memory-design.md`).
- **When does the agent activate,** and does it check for changed files each time the student types?
- **Is anything "always on"?** Probably not for now. The README ("always on, durable") and `memory-design.md` (D7 includes Downloads intake; the diagram has a cron wake and Downloads folder) predate today and conflict with it.
- **Scout scope:** one global scout vs. per class. Leaning global.
- **Webhooks** for live documents: possible later, not needed for testing.
- **Calendar:** Google Calendar connector or a built-in calendar view.
- **Reviewer** and **chief of staff**: exact roles and boundaries.
- **CaMeL:** Joseph needs to read the paper to understand it; it is known to work in practice.

## Next steps

**Nico (runtime)**

- [ ] Research: multi-agent frameworks, how agents communicate, persona switching, `AGENTS.md` layering, HTML artifact tooling.
- [ ] Write each persona and subagent's role, and why that's its role.
- [ ] Decide the level, permissions, and model for each agent.
- [ ] Draft the artist's templates (notes, quiz, code review).
- [ ] Start the main agent loop in LangChain, one subagent per branch.

**Joseph (safety and memory)**

- [ ] Generate synthetic data: replica of Designing AI Agents plus other classes, transcripts, syllabi.
- [ ] Firewall and CaMeL-style defenses, memory, memory tests, tool-call tests.
- [ ] Write the folder-initialization spec (repository-initialization skill and templates).
- [ ] Clean up the existing points document with what changed today.

**Together**

- [ ] The webapp.
- [ ] Agree on the interfaces in [Working in parallel](#working-in-parallel) before either side builds much.
