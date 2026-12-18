# Mental Rental

## Project scope

- Build a lightweight digital playtest tool for a physical negotiation game. Keep state and upkeep reproducible with room tiles, cards, and tokens.
- The first gameplay milestone is one playable month for up to four players. Confirm the ticket's rules with Will and Eddy. Treat brainstorming, tuning values, and scoring proposals as experimental.
- Keep Rust independent of Godot. Rust owns deterministic state transitions and validation. Godot renders reusable 2D scenes and assets and submits actions.
- Keep playtest tuning in data once a ticket needs it. When bots are added, give them the same visible information and legal actions as players. Record ruleset version, bot strategy, and seed for reproducible runs.

## Engineering standards

- Limit authored functions and methods to 60 physical lines after formatting, from the declaration through the closing line, including blank lines and comments. Use clear boundaries for larger operations.
- Avoid direct and indirect recursion in project code. Check both standards in review. The Rust automation checks formatting, Clippy warnings, and tests.
- Keep changes scoped to the ticket. Use explicit errors and add targeted tests where the ticket calls for them or where existing coverage misses a regression.
- Run the applicable checks in the README. Report checks run, checks blocked, and unresolved design choices.

## Working with another coding agent

- Use one issue and branch per small behavior. Read the acceptance criteria and linked decisions before editing.
- Use separate Git worktrees for concurrent sessions. Preserve other contributors' changes and coordinate any shared interface or overlapping file through the issue.
- Hand off with the issue, branch or commit, changed behavior, verification, and unresolved decisions. A review of core gameplay changes should include Will and Eddy.
