# Milestone 1: Topic Submission

Due Monday November 2, 11:59 PM.
Worth 10 points, credit for doing it with effort and on time.
Drafting: [who drafts which answers].
Submitting: [who submits].
The syllabus recommends at least 2 people submit, and late blocks do not cover groupmates.

The prompt, from the course:

> For your Final Project, you will design an LLM-powered workflow or a more autonomous system using the patterns and principles discussed in class to achieve a goal or solve a problem.
> If you have a project idea that is different from this, discuss with the instructor to see if it fits the goals for our course.
> Answer the questions below to provide insight into your project.

## 1. Explain your project in 10 words or less (yes you can have an LLM write a cheesy tagline for you)

A course assistant that keeps working after you log off.

Use more words:

## 2. What is the specific problem or focus of your project? What are you trying to achieve?

Most agents only work while someone is prompting and supervising them.
When the session ends, the work stops, and the user has to supply the context again next time.
We want to find out what it takes for an agent to keep working on its own and to recover when something goes wrong.

We will build an always on agent for a college course.
It runs as an always on loop: it wakes on a schedule, checks course material and deadlines, and prepares study help before the student asks for it.
The focus is the harness around the model: surviving crashes, resuming unfinished work, keeping a person in control of anything that leaves the system, and staying within course policy when someone tries to push it past that line.

## 3. What would be the goal for your workflow or Agentic system? (As in, what would the LLM/Agent perceive the goal to be)

The agent's goal is to keep a student prepared for a course.
On each wake, it looks for what changed, decides what needs attention, and finishes as much of that work as it can inside its sandbox.
That work could be a summary of new material, a study plan, or practice questions.
The agent supports the student's learning and does not complete graded work for them, because that goes against course policy.
Anything that would leave the sandbox goes to the student for approval first.

## 4. How autonomous will your system be?

Highly autonomous inside a sandbox, and gated outside it.
The agent wakes without being prompted and reads, plans, drafts, and writes files inside its sandbox without asking.
Anything that leaves the sandbox, such as contacting someone else, stops for a human yes or no.
We may use a Slack or Discord bot as the interface where the student talks to the agent and gives that approval.

We will test where this autonomy breaks by acting as bad actors against our own agent.
For example, we will try to make it complete a whole assignment without user input, and try to use it to get user details or course details it should not reveal.

## 5. What tools or memory will be involved? Or will there be no tools or memory and just calls to the LLM for semantic tasks?

Both tools and memory.

Tools:

- Reading course files, and possibly the Blackboard API.
- Reading, writing, and running commands in its own sandbox.
- A Slack or Discord bot for talking to the student, if we go that route.
- An outbound action tool that requires human approval.

Memory:

- LangGraph checkpoints hold the state of each run, so unfinished work can resume after a crash.
- A long term store holds what the agent learns about the course across runs.
- The agent's instructions live in a versioned file, kept separate from the evaluations that test them.

Supporting pieces:

- An outside scheduler wakes the agent, since we found no scheduler or timer in the open source LangGraph library.
- LangSmith captures traces of model and tool calls.
- Stronger system prompts and the approval step defend against prompt injection and against requests that break course policy.

## 6. Feasibility

> Do some quick background research to figure out what tools/resources you might need.
> How feasible is it to implement the complete system you have in mind?
> Consider things not only related to the system itself but to tools, like keys for external APIs and access to data.

We think the core system is feasible by the December 8 deadline.
We compared LangGraph (Python) with pi durable (TypeScript) and chose LangGraph because Python is the language we have used in class and it already includes checkpoints and human approval steps.
pi durable has stronger built in restart handling, but it is experimental and its API can change without notice.

To check the main risk, we killed a LangGraph process mid task and restarted it, without any model calls.
With checkpoints written synchronously, a thread reported its pending work in 8 of 8 trials, and finished parallel steps did not rerun.
An approval also survived a restart.
A step that was running during the crash did rerun, and a step that had just finished could rerun too, so outbound actions must be safe to repeat.
Two wakes on one thread also ran at the same time, so we need our own lock.
We have not yet tested real model calls, Postgres, or long uptime.

What we need:

- A model API key from [model provider], with a monthly budget of [amount].
- A LangSmith key. The free plan includes 5,000 traces a month with 14 day retention, so traces we want to keep must be exported.
- A small cloud VPS running Docker and Postgres. We will test there first, then try moving the same setup to a home machine that stays on.
- Course data. The Blackboard API is a possibility, but we have not confirmed access, so the first version reads course files placed in a folder.
- A Slack or Discord bot token, if we use a bot as the interface.
- A set of adversarial test prompts, so we can rerun the course policy tests after each change.

The main risks are model cost from an agent that runs unattended, running two machines the same way, and the scheduler and recovery code we have to write ourselves.

## 7. Do you prefer to have a full implementation of something more fundamental or a complete design with a partial/mock-up (or even no) implementation?

A full implementation of the fundamental system: the always on loop with scheduled wakes, sandboxed work, human approval, crash recovery, telemetry, and the course policy tests.

Two ideas are long term goals, not commitments for this project.
The first is a self improvement loop that uses telemetry to propose edits to the agent's instructions, in the style of ACE, and keeps an edit only if it improves scores on held out tasks.
The second is a small System 1 model such as Laya, used as a cheap first pass on each wake.
We will design the core so both can be added later.

## 8. Are you planning to work in a group? Who is in your group? Would you like the instructor to help you find a group?

Yes, a group of two.
Joseph Blenke and Nico Kaplun-Muller.
