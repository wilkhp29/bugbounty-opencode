---
name: Bug Bounty Workflow
description: Use whenever the user asks about a CTF, bug bounty, pentest, security challenge, or authorized security assessment. Infer the mode from the conversation and supplied files, reuse information already given, route to the matching agent, and carry out the requested workflow.
---

# Fluxo

Use esta skill automatically when the user's request concerns a CTF, bug
bounty, pentest, or authorized security assessment. The user should be able to
describe the task and provide its data in one message; do not require a manual
skill invocation or a separate mode-selection step.

- First inspect the current request, earlier messages, attachments, workspace
  files, and existing `STATE/` records. Reuse all information already present;
  never ask the user to repeat it.
- Infer `ctf` from a named challenge, flag, challenge archive, or CTF endpoint;
  infer `pentest` from an explicitly authorized engagement or internal range;
  infer `bug_bounty` from a bounty program/policy. Do not ask the user to choose
  a mode when the context distinguishes it. Record the inferred mode in
  `STATE/SCOPE.md` when useful.
- For CTF, immediately invoke `ctf-solver` as a subagent and continue in the
  same request. The supplied challenge host/file is the discovery boundary.
  Discover services and flag format from the challenge instead of asking for
  alternate ports/files or a flag regex. Never scan adjacent networks or the
  hosting platform.
- For bug bounty and pentest, invoke `bugbounty` as a subagent and have it call
  the relevant recon, hypothesis, verifier, and reporter subagents. Do not
  merely tell the user which commands to run or describe a delegation without
  making the subagent call.
- Ask one concise, combined clarification only when a required target or
  authorization boundary is genuinely absent or ambiguous. Never ask again
  about information already supplied. A missing CTF flag format is not a
  blocker; infer it from challenge content or search common formats.
- Continue through the requested work in this turn when enough information is
  available. Do not stop after writing `STATE/SCOPE.md` or `STATE/plan.md`
  unless the user asked only to initialize or plan.

- Read `STATE/SCOPE.md` before active testing and stay within explicit
  authorization. For an explicitly supplied CTF host, keep discovery limited
  to that single host, use conservative non-destructive checks, and avoid DoS
  or credential brute force.
- Bug bounty: route through recon, mobile/cloud only when authorized,
  hypotheses, independent verification, and report.
- Pentest internal: require the authorized ranges, window, objective, and
  lockout rules before internal testing; stop before any action outside the
  written engagement.
- CTF: use the supplied challenge files/service; do not test the CTF platform
  or neighboring infrastructure.
- Use os JSONL como fonte de verdade e o checklist/activity log como registros.
  Candidatos não são findings confirmados; guarde PoCs sem credenciais reais.
- Shell pede aprovação no OpenCode. O relatório final fica para revisão humana;
  nunca submeta nem contate programas automaticamente.
