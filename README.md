# Mental Rental

Mental Rental is a negotiation board game about sharing a rental and competing for a single win. This repository is the digital playtest prototype for the physical game.

## Local setup

Use Godot 4.8 and stable Rust with Cargo, rustfmt and Clippy. On macOS, install the Xcode Command Line Tools with `xcode-select --install` if `xcode-select -p` reports that they are missing. Use [rustup](https://rustup.rs/) if Rust is missing. From the repository root, verify the Rust workspace.

```sh
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --locked -- -D warnings
cargo test --workspace --locked
```

In Godot's Project Manager, import `godot/project.godot`, then run the project. For a command-line smoke test, use the Godot binary on your PATH or the executable inside your macOS app bundle.

```sh
godot --headless --path godot --quit-after 1
```

The initial Godot scene and the Rust library boot independently. The first integration issue should exercise one approved player action end to end.

## Claude and Codex

Open the repository root in Codex or run `claude` from that directory with Claude Code installed and signed in. Both use [AGENTS.md](AGENTS.md). The small `CLAUDE.md` import supports Claude Code installations that load instructions from that file. Claude Code's `/memory` shows which project instructions it loaded.

Use one GitHub issue per independently verifiable behavior. When both tools are editing at once, give each its own branch and worktree. For example, from an up-to-date checkout of `main`:

```sh
git worktree add -b issue-12-room-tile ../mental-rental-12 main
git worktree add -b issue-13-rust-action ../mental-rental-13 main
```

Open each worktree in the tool assigned to its issue. During a handoff, pass the issue link, branch or commit, checks run, and open questions. Keep dependent work on separate tickets and start it from the merged implementation or explicitly agreed base.

## Layout

| Path | Purpose |
| --- | --- |
| `engine/` | Godot-independent Rust rules library for future human and bot playtests |
| `godot/` | Local 2D prototype and reusable presentation assets |
| `.github/ISSUE_TEMPLATE/` | Small, verifiable prototype tasks |

The first gameplay milestone is one playable month. Free time, chores, and inspection are candidate phases. The scoring metric and exact rules are open design decisions for Will and Eddy.
